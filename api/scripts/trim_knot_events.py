"""Trim Knot FoodEvents for a user down to the N most-recent scored rows.

After a partial K2 batch run we end up with thousands of unscored DoorDash
rows that will never be processed (e.g. Tavily quota exhausted). This script
keeps only the ``--keep`` most-recent **scored** Knot events and deletes
everything else for that user, then replays the trend-chart history and
recomputes the live rolling score + insurance credit.

Usage (inside the api container):
    docker compose exec api python -m scripts.trim_knot_events \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx --keep 50

Add ``--dry-run`` to preview the deletion plan.
"""
from __future__ import annotations

import argparse
import sys
from datetime import datetime, timedelta

from sqlalchemy.orm import Session

from app.db import models
from app.db.session import SessionLocal
from app.insurance import pricing
from app.scoring import rules

ROLLING_WINDOW_DAYS = rules.ROLLING_WINDOW_DAYS
TREND_SAMPLE_INTERVAL_HOURS = 12


def select_keepers(db: Session, user: models.User, keep: int) -> list[int]:
    """Return ids of the N most-recent scored Knot events for the user."""
    rows = (
        db.query(models.FoodEvent.id)
        .join(models.FoodScore, models.FoodScore.food_event_id == models.FoodEvent.id)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .order_by(models.FoodEvent.occurred_at.desc())
        .limit(keep)
        .all()
    )
    return [r[0] for r in rows]


def trim(db: Session, user: models.User, keepers: list[int]) -> dict[str, int]:
    """Delete every Knot event for ``user`` not in ``keepers``."""
    total = (
        db.query(models.FoodEvent)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .count()
    )
    if not keepers:
        deleted = (
            db.query(models.FoodEvent)
            .filter(models.FoodEvent.user_id == user.id)
            .filter(models.FoodEvent.source == "knot")
            .delete(synchronize_session=False)
        )
    else:
        deleted = (
            db.query(models.FoodEvent)
            .filter(models.FoodEvent.user_id == user.id)
            .filter(models.FoodEvent.source == "knot")
            .filter(~models.FoodEvent.id.in_(keepers))
            .delete(synchronize_session=False)
        )
    db.commit()
    return {"before": total, "kept": len(keepers), "deleted": deleted}


def replay_user_score_history(db: Session, user: models.User) -> int:
    """Rewrite UserScore checkpoints across the rolling window."""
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
    pairs = [(r[0], r[1]) for r in rows]
    db.query(models.UserScore).filter(
        models.UserScore.user_id == user.id,
        models.UserScore.computed_at >= window_start,
    ).delete(synchronize_session=False)
    if not pairs:
        db.commit()
        return 0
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
    parser.add_argument("clerk_user_id")
    parser.add_argument("--keep", type=int, default=50,
                        help="Number of most-recent scored Knot events to retain")
    parser.add_argument("--dry-run", action="store_true")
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
        keepers = select_keepers(db, user, args.keep)
        print(f"User id={user.id} email={user.email!r}  keep={args.keep}  dry_run={args.dry_run}")
        print(f"  selected {len(keepers)} most-recent scored Knot events to retain")
        total = (
            db.query(models.FoodEvent)
            .filter(models.FoodEvent.user_id == user.id)
            .filter(models.FoodEvent.source == "knot")
            .count()
        )
        print(f"  current Knot event count: {total} (will delete {total - len(keepers)})")
        if args.dry_run:
            print("(dry run: skipping delete + recompute)")
            return
        stats = trim(db, user, keepers)
        print(f"  deleted={stats['deleted']} kept={stats['kept']}")
        history = replay_user_score_history(db, user)
        print(f"  wrote {history} UserScore checkpoints")
        rolling = rules.recompute_user_score(db, user, commit=False)
        credit = pricing.recompute_credit(db, user, rolling)
        db.commit()
        print(
            f"  live rolling score={rolling.rolling_score:.2f} band={rolling.risk_band!r} "
            f"events_in_window={rolling.event_count} "
            f"adjusted_premium_cents={credit.adjusted_premium_cents}"
        )
    finally:
        db.close()


if __name__ == "__main__":
    main()
