"""Patient-facing API: dashboard summary, food log, manual add, Knot session."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, Depends, HTTPException, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth.clerk import get_current_user, require_role
from app.db import models
from app.db.session import get_db
from app.ingestion import knot_client, webhooks
from app.config import get_settings
from app.scoring import gemini, pipeline
from app.scoring.gemini import NotFoodError
from app.redis_client import get_redis

router = APIRouter(prefix="/patient", tags=["patient"])
settings = get_settings()


class ManualFoodEvent(BaseModel):
    item_name: str = Field(min_length=1, max_length=255)
    quantity: float = 1.0
    merchant: str | None = None
    sku: str | None = None


_DIABETES_STATUS_MAP = {
    "normal": {"baseline_A1C": 5.2, "conditions": []},
    "prediabetes": {"baseline_A1C": 6.0, "conditions": ["prediabetes"]},
    "diabetes": {"baseline_A1C": 7.2, "conditions": ["T2D"]},
}


class UserProfileUpdate(BaseModel):
    age: int | None = None
    weight_kg: float | None = None
    baseline_A1C: float | None = None
    conditions: list[str] | None = None
    diabetes_status: str | None = None  # "normal" | "prediabetes" | "diabetes"


class KnotSyncRequest(BaseModel):
    merchant_id: int
    merchant_name: str | None = None


@router.get("/me")
def get_me(user: models.User = Depends(get_current_user)) -> dict[str, Any]:
    return {
        "id": user.id,
        "clerk_user_id": user.clerk_user_id,
        "email": user.email,
        "role": user.role,
        "profile": user.profile_json,
        "baseline_premium_cents": user.baseline_premium_cents,
    }


@router.patch("/me/profile")
def update_profile(
    body: UserProfileUpdate,
    user: models.User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    profile = dict(user.profile_json or {})
    updates = body.model_dump(exclude_unset=True)
    diabetes_status = updates.pop("diabetes_status", None)
    if diabetes_status is not None:
        mapped = _DIABETES_STATUS_MAP.get(diabetes_status)
        if mapped is None:
            raise HTTPException(status_code=422, detail=f"diabetes_status must be one of: {list(_DIABETES_STATUS_MAP)}")
        updates.setdefault("baseline_A1C", mapped["baseline_A1C"])
        updates.setdefault("conditions", mapped["conditions"])
    for k, v in updates.items():
        if v is not None:
            profile[k] = v
    user.profile_json = profile
    db.commit()
    db.refresh(user)
    return {"profile": user.profile_json}


@router.get("/dashboard")
def dashboard(
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    latest_score = (
        db.query(models.UserScore)
        .filter(models.UserScore.user_id == user.id)
        .order_by(desc(models.UserScore.computed_at))
        .first()
    )
    latest_credit = (
        db.query(models.InsuranceCredit)
        .filter(models.InsuranceCredit.user_id == user.id)
        .order_by(desc(models.InsuranceCredit.created_at))
        .first()
    )
    recent_events = (
        db.query(models.FoodEvent)
        .filter(models.FoodEvent.user_id == user.id)
        .order_by(desc(models.FoodEvent.occurred_at))
        .limit(20)
        .all()
    )
    event_payload = []
    for e in recent_events:
        score = e.score
        event_payload.append({
            "id": e.id,
            "item_name": e.item_name,
            "merchant": e.merchant,
            "quantity": e.quantity,
            "source": e.source,
            "occurred_at": e.occurred_at.isoformat(),
            "score": score.gemini_risk_score if score else None,
            "glycemic_impact": score.glycemic_impact if score else None,
            "reasoning": score.reasoning if score else None,
            "model": score.model_version if score else None,
        })

    return {
        "user": {
            "id": user.id,
            "email": user.email,
            "profile": user.profile_json,
            "baseline_premium_cents": user.baseline_premium_cents,
        },
        "rolling": {
            "score": latest_score.rolling_score if latest_score else 50.0,
            "risk_band": latest_score.risk_band if latest_score else "normal",
            "computed_at": latest_score.computed_at.isoformat() if latest_score else None,
        },
        "premium": {
            "baseline_cents": user.baseline_premium_cents,
            "adjusted_cents": latest_credit.adjusted_premium_cents if latest_credit else user.baseline_premium_cents,
            "credit_cents": latest_credit.credit_cents if latest_credit else 0,
        },
        "events": event_payload,
    }


@router.get("/trends")
def trends(
    days: int = 30,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    since = datetime.utcnow() - timedelta(days=days)
    scores = (
        db.query(models.UserScore)
        .filter(models.UserScore.user_id == user.id)
        .filter(models.UserScore.computed_at >= since)
        .order_by(models.UserScore.computed_at)
        .all()
    )
    credits = (
        db.query(models.InsuranceCredit)
        .filter(models.InsuranceCredit.user_id == user.id)
        .filter(models.InsuranceCredit.created_at >= since)
        .order_by(models.InsuranceCredit.created_at)
        .all()
    )
    return {
        "scores": [
            {"t": s.computed_at.isoformat(), "score": s.rolling_score, "band": s.risk_band}
            for s in scores
        ],
        "premiums": [
            {"t": c.created_at.isoformat(), "adjusted_cents": c.adjusted_premium_cents}
            for c in credits
        ],
    }


@router.post("/food")
def add_food(
    body: ManualFoodEvent,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    event = models.FoodEvent(
        user_id=user.id,
        source="manual",
        sku=body.sku,
        merchant=body.merchant,
        item_name=body.item_name,
        quantity=body.quantity,
        occurred_at=datetime.utcnow(),
        raw_json={"manual": True},
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    try:
        summary = pipeline.process_food_event(db, event)
    except NotFoodError as exc:
        db.delete(event)
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc))
    r = get_redis()
    if r is not None:
        pipeline.publish_score_update(r, user.id, summary)
    return summary


@router.post("/food/image")
async def add_food_image(
    image: UploadFile = File(...),
    quantity_override: float | None = Form(None),
    item_name_override: str | None = Form(None),
    confirmed: bool = Form(False),
    item_hint: str | None = Form(None),
    merchant: str | None = Form(None),
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=422, detail="image must be an image/* file")
    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=422, detail="uploaded image is empty")
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="uploaded image must be <= 10MB")

    try:
        normalized_bytes, normalized_mime = gemini.normalize_image_for_vision(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    inferred = await pipeline.infer_food_from_image(
        image_bytes=normalized_bytes,
        mime_type=normalized_mime,
        profile=user.profile_json or {},
        item_hint=item_hint,
    )
    if not inferred.is_food:
        return {
            "ok": False,
            "requires_confirmation": True,
            "reason": "no-food-detected",
            "suggested": {
                "item_name": inferred.item_name,
                "quantity": inferred.quantity,
                "serving_unit": inferred.serving_unit,
                "notes": inferred.notes,
                "confidence": inferred.confidence,
                "is_food": inferred.is_food,
                "items": [item.__dict__ for item in inferred.items],
            },
        }

    if inferred.confidence < settings.VISION_CONFIDENCE_THRESHOLD and not confirmed:
        return {
            "ok": False,
            "requires_confirmation": True,
            "reason": "low-confidence",
            "threshold": settings.VISION_CONFIDENCE_THRESHOLD,
            "suggested": {
                "item_name": inferred.item_name,
                "quantity": inferred.quantity,
                "serving_unit": inferred.serving_unit,
                "notes": inferred.notes,
                "confidence": inferred.confidence,
                "is_food": inferred.is_food,
                "items": [item.__dict__ for item in inferred.items],
            },
        }

    resolved_item_name = (item_name_override or inferred.item_name).strip()
    if not resolved_item_name:
        raise HTTPException(status_code=422, detail="resolved item_name cannot be empty")
    if quantity_override is not None and quantity_override <= 0:
        raise HTTPException(status_code=422, detail="quantity_override must be > 0 when provided")
    resolved_quantity = quantity_override if quantity_override is not None else inferred.quantity
    if resolved_quantity <= 0:
        resolved_quantity = 1.0

    event = models.FoodEvent(
        user_id=user.id,
        source="image",
        sku=None,
        merchant=merchant,
        item_name=resolved_item_name,
        quantity=resolved_quantity,
        occurred_at=datetime.utcnow(),
        raw_json={
            "image_upload": True,
            "filename": image.filename,
            "mime_type": image.content_type,
            "normalized_mime_type": normalized_mime,
            "bytes": len(image_bytes),
            "item_hint": item_hint,
            "confirmed": confirmed,
            "item_name_override": item_name_override,
            "quantity_override": quantity_override,
            "vision_model": inferred.model_version,
            "vision_quantity": inferred.quantity,
            "vision_confidence": inferred.confidence,
            "vision_is_food": inferred.is_food,
            "vision_items": [item.__dict__ for item in inferred.items],
            "vision_serving_unit": inferred.serving_unit,
            "vision_reasoning": inferred.reasoning,
            "vision_notes": inferred.notes,
        },
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    summary = pipeline.process_food_event(db, event)
    r = get_redis()
    if r is not None:
        pipeline.publish_score_update(r, user.id, summary)
    return summary


@router.post("/knot/session")
async def knot_session(user: models.User = Depends(require_role("patient"))) -> dict[str, Any]:
    try:
        return await knot_client.create_session(external_user_id=user.clerk_user_id)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Knot session failed: {e}")


@router.post("/knot/sync")
async def knot_sync(
    body: KnotSyncRequest,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    try:
        result = await knot_client_sync(db, user, body.merchant_id, body.merchant_name)
    except Exception as e:
        raise HTTPException(status_code=502, detail=f"Knot sync failed: {e}")

    r = get_redis()
    summaries = []
    for event in result["events"]:
        summary = pipeline.process_food_event(db, event)
        summaries.append(summary)
        if r is not None:
            pipeline.publish_score_update(r, user.id, summary)

    account = result["account"]
    return {
        "ok": True,
        "merchant_id": account.merchant_id,
        "merchant_name": account.merchant_name,
        "connection_status": account.connection_status,
        "transactions": result["transactions"],
        "events": len(result["events"]),
        "pages": result["pages"],
        "summaries": summaries,
    }


async def knot_client_sync(
    db: Session,
    user: models.User,
    merchant_id: int,
    merchant_name: str | None,
) -> dict[str, Any]:
    return await webhooks.sync_transactions_for_merchant(
        db,
        user,
        merchant_id=merchant_id,
        merchant_name=merchant_name,
    )
