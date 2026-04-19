"""Orchestrates: food event -> K2 Think score -> rolling score -> premium credit -> realtime push."""
from __future__ import annotations

import asyncio
import json
import logging
import re
from datetime import datetime, timezone

from sqlalchemy.orm import Session

from app.db import models
from app.scoring import gemini as gemini_mod
from app.scoring import rules
from app.insurance import pricing

log = logging.getLogger(__name__)

_OBSERVED_ITEM_CONTEXT = re.compile(
    r"(?i)observed\s+items?(?:\s*\([^)]*\))?\s*:\s*(.+)",
)
_VISIBLE_TEXT_CONTEXT = re.compile(r"(?i)visible\s+text\s*:\s*(.+)")

_GENERIC_NAME_TOKENS = {
    "",
    "food",
    "meal",
    "drink",
    "beverage",
    "unknown",
    "scoring photo…",
    "scoring photo",
    "meal from uploaded photo",
}


def _is_generic_name(value: str | None) -> bool:
    if not value:
        return True
    return value.strip().lower() in _GENERIC_NAME_TOKENS


def infer_item_name_from_context(context: str | None) -> str | None:
    """Infer a usable item name from vision context text."""
    if not context:
        return None
    candidate = ""
    visible_text = ""
    for line in context.splitlines():
        stripped = line.strip()
        if not stripped:
            continue
        obs = _OBSERVED_ITEM_CONTEXT.search(stripped)
        if obs:
            candidate = re.sub(r"^[*_`:\s\-]+", "", obs.group(1)).strip()
            continue
        vis = _VISIBLE_TEXT_CONTEXT.search(stripped)
        if vis:
            visible_text = re.sub(r"^[*_`:\s\-]+", "", vis.group(1)).strip()
            continue
        if stripped.lower().startswith("observed item"):
            candidate = stripped.split(":", 1)[1].strip() if ":" in stripped else ""
        elif stripped.lower().startswith("visible text"):
            visible_text = stripped.split(":", 1)[1].strip() if ":" in stripped else ""

    cleaned = re.sub(r"^[\-\*\d\.\)\s]+", "", candidate).strip()
    primary = re.split(r"\s*(?:,|;|\||/)\s*", cleaned, maxsplit=1)[0].strip(" .:-")
    generic_primary = primary.lower() in {"beverage can", "drink can", "can", "beverage", "drink"}

    if visible_text:
        text = re.sub(r"\s+", " ", visible_text).strip()
        upper = text.upper()
        if "CELSIUS" in upper:
            flavor = None
            for token in ("TROPICAL VIBE", "SPARKLING ORANGE", "PEACH VIBE", "ARCTIC VIBE"):
                if token in upper:
                    flavor = token.title()
                    break
            return f"Celsius {flavor}"[:255] if flavor else "Celsius Energy Drink"
        tokens = [t for t in re.split(r"[^A-Za-z0-9]+", text) if t]
        if generic_primary and tokens:
            return " ".join(tokens[:4])[:255]

    return primary[:255] if primary else None


def extract_visible_text_from_context(context: str | None) -> str | None:
    if not context:
        return None
    for line in context.splitlines():
        stripped = line.strip()
        if stripped.lower().startswith("visible text"):
            text = stripped.split(":", 1)[1].strip() if ":" in stripped else ""
            if text and text.lower() != "none":
                return re.sub(r"\s+", " ", text)[:255]
    return None


def _build_scoring_evidence(event: models.FoodEvent) -> dict | None:
    raw = event.raw_json or {}
    if not isinstance(raw, dict):
        return None

    def _trim_text(value: object, max_chars: int) -> str | None:
        if not isinstance(value, str):
            return None
        compact = re.sub(r"\s+", " ", value).strip()
        if not compact:
            return None
        return compact[:max_chars]

    item_hint = _trim_text(raw.get("item_hint"), 80)
    context_item = _trim_text(raw.get("vision_context_item_name"), 80)
    vision_notes = _trim_text(raw.get("vision_notes"), 180)
    vision_ocr_text = _trim_text(raw.get("vision_ocr_text"), 120)
    serving_unit = _trim_text(raw.get("vision_serving_unit"), 24)

    ingredients_raw = raw.get("vision_ingredients")
    ingredients: list[str] = []
    if isinstance(ingredients_raw, list):
        for part in ingredients_raw[:6]:
            trimmed = _trim_text(part, 40)
            if trimmed:
                ingredients.append(trimmed)

    items_raw = raw.get("vision_items")
    vision_items: list[dict[str, object]] = []
    if isinstance(items_raw, list):
        for item in items_raw[:3]:
            if not isinstance(item, dict):
                continue
            name = _trim_text(item.get("name"), 60)
            if not name:
                continue
            compact_item: dict[str, object] = {"name": name}
            quantity = item.get("quantity")
            if isinstance(quantity, (int, float)):
                compact_item["quantity"] = round(float(quantity), 2)
            unit = _trim_text(item.get("serving_unit"), 16)
            if unit:
                compact_item["unit"] = unit
            vision_items.append(compact_item)

    confidence = raw.get("vision_confidence")
    vision_confidence = round(float(confidence), 2) if isinstance(confidence, (int, float)) else None
    evidence = {
        "item_hint": item_hint,
        "vision_context_item_name": context_item,
        "vision_items": vision_items or None,
        "vision_notes": vision_notes,
        "vision_ocr_text": vision_ocr_text,
        "vision_ingredients": ingredients or None,
        "vision_serving_unit": serving_unit,
        "vision_confidence": vision_confidence,
    }
    cleaned = {k: v for k, v in evidence.items() if v not in (None, "", [], {})}
    return cleaned or None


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


async def infer_food_context(
    image_bytes: bytes,
    mime_type: str,
    profile: dict,
    item_hint: str | None = None,
) -> dict[str, str | None]:
    return await gemini_mod.scan_food_image_context(
        image_bytes=image_bytes,
        mime_type=mime_type,
        profile=profile,
        item_hint=item_hint,
    )


def _build_summary(
    event: models.FoodEvent,
    fs: models.FoodScore,
    rolling,
    credit: models.InsuranceCredit,
) -> dict:
    user = event.user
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


def _persist_score_and_aggregates(
    db: Session,
    event: models.FoodEvent,
    score_result: gemini_mod.FoodScoreResult,
) -> dict:
    """Persist FoodScore + UserScore + InsuranceCredit in a single transaction."""
    user = event.user
    fs = models.FoodScore(
        food_event_id=event.id,
        gemini_risk_score=score_result.metabolic_risk_score,
        glycemic_impact=score_result.glycemic_impact,
        reasoning=score_result.reasoning,
        model_version=score_result.model_version,
    )
    db.add(fs)
    db.flush()
    rolling = rules.recompute_user_score(db, user)
    credit = pricing.recompute_credit(db, user, rolling)
    db.commit()
    db.refresh(fs)
    db.refresh(credit)
    return _build_summary(event, fs, rolling, credit)


async def process_food_event_async(db: Session, event: models.FoodEvent) -> dict:
    """Async hot path. Scores via single LLM round-trip, then commits once."""
    user = event.user
    profile = user.profile_json or {}

    existing = (
        db.query(models.FoodScore)
        .filter(models.FoodScore.food_event_id == event.id)
        .first()
    )
    if existing is not None:
        rolling = rules.recompute_user_score(db, user)
        credit = pricing.recompute_credit(db, user, rolling)
        db.commit()
        db.refresh(credit)
        return _build_summary(event, existing, rolling, credit)

    score_result = await gemini_mod.score_food_async(
        item_name=event.item_name,
        sku=event.sku,
        quantity=event.quantity,
        profile=profile,
        evidence=_build_scoring_evidence(event),
    )
    return _persist_score_and_aggregates(db, event, score_result)


def process_food_event(db: Session, event: models.FoodEvent) -> dict:
    """Sync wrapper for callers that already run in a worker thread."""
    user = event.user
    profile = user.profile_json or {}

    existing = (
        db.query(models.FoodScore)
        .filter(models.FoodScore.food_event_id == event.id)
        .first()
    )
    if existing is not None:
        rolling = rules.recompute_user_score(db, user)
        credit = pricing.recompute_credit(db, user, rolling)
        db.commit()
        db.refresh(credit)
        return _build_summary(event, existing, rolling, credit)

    score_result = gemini_mod.score_food(
        item_name=event.item_name,
        sku=event.sku,
        quantity=event.quantity,
        profile=profile,
        evidence=_build_scoring_evidence(event),
    )
    return _persist_score_and_aggregates(db, event, score_result)


def publish_score_update(redis_client, user_id: int, payload: dict) -> None:
    """Publish a Redis message so the Socket.IO server can fan out to clients."""
    try:
        redis_client.publish(f"user:{user_id}:score", json.dumps(payload, default=str))
    except Exception as e:
        log.exception("Redis publish failed: %s", e)


def _mark_event_failed(
    db: Session,
    event: models.FoodEvent,
    user_id: int,
    reason: str,
) -> None:
    """Persist scoring failure on the event and publish a status to the client."""
    from app.redis_client import get_redis

    log.error(
        "Marking event %s (user %s, source=%s, item=%r) as failed: %s",
        event.id,
        user_id,
        event.source,
        event.item_name,
        reason,
    )
    raw = dict(event.raw_json or {})
    raw["scoring_status"] = "failed"
    raw["scoring_failure_reason"] = reason
    event.raw_json = raw
    db.commit()
    redis_client = get_redis()
    if redis_client is None:
        return
    publish_score_update(
        redis_client,
        user_id,
        {
            "event_id": event.id,
            "scoring_status": "failed",
            "reason": reason,
            "ts": datetime.now(timezone.utc).isoformat(),
        },
    )


async def score_knot_events_in_background(
    event_ids: list[int],
    user_id: int,
) -> None:
    """Score a batch of freshly-ingested Knot events one at a time.

    Runs after the HTTP response has flushed so the SDK callback can return
    fast. Each event goes through `process_food_event_async` (which respects
    the K2 semaphore for upstream throttling). Successful scores publish via
    Socket.IO; non-food items are marked failed so the dashboard can drop
    them. Pipeline errors fall back to the heuristic scorer rather than
    leaving the event stuck in "scoring".
    """
    from app.db.session import SessionLocal
    from app.redis_client import get_redis

    redis_client = get_redis()
    for event_id in event_ids:
        db: Session = SessionLocal()
        try:
            event = db.get(models.FoodEvent, event_id)
            if event is None:
                continue
            raw = dict(event.raw_json or {})
            raw["scoring_status"] = "scoring"
            event.raw_json = raw
            db.commit()
            db.refresh(event)
            try:
                summary = await process_food_event_async(db, event)
            except gemini_mod.NotFoodError as exc:
                _mark_event_failed(db, event, user_id, str(exc))
                continue
            except Exception as exc:
                log.exception("Knot scoring failed for event %s: %s", event_id, exc)
                try:
                    db.rollback()
                except Exception:
                    log.exception("Rollback failed for event %s", event_id)
                fallback_name = event.item_name
                try:
                    fallback_result = gemini_mod.score_food_heuristic(fallback_name)
                    summary = _persist_score_and_aggregates(db, event, fallback_result)
                    raw = dict(event.raw_json or {})
                    raw["scoring_status"] = "scored"
                    raw["scoring_fallback"] = "heuristic_after_pipeline_error"
                    raw["scoring_fallback_reason"] = f"{type(exc).__name__}: {exc}"
                    event.raw_json = raw
                    db.commit()
                except gemini_mod.NotFoodError:
                    _mark_event_failed(db, event, user_id, str(exc))
                    continue
                except Exception as recover_exc:
                    log.exception(
                        "Heuristic recovery failed for Knot event %s: %s",
                        event_id,
                        recover_exc,
                    )
                    _mark_event_failed(db, event, user_id, f"scoring pipeline error: {exc}")
                    continue
            raw = dict(event.raw_json or {})
            raw["scoring_status"] = "scored"
            event.raw_json = raw
            db.commit()
            if redis_client is not None:
                publish_score_update(redis_client, user_id, summary)
        finally:
            db.close()


async def process_image_event_in_background(
    event_id: int,
    user_id: int,
    normalized_bytes: bytes,
    normalized_mime: str,
    explicit_item_hint: str | None,
    item_name_override: str | None,
) -> None:
    """Run vision context + scoring after the HTTP response has already been sent.

    Lets `/patient/food/image` return immediately so reverse proxies / ngrok do
    not time out on slow Ollama calls. The score arrives on the client via the
    existing Socket.IO `score_update` channel.
    """
    from app.db.session import SessionLocal
    from app.redis_client import get_redis

    db: Session = SessionLocal()  # background task owns its own session
    try:
        event = db.get(models.FoodEvent, event_id)
        if event is None:
            log.warning("Background scoring: event %s not found", event_id)
            return

        profile = (event.user.profile_json or {}) if event.user else {}

        # Run structured vision first, then optional context. This lowers external
        # model pressure when multiple users upload simultaneously.
        try:
            json_outcome = await gemini_mod.scan_food_image(
                image_bytes=normalized_bytes,
                mime_type=normalized_mime,
                profile=profile,
                item_hint=explicit_item_hint,
            )
        except BaseException as exc:
            json_outcome = exc
        if isinstance(json_outcome, BaseException):
            log.exception(
                "Background vision (JSON) failed for event %s: %s", event_id, json_outcome
            )
            image_result = None
        else:
            image_result = json_outcome

        try:
            context_outcome = await gemini_mod.scan_food_image_context(
                image_bytes=normalized_bytes,
                mime_type=normalized_mime,
                profile=profile,
                item_hint=explicit_item_hint,
            )
        except BaseException as exc:
            context_outcome = exc
        if isinstance(context_outcome, BaseException):
            log.exception(
                "Background vision (context) failed for event %s: %s", event_id, context_outcome
            )
            context_result: dict[str, str | None] = {"context": None, "model_version": None}
        else:
            context_result = context_outcome

        contextual_item_name = infer_item_name_from_context(context_result.get("context"))
        context_visible_text = extract_visible_text_from_context(context_result.get("context"))

        json_item_name: str | None = None
        json_is_food = True
        json_confidence = 0.0
        json_model = None
        if image_result is not None:
            json_model = image_result.model_version
            json_confidence = float(getattr(image_result, "confidence", 0.0) or 0.0)
            json_is_food = bool(getattr(image_result, "is_food", True))
            # Use JSON/item_name whenever it is specific. `heuristic-v1` here means the
            # structured vision call failed and scan_food_image returned a local fallback;
            # that fallback may still carry a good item_hint label and must not be dropped.
            if json_model and not _is_generic_name(image_result.item_name):
                json_item_name = image_result.item_name

        resolved_item_name = (
            (item_name_override or "").strip()
            or (json_item_name or "").strip()
            or (explicit_item_hint or "").strip()
            or (contextual_item_name or "").strip()
            or "Meal from uploaded photo"
        )[:255]

        raw = dict(event.raw_json or {})
        raw["vision_model"] = json_model or context_result.get("model_version")
        raw["vision_context"] = context_result.get("context")
        raw["vision_context_item_name"] = contextual_item_name
        if context_visible_text and not raw.get("vision_ocr_text"):
            raw["vision_ocr_text"] = context_visible_text
        if image_result is not None:
            raw["vision_items"] = [
                {
                    "name": item.name,
                    "quantity": item.quantity,
                    "serving_unit": item.serving_unit,
                }
                for item in image_result.items
            ]
            raw["vision_notes"] = image_result.notes
            raw["vision_ocr_text"] = image_result.ocr_text
            raw["vision_ingredients"] = image_result.ingredients
            raw["vision_serving_unit"] = image_result.serving_unit
            raw["vision_confidence"] = json_confidence
            raw["vision_is_food"] = json_is_food
            raw["vision_item_name"] = image_result.item_name

        if image_result is not None and not json_is_food and json_confidence >= 0.7:
            context_recognized_food = bool(
                contextual_item_name and not _is_generic_name(contextual_item_name)
            )
            hint_provided = bool((explicit_item_hint or "").strip())
            override_provided = bool((item_name_override or "").strip())
            if context_recognized_food or hint_provided or override_provided:
                log.info(
                    "Event %s: JSON vision flagged not-food (conf=%.2f) but context/hint "
                    "produced food-like name %r — proceeding with scoring.",
                    event_id,
                    json_confidence,
                    contextual_item_name or explicit_item_hint or item_name_override,
                )
            else:
                event.raw_json = raw
                _mark_event_failed(db, event, user_id, "image not recognized as food")
                return

        raw["scoring_status"] = "scoring"
        event.item_name = resolved_item_name
        event.raw_json = raw
        db.commit()
        db.refresh(event)

        try:
            summary = await process_food_event_async(db, event)
        except gemini_mod.NotFoodError as exc:
            log.warning("Background scoring rejected non-food event %s: %s", event_id, exc)
            if event.source == "image":
                fallback_name = (
                    (explicit_item_hint or "").strip()
                    or (contextual_item_name or "").strip()
                    or event.item_name
                )
                try:
                    fallback_result = gemini_mod.score_food_heuristic(fallback_name)
                except gemini_mod.NotFoodError:
                    _mark_event_failed(db, event, user_id, str(exc))
                    return
                summary = _persist_score_and_aggregates(db, event, fallback_result)
                raw = dict(event.raw_json or {})
                raw["scoring_status"] = "scored"
                raw["scoring_fallback"] = "heuristic_after_not_food"
                raw["scoring_fallback_reason"] = str(exc)
                event.raw_json = raw
                db.commit()
            else:
                _mark_event_failed(db, event, user_id, str(exc))
                return
        except Exception as exc:
            log.exception("Background scoring pipeline failed for event %s: %s", event_id, exc)
            try:
                db.rollback()
            except Exception:
                log.exception("Rollback failed for event %s", event_id)
            fallback_name = (
                (item_name_override or "").strip()
                or (explicit_item_hint or "").strip()
                or (contextual_item_name or "").strip()
                or event.item_name
            )
            try:
                fallback_result = gemini_mod.score_food_heuristic(fallback_name)
                summary = _persist_score_and_aggregates(db, event, fallback_result)
                raw = dict(event.raw_json or {})
                raw["scoring_status"] = "scored"
                raw["scoring_fallback"] = "heuristic_after_pipeline_error"
                raw["scoring_fallback_reason"] = f"{type(exc).__name__}: {exc}"
                event.raw_json = raw
                db.commit()
                log.warning(
                    "Event %s recovered with heuristic scorer after pipeline error.",
                    event_id,
                )
            except gemini_mod.NotFoodError:
                _mark_event_failed(
                    db, event, user_id, f"scoring pipeline error: {exc}"
                )
                return
            except Exception as recover_exc:
                log.exception(
                    "Heuristic recovery failed for event %s: %s", event_id, recover_exc
                )
                _mark_event_failed(
                    db, event, user_id, f"scoring pipeline error: {exc}"
                )
                return

        raw = dict(event.raw_json or {})
        raw["scoring_status"] = "scored"
        event.raw_json = raw
        db.commit()

        redis_client = get_redis()
        if redis_client is not None:
            publish_score_update(redis_client, user_id, summary)
    finally:
        db.close()
