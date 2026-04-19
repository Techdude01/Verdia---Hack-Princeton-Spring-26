"""Score every unscored Knot FoodEvent for a user using the heuristic scorer.

Why this exists
---------------
The full pipeline scores Knot events one-at-a-time against K2 Think, which
is too slow when 3,000+ DoorDash transactions land at once and the user
kills the long-running sync. This script catches the leftovers in a single
pass:

1. Heuristic-score every Knot FoodEvent that has no FoodScore row yet.
2. Mark non-food items (toiletries, batteries, etc.) as ``scoring_status=
   "failed"`` so the dashboard can ignore them.
3. After scoring, replay a small history of ``UserScore`` rows distributed
   across the rolling window so the trend chart shows how the rolling score
   moved as DoorDash purchases came in (instead of one fat dot at "now").
4. Recompute the live rolling score + insurance credit one final time so
   the dashboard reflects the new picture immediately.

Usage (inside the api container):
    docker compose exec api python -m scripts.score_pending_knot_events \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx
    # add --dry-run to preview counts without writing.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db import models
from app.db.session import SessionLocal
from app.insurance import pricing
from app.scoring import gemini, rules

ROLLING_WINDOW_DAYS = rules.ROLLING_WINDOW_DAYS
TREND_SAMPLE_INTERVAL_HOURS = 12  # one synthetic UserScore checkpoint per 12h


def collect_unscored_knot_events(db: Session, user: models.User) -> list[models.FoodEvent]:
    """Return Knot events for ``user`` with no FoodScore row attached."""
    return (
        db.query(models.FoodEvent)
        .outerjoin(models.FoodScore)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .filter(models.FoodScore.id.is_(None))
        .all()
    )


def reevaluate_existing_scores(
    db: Session,
    user: models.User,
    *,
    dry_run: bool,
) -> dict[str, int]:
    """Drop FoodScores on Knot events whose item_name now flags as non-food.

    The heuristic non-food keyword list grows over time. Events that were
    previously assigned a default ``score=50`` because their non-food category
    word wasn't on the list yet should be re-classified so they stop showing
    up in the timeline / contribution-factor card.
    """
    scored_events = (
        db.query(models.FoodEvent)
        .join(models.FoodScore)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .all()
    )
    relabelled = 0
    kept = 0
    for event in scored_events:
        try:
            gemini.score_food_heuristic(event.item_name or "")
        except gemini.NotFoodError as exc:
            relabelled += 1
            if dry_run:
                continue
            db.query(models.FoodScore).filter(
                models.FoodScore.food_event_id == event.id
            ).delete(synchronize_session=False)
            raw = dict(event.raw_json or {})
            raw["scoring_status"] = "failed"
            raw["scoring_failure_reason"] = str(exc)
            event.raw_json = raw
            continue
        kept += 1
    if not dry_run:
        db.commit()
    return {"relabelled_non_food": relabelled, "kept": kept}


def score_pending_events(
    db: Session,
    events: list[models.FoodEvent],
    *,
    dry_run: bool,
) -> dict[str, int]:
    """Heuristic-score each event; mark non-food items as failed."""
    scored = 0
    not_food = 0
    errored = 0
    for event in events:
        try:
            result = gemini.score_food_heuristic(event.item_name or "")
        except gemini.NotFoodError as exc:
            not_food += 1
            if not dry_run:
                raw = dict(event.raw_json or {})
                raw["scoring_status"] = "failed"
                raw["scoring_failure_reason"] = str(exc)
                event.raw_json = raw
            continue
        except Exception as exc:  # pragma: no cover - defensive
            errored += 1
            print(f"  ! failed to score event {event.id}: {exc}", file=sys.stderr)
            continue
        scored += 1
        if dry_run:
            continue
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
        raw["scoring_fallback"] = "heuristic_backfill"
        event.raw_json = raw
    if not dry_run:
        db.commit()
    return {"scored": scored, "not_food": not_food, "errored": errored}


def backfill_user_score_history(db: Session, user: models.User) -> int:
    """Replay UserScore rows across the rolling window for the trend chart.

    For each checkpoint timestamp ``t`` we compute the rolling score using only
    events with ``occurred_at <= t``, so the resulting series mirrors what the
    dashboard would have shown over the past week as DoorDash data arrived.
    """
    now = datetime.utcnow()
    window_start = now - timedelta(days=ROLLING_WINDOW_DAYS)
    rows = (
        db.query(models.FoodEvent.occurred_at, models.FoodScore.gemini_risk_score)
        .join(models.FoodScore, models.FoodScore.food_event_id == models.FoodEvent.id)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.occurred_at >= window_start - timedelta(days=ROLLING_WINDOW_DAYS))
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


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clerk_user_id", help="Clerk user id, e.g. user_2abc...")
    parser.add_argument("--dry-run", action="store_true", help="Print plan without writing")
    args = parser.parse_args()
    db = SessionLocal()
    try:
        user = (
            db.query(models.User)
            .filter(models.User.clerk_user_id == args.clerk_user_id)
            .first()
        )
        if user is None:
            print(f"ERROR: no user with clerk_user_id={args.clerk_user_id!r}", file=sys.stderr)
            sys.exit(1)
        print(f"User id={user.id} email={user.email!r}  dry_run={args.dry_run}")
        reeval = reevaluate_existing_scores(db, user, dry_run=args.dry_run)
        print(
            f"Re-evaluated existing scores: "
            f"relabelled_non_food={reeval['relabelled_non_food']} "
            f"kept={reeval['kept']}"
        )
        pending = collect_unscored_knot_events(db, user)
        print(f"Found {len(pending)} unscored Knot events.")
        if pending:
            stats = score_pending_events(db, pending, dry_run=args.dry_run)
            print(
                f"  scored={stats['scored']} not_food={stats['not_food']} "
                f"errored={stats['errored']}"
            )
        if args.dry_run:
            print("(dry run: skipping UserScore history + recompute)")
            return
        history_written = backfill_user_score_history(db, user)
        print(f"Wrote {history_written} UserScore checkpoints across the rolling window.")
        rolling = rules.recompute_user_score(db, user, commit=False)
        credit = pricing.recompute_credit(db, user, rolling)
        db.commit()
        print(
            "Live rolling score: "
            f"score={rolling.rolling_score:.2f} band={rolling.risk_band!r} "
            f"events_in_window={rolling.event_count} "
            f"adjusted_premium_cents={credit.adjusted_premium_cents}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
