"""Patient-facing API: dashboard summary, food log, manual add, Knot session."""
from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from fastapi import APIRouter, BackgroundTasks, Depends, HTTPException, File, Form, UploadFile
from pydantic import BaseModel, Field
from sqlalchemy import and_, desc, or_
from sqlalchemy.orm import Session, joinedload

from app.auth.clerk import get_current_user, require_role
from app.db import models
from app.db.session import get_db
from app.ingestion import knot_client, webhooks
from app.ingestion._normalize import parse_timestamp, to_cents
from app.ingestion.knot_errors import (
    KnotAuthError,
    KnotError,
    KnotInvalidSessionError,
    KnotMerchantUnsupportedError,
    KnotRateLimitError,
    KnotServerError,
)
from app.scoring import gemini, pipeline
from app.scoring.gemini import NotFoodError
from app.redis_client import get_redis

router = APIRouter(prefix="/patient", tags=["patient"])

_KNOT_ERROR_STATUS: dict[type[KnotError], int] = {
    KnotInvalidSessionError: 409,
    KnotMerchantUnsupportedError: 422,
    KnotAuthError: 502,
    KnotRateLimitError: 503,
    KnotServerError: 502,
}


def _knot_http_exception(exc: KnotError) -> HTTPException:
    status = _KNOT_ERROR_STATUS.get(type(exc), 502)
    detail: dict[str, Any] = {"message": exc.message}
    if exc.error_code:
        detail["error_code"] = exc.error_code
    return HTTPException(status_code=status, detail=detail)

_PLACEHOLDER_ITEM_NAME = "Scoring photo…"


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


class KnotDisconnectRequest(BaseModel):
    merchant_id: int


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
    week_ago = datetime.utcnow() - timedelta(days=7)
    # Surface the most recently active Knot link regardless of connection
    # status. The "Reset DoorDash" flow flips status to "disconnected" but
    # leaves the synced FoodEvents in place — gating the panel on
    # connection_status would hide thousands of already-ingested rows the
    # user can still analyze. The connected/disconnected state is reported
    # separately so the UI can prompt to re-link if needed.
    latest_knot_account = (
        db.query(models.KnotAccount)
        .filter(models.KnotAccount.user_id == user.id)
        .order_by(desc(models.KnotAccount.last_synced_at), desc(models.KnotAccount.linked_at))
        .first()
    )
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
    # Pull every food event from the last 30 days so the timeline and the
    # score-explain card both see the full picture. Manual entries surface
    # even while they're still "Scoring…" because the user submitted them;
    # Knot rows only join the timeline once K2 has classified them as food.
    #
    # Scored Knot events are always included even when their `occurred_at`
    # falls outside the 30-day window — Knot's sandbox stamps synthetic
    # dates that can be months stale, and we still want those purchases to
    # appear in the timeline so the demo never goes empty.
    timeline_window_start = datetime.utcnow() - timedelta(days=30)
    recent_events_raw = (
        db.query(models.FoodEvent)
        .options(joinedload(models.FoodEvent.score))
        .outerjoin(models.FoodScore)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(
            or_(
                models.FoodEvent.occurred_at >= timeline_window_start,
                and_(
                    models.FoodEvent.source == "knot",
                    models.FoodScore.id.isnot(None),
                ),
            )
        )
        .order_by(desc(models.FoodEvent.occurred_at))
        .limit(500)
        .all()
    )
    event_payload: list[dict[str, Any]] = []
    for e in recent_events_raw:
        score = e.score
        raw = e.raw_json if isinstance(e.raw_json, dict) else {}
        scoring_status = raw.get("scoring_status")
        if scoring_status is None:
            scoring_status = "scored" if score else "pending"
        if e.source == "knot" and scoring_status != "scored":
            continue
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
            "scoring_status": scoring_status,
        })

    merchant_transactions_payload: list[dict[str, Any]] = []
    if latest_knot_account is not None:
        merchant_events_query = (
            db.query(models.FoodEvent)
            .options(joinedload(models.FoodEvent.score))
            .filter(models.FoodEvent.user_id == user.id)
            .filter(models.FoodEvent.source == "knot")
        )
        if latest_knot_account.merchant_name:
            merchant_events_query = merchant_events_query.filter(
                models.FoodEvent.merchant == latest_knot_account.merchant_name
            )
        # Only surface Knot rows the K2 worker has already finished scoring.
        # Pending and non-food rows stay hidden so the panel never flickers
        # placeholder cards. Cap at the 10 most recent scored items.
        merchant_events = (
            merchant_events_query.join(models.FoodScore)
            .order_by(desc(models.FoodEvent.occurred_at))
            .limit(10)
            .all()
        )
        for event in merchant_events:
            raw_json = event.raw_json if isinstance(event.raw_json, dict) else {}
            score = event.score
            if score is None:
                continue
            transaction = raw_json.get("transaction") if isinstance(raw_json.get("transaction"), dict) else {}
            merchant_transactions_payload.append(
                {
                    "id": event.id,
                    "source": "knot",
                    "source_ref": event.source_ref,
                    "item_name": event.item_name,
                    "merchant": event.merchant,
                    "quantity": event.quantity,
                    "unit_price_cents": event.unit_price_cents,
                    "occurred_at": event.occurred_at.isoformat(),
                    "transaction_id": transaction.get("id") or transaction.get("external_id"),
                    "score": score.gemini_risk_score,
                    "glycemic_impact": score.glycemic_impact,
                    "reasoning": score.reasoning,
                    "model": score.model_version,
                    "scoring_status": "scored",
                }
            )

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
        "knot": {
            "connected": (
                latest_knot_account is not None
                and latest_knot_account.connection_status == "connected"
            ),
            "connection_status": (
                latest_knot_account.connection_status if latest_knot_account else None
            ),
            "merchant_id": latest_knot_account.merchant_id if latest_knot_account else None,
            "merchant_name": latest_knot_account.merchant_name if latest_knot_account else None,
            "recent_transactions": merchant_transactions_payload,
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
async def add_food(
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
        summary = await pipeline.process_food_event_async(db, event)
    except NotFoodError as exc:
        db.delete(event)
        db.commit()
        raise HTTPException(status_code=422, detail=str(exc))
    r = get_redis()
    if r is not None:
        pipeline.publish_score_update(r, user.id, summary)
    return summary


@router.post("/food/image", status_code=202)
async def add_food_image(
    background_tasks: BackgroundTasks,
    image: UploadFile = File(...),
    quantity_override: float | None = Form(None),
    item_name_override: str | None = Form(None),
    item_hint: str | None = Form(None),
    merchant: str | None = Form(None),
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Persist the upload and queue scoring asynchronously.

    Returns 202 with the new event_id immediately. Vision extraction and K2
    Think scoring run as a FastAPI BackgroundTask; the score arrives at the
    client via the Socket.IO `score_update` channel instead of this response.
    """
    if not image.content_type or not image.content_type.startswith("image/"):
        raise HTTPException(status_code=422, detail="image must be an image/* file")
    image_bytes = await image.read()
    if not image_bytes:
        raise HTTPException(status_code=422, detail="uploaded image is empty")
    if len(image_bytes) > 10 * 1024 * 1024:
        raise HTTPException(status_code=413, detail="uploaded image must be <= 10MB")
    if quantity_override is not None and quantity_override <= 0:
        raise HTTPException(status_code=422, detail="quantity_override must be > 0 when provided")

    try:
        normalized_bytes, normalized_mime = gemini.normalize_image_for_vision(image_bytes)
    except ValueError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    explicit_item_hint = (item_hint or "").strip() or None
    resolved_quantity = quantity_override if quantity_override is not None else 1.0
    placeholder_name = (
        (item_name_override or "").strip()
        or explicit_item_hint
        or _PLACEHOLDER_ITEM_NAME
    )[:255]

    event = models.FoodEvent(
        user_id=user.id,
        source="image",
        sku=None,
        merchant=merchant,
        item_name=placeholder_name,
        quantity=resolved_quantity,
        occurred_at=datetime.utcnow(),
        raw_json={
            "image_upload": True,
            "filename": image.filename,
            "mime_type": image.content_type,
            "normalized_mime_type": normalized_mime,
            "bytes": len(image_bytes),
            "item_hint": item_hint,
            "item_name_override": item_name_override,
            "quantity_override": quantity_override,
            "scoring_status": "pending",
        },
    )
    db.add(event)
    db.commit()
    db.refresh(event)

    background_tasks.add_task(
        pipeline.process_image_event_in_background,
        event_id=event.id,
        user_id=user.id,
        normalized_bytes=normalized_bytes,
        normalized_mime=normalized_mime,
        explicit_item_hint=explicit_item_hint,
        item_name_override=item_name_override,
    )

    return {
        "event_id": event.id,
        "status": "scoring",
        "item_name": placeholder_name,
        "quantity": resolved_quantity,
        "scoring_status": "pending",
        "ts": datetime.utcnow().isoformat(),
    }


@router.post("/knot/session")
async def knot_session(user: models.User = Depends(require_role("patient"))) -> dict[str, Any]:
    try:
        return await knot_client.create_session(external_user_id=user.clerk_user_id)
    except KnotError as exc:
        raise _knot_http_exception(exc)


@router.post("/knot/sync")
async def knot_sync(
    body: KnotSyncRequest,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Pull merchant transactions, then schedule K2 scoring as a detached task.

    Returns immediately after ingestion. We use `asyncio.create_task` rather
    than FastAPI `BackgroundTasks` so the scoring loop runs detached from the
    request lifecycle — otherwise uvicorn's graceful-reload waits for the
    long K2 loop to drain, which makes the dev server appear hung.

    The K2 semaphore in the gemini module throttles concurrent scoring calls.
    The scoring worker scores events one at a time and publishes each result
    over Socket.IO, so the dashboard fills in live.
    """
    import asyncio

    try:
        result = await knot_client_sync(db, user, body.merchant_id, body.merchant_name)
    except KnotError as exc:
        raise _knot_http_exception(exc)

    new_event_ids = [event.id for event in result["events"]]
    if new_event_ids:
        # Cap to the most recent N to keep K2 spend predictable per sync.
        scoring_batch = new_event_ids[:60]
        asyncio.create_task(
            pipeline.score_knot_events_in_background(
                event_ids=scoring_batch,
                user_id=user.id,
            )
        )
    else:
        scoring_batch = []

    account = result["account"]
    return {
        "ok": True,
        "merchant_id": account.merchant_id,
        "merchant_name": account.merchant_name,
        "connection_status": account.connection_status,
        "transactions": result["transactions"],
        "events": len(new_event_ids),
        "pages": result["pages"],
        "scoring_scheduled": len(scoring_batch),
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


@router.post("/knot/disconnect")
async def knot_disconnect(
    body: KnotDisconnectRequest,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Clear a stuck Knot merchant link so the user can re-authenticate.

    Calls Knot's POST /accounts/unlink to wipe their server-side state,
    then marks our local KnotAccount as disconnected with a fresh cursor so
    the next sync starts clean. Idempotent — succeeds even if no local
    account row exists yet.
    """
    try:
        result = await knot_client.disconnect_account(
            external_user_id=user.clerk_user_id,
            merchant_id=body.merchant_id,
        )
    except KnotError as exc:
        raise _knot_http_exception(exc)

    account = (
        db.query(models.KnotAccount)
        .filter(models.KnotAccount.user_id == user.id)
        .filter(models.KnotAccount.merchant_id == body.merchant_id)
        .first()
    )
    if account is not None:
        account.connection_status = "disconnected"
        account.sync_cursor = None
        account.raw_json = {**(account.raw_json or {}), "disconnected_via": "patient_route"}
        db.commit()

    return {
        "ok": True,
        "merchant_id": body.merchant_id,
        "knot": result,
        "local_account_cleared": account is not None,
    }


@router.get("/knot/transactions/{transaction_id}")
async def get_knot_transaction(
    transaction_id: str,
    user: models.User = Depends(require_role("patient")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    """Return SKU-level details for one Knot transaction owned by the caller.

    Authorization is enforced by checking that the caller has at least one
    ingested FoodEvent referencing this transaction id (`source_ref` like
    `knot:{transaction_id}:%`). Anyone else gets a 404 — we never reveal
    whether the transaction exists in Knot but belongs to a different user.
    """
    owns_transaction = (
        db.query(models.FoodEvent.id)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .filter(models.FoodEvent.source_ref.like(f"knot:{transaction_id}:%"))
        .first()
    )
    if owns_transaction is None:
        raise HTTPException(status_code=404, detail="Transaction not found for this user")

    try:
        raw = await knot_client.get_transaction_by_id(transaction_id)
    except KnotError as exc:
        raise _knot_http_exception(exc)
    if not raw:
        raise HTTPException(status_code=404, detail="Knot returned no transaction body")

    merchant = raw.get("merchant") if isinstance(raw.get("merchant"), dict) else None
    price = raw.get("price") if isinstance(raw.get("price"), dict) else {}
    products_payload = raw.get("products") or raw.get("line_items") or []

    products: list[dict[str, Any]] = []
    for product in products_payload:
        if not isinstance(product, dict):
            continue
        product_price = product.get("price") if isinstance(product.get("price"), dict) else {}
        products.append({
            "sku": product.get("sku") or product.get("external_id"),
            "name": product.get("name") or product.get("description") or "Unknown item",
            "description": product.get("description"),
            "quantity": product.get("quantity"),
            "unit_price_cents": to_cents(product_price.get("unit_price")),
            "total_cents": to_cents(product_price.get("total")),
            "image_url": product.get("image_url"),
        })

    occurred_at = parse_timestamp(raw.get("datetime") or raw.get("date") or raw.get("timestamp"))

    return {
        "transaction_id": raw.get("id") or transaction_id,
        "external_id": raw.get("external_id"),
        "merchant": merchant,
        "occurred_at": occurred_at.isoformat(),
        "order_status": raw.get("order_status"),
        "total_cents": to_cents(price.get("total") or raw.get("amount")),
        "subtotal_cents": to_cents(price.get("sub_total")),
        "currency": price.get("currency"),
        "url": raw.get("url"),
        "products": products,
    }
