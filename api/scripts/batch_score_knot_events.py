"""Batch-score every Knot FoodEvent for a user with the real K2 scorer.

Why this exists
---------------
The keyword-based heuristic scorer is too brittle for the demo: it either
flags real food as non-food or scores everything 50. This script replaces the
heuristic pass with a true K2 Think scoring loop that:

1. Picks up every Knot event for the user that either (a) has no FoodScore,
   or (b) was scored by the heuristic fallback (`model_version` starts with
   `heuristic`).
2. Streams them through ``score_food_async`` with bounded concurrency. The
   K2 client already enforces ``K2THINK_MAX_CONCURRENT_REQUESTS`` via an
   internal semaphore, so this script just spawns ``--workers`` tasks.
3. Persists a fresh FoodScore per event (replacing any heuristic row).
4. After the full pass, replays a small UserScore history across the
   rolling window so the trend chart shows real movement, then recomputes
   the live rolling score + insurance credit.
5. Is fully resumable — re-running picks up wherever it left off because
   the query for "needs scoring" naturally shrinks as rows land.

Usage (inside the api container, intended to be left running overnight):
    docker compose exec -T api python -m scripts.batch_score_knot_events \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx \
        --workers 4 \
        --log-every 50

Add ``--limit N`` to cap the run (useful for smoke tests).
Add ``--include-heuristic`` (default) to overwrite heuristic rows; pass
``--no-include-heuristic`` to score only events that have no FoodScore.
"""
from __future__ import annotations

import argparse
import asyncio
import logging
import sys
import time
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import models
from app.db.session import SessionLocal
from app.insurance import pricing
from app.scoring import gemini, rules

log = logging.getLogger("batch_score_knot_events")

ROLLING_WINDOW_DAYS = rules.ROLLING_WINDOW_DAYS
TREND_SAMPLE_INTERVAL_HOURS = 12


def configure_logging(verbose: bool) -> None:
    logging.basicConfig(
        level=logging.DEBUG if verbose else logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
        stream=sys.stdout,
    )


def collect_targets(
    db: Session,
    user: models.User,
    *,
    include_heuristic: bool,
    limit: int | None,
) -> list[int]:
    """Return event ids that need real K2 scoring."""
    query = (
        db.query(models.FoodEvent.id)
        .outerjoin(models.FoodScore)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
    )
    if include_heuristic:
        query = query.filter(
            (models.FoodScore.id.is_(None))
            | (models.FoodScore.model_version.ilike("heuristic%"))
        )
    else:
        query = query.filter(models.FoodScore.id.is_(None))
    query = query.order_by(models.FoodEvent.occurred_at.desc())
    if limit is not None:
        query = query.limit(limit)
    return [row[0] for row in query.all()]


async def score_one_event(
    semaphore: asyncio.Semaphore,
    event_id: int,
    user_id: int,
    profile: dict,
) -> dict:
    """Score one event in its own session so writes don't contend."""
    async with semaphore:
        db: Session = SessionLocal()
        try:
            event = db.get(models.FoodEvent, event_id)
            if event is None:
                return {"event_id": event_id, "status": "missing"}
            try:
                result = await gemini.score_food_async(
                    item_name=event.item_name or "",
                    sku=event.sku,
                    quantity=event.quantity,
                    profile=profile,
                )
            except gemini.NotFoodError as exc:
                db.query(models.FoodScore).filter(
                    models.FoodScore.food_event_id == event.id
                ).delete(synchronize_session=False)
                raw = dict(event.raw_json or {})
                raw["scoring_status"] = "failed"
                raw["scoring_failure_reason"] = str(exc)
                event.raw_json = raw
                db.commit()
                return {"event_id": event_id, "status": "not_food"}
            except Exception as exc:
                log.exception("Scoring failed for event %s: %s", event_id, exc)
                return {"event_id": event_id, "status": "error", "error": str(exc)}
            db.query(models.FoodScore).filter(
                models.FoodScore.food_event_id == event.id
            ).delete(synchronize_session=False)
            db.add(
                models.FoodScore(
                    food_event_id=event.id,
                    gemini_risk_score=result.metabolic_risk_score,
                    glycemic_impact=result.glycemic_impact,
                    reasoning=result.reasoning,
                    model_version=result.model_version,
                )
            )
            raw = dict(event.raw_json or {})
            raw["scoring_status"] = "scored"
            raw.pop("scoring_failure_reason", None)
            event.raw_json = raw
            db.commit()
            return {
                "event_id": event_id,
                "status": "scored",
                "score": result.metabolic_risk_score,
                "model": result.model_version,
            }
        finally:
            db.close()


async def run_batch(
    event_ids: list[int],
    user_id: int,
    profile: dict,
    *,
    workers: int,
    log_every: int,
) -> dict[str, int]:
    semaphore = asyncio.Semaphore(workers)
    started = time.time()
    counts: dict[str, int] = {"scored": 0, "not_food": 0, "missing": 0, "error": 0}
    pending: list[asyncio.Task] = []
    for event_id in event_ids:
        task = asyncio.create_task(
            score_one_event(semaphore, event_id, user_id, profile)
        )
        pending.append(task)
    completed = 0
    for coro in asyncio.as_completed(pending):
        outcome = await coro
        status = outcome.get("status", "error")
        counts[status] = counts.get(status, 0) + 1
        completed += 1
        if completed % log_every == 0 or completed == len(event_ids):
            elapsed = time.time() - started
            rate = completed / elapsed if elapsed > 0 else 0.0
            remaining = len(event_ids) - completed
            eta_s = remaining / rate if rate > 0 else float("inf")
            log.info(
                "progress %d/%d (%.1f/s, eta %s) scored=%d not_food=%d error=%d",
                completed,
                len(event_ids),
                rate,
                _format_eta(eta_s),
                counts["scored"],
                counts["not_food"],
                counts["error"],
            )
    return counts


def _format_eta(seconds: float) -> str:
    if seconds == float("inf"):
        return "?"
    minutes, secs = divmod(int(seconds), 60)
    hours, minutes = divmod(minutes, 60)
    if hours:
        return f"{hours}h{minutes:02d}m"
    if minutes:
        return f"{minutes}m{secs:02d}s"
    return f"{secs}s"


def backfill_user_score_history(db: Session, user: models.User) -> int:
    """Replay UserScore rows across the rolling window so the trend chart moves."""
    now = datetime.utcnow()
    window_start = now - timedelta(days=ROLLING_WINDOW_DAYS)
    rows = (
        db.query(models.FoodEvent.occurred_at, models.FoodScore.gemini_risk_score)
        .join(models.FoodScore, models.FoodScore.food_event_id == models.FoodEvent.id)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(
            models.FoodEvent.occurred_at >= window_start - timedelta(days=ROLLING_WINDOW_DAYS)
        )
        .all()
    )
    if not rows:
        return 0
    pairs = [(r[0], r[1]) for r in rows]
    db.query(models.UserScore).filter(
        models.UserScore.user_id == user.id,
        models.UserScore.computed_at >= window_start,
    ).delete(synchronize_session=False)
    baseline_a1c = float((user.profile_json or {}).get("baseline_A1C", 5.9))
    written = 0
    checkpoint = window_start
    step = timedelta(hours=TREND_SAMPLE_INTERVAL_HOURS)
    while checkpoint <= now:
        visible = [p for p in pairs if p[0] <= checkpoint]
        rolling = rules.compute_rolling_score(visible, now=checkpoint)
        band = rules.ada_band(rolling, baseline_a1c)
        db.add(
            models.UserScore(
                user_id=user.id,
                window_start=checkpoint - timedelta(days=ROLLING_WINDOW_DAYS),
                window_end=checkpoint,
                rolling_score=rolling,
                risk_band=band,
                computed_at=checkpoint,
            )
        )
        written += 1
        checkpoint += step
    db.commit()
    return written


async def amain() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clerk_user_id", help="Clerk user id, e.g. user_2abc...")
    parser.add_argument("--workers", type=int, default=None,
                        help="Concurrent K2 requests (default: K2THINK_MAX_CONCURRENT_REQUESTS)")
    parser.add_argument("--limit", type=int, default=None,
                        help="Cap the number of events scored (smoke testing)")
    parser.add_argument("--log-every", type=int, default=25,
                        help="Log progress every N events")
    parser.add_argument("--include-heuristic", action=argparse.BooleanOptionalAction,
                        default=True,
                        help="Re-score events that were previously heuristic-scored")
    parser.add_argument("--verbose", action="store_true")
    args = parser.parse_args()
    configure_logging(args.verbose)
    settings = get_settings()
    workers = args.workers or max(1, int(settings.K2THINK_MAX_CONCURRENT_REQUESTS))

    db: Session = SessionLocal()
    try:
        user = (
            db.query(models.User)
            .filter(models.User.clerk_user_id == args.clerk_user_id)
            .first()
        )
        if user is None:
            log.error("no user with clerk_user_id=%r", args.clerk_user_id)
            sys.exit(1)
        profile = user.profile_json or {}
        targets = collect_targets(
            db,
            user,
            include_heuristic=args.include_heuristic,
            limit=args.limit,
        )
        log.info(
            "user id=%s email=%r — %d events queued for K2 scoring (workers=%d)",
            user.id,
            user.email,
            len(targets),
            workers,
        )
        if not targets:
            log.info("nothing to do; everything already scored.")
            return
    finally:
        db.close()

    counts = await run_batch(
        targets,
        user_id=user.id,
        profile=profile,
        workers=workers,
        log_every=args.log_every,
    )
    log.info("batch complete: %s", counts)

    db = SessionLocal()
    try:
        user = (
            db.query(models.User)
            .filter(models.User.clerk_user_id == args.clerk_user_id)
            .first()
        )
        if user is None:
            return
        history_written = backfill_user_score_history(db, user)
        log.info("wrote %d UserScore checkpoints", history_written)
        rolling = rules.recompute_user_score(db, user, commit=False)
        credit = pricing.recompute_credit(db, user, rolling)
        db.commit()
        log.info(
            "live rolling score=%.2f band=%s events_in_window=%d adjusted_premium_cents=%d",
            rolling.rolling_score,
            rolling.risk_band,
            rolling.event_count,
            credit.adjusted_premium_cents,
        )
    finally:
        db.close()


def main() -> None:
    asyncio.run(amain())


if __name__ == "__main__":
    main()
