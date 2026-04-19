"""Orchestrates: food event -> K2 Think score -> rolling score -> premium credit -> realtime push."""
from __future__ import annotations

import json
import logging
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db import models
from app.scoring import gemini as gemini_mod
from app.scoring import rules
from app.insurance import pricing

log = logging.getLogger(__name__)


async def infer_food_from_image(
    image_bytes: bytes,
    mime_type: str,
    profile: dict,
    item_hint: str | None = None,
) -> gemini_mod.FoodImageResult:
    return await gemini_mod.scan_food_image(
        image_bytes=image_bytes,
        mime_type=mime_type,
        profile=profile,
        item_hint=item_hint,
    )


def process_food_event(db: Session, event: models.FoodEvent) -> dict:
    """Score a new food event end-to-end and return a summary payload.

    Steps:
    1. K2 Think scores the food.
    2. Persist FoodScore.
    3. Recompute rolling user score.
    4. Recompute insurance credit + mock 835.
    5. Publish to Redis for WebSocket fan-out (done by caller).
    """
    user = event.user
    profile = user.profile_json or {}

    existing = db.query(models.FoodScore).filter(models.FoodScore.food_event_id == event.id).first()
    if existing:
        fs = existing
    else:
        result = gemini_mod.score_food(
            item_name=event.item_name,
            sku=event.sku,
            quantity=event.quantity,
            profile=profile,
        )
        fs = models.FoodScore(
            food_event_id=event.id,
            gemini_risk_score=result.metabolic_risk_score,
            glycemic_impact=result.glycemic_impact,
            reasoning=result.reasoning,
            model_version=result.model_version,
        )
        db.add(fs)
        db.commit()
        db.refresh(fs)

    rolling = rules.recompute_user_score(db, user)
    credit = pricing.recompute_credit(db, user, rolling)

    return {
        "event_id": event.id,
        "food_score": {
            "score": fs.gemini_risk_score,
            "glycemic_impact": fs.glycemic_impact,
            "reasoning": fs.reasoning,
            "model": fs.model_version,
        },
        "rolling": {
            "score": rolling.rolling_score,
            "risk_band": rolling.risk_band,
        },
        "premium": {
            "baseline_cents": user.baseline_premium_cents,
            "adjusted_cents": credit.adjusted_premium_cents,
            "credit_cents": credit.credit_cents,
        },
        "ts": datetime.now(timezone.utc).isoformat(),
    }


def publish_score_update(redis_client, user_id: int, payload: dict) -> None:
    """Publish a Redis message so the Socket.IO server can fan out to clients."""
    try:
        redis_client.publish(f"user:{user_id}:score", json.dumps(payload, default=str))
    except Exception as e:
        log.exception("Redis publish failed: %s", e)
