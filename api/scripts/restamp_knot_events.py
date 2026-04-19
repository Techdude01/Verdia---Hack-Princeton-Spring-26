"""Re-stamp existing Knot FoodEvents into the recent past.

Knot's sandbox generates synthetic transactions with `datetime` values that
can be months or years behind today. The dashboard filters events to a 30-day
window, so those rows never render and the rolling-score recompute (7-day
window) never sees them either. This script:

1. Computes a per-account date shift that maps each KnotAccount's newest
   event to "now" and applies the same shift to every event for that account.
2. Persists the shift on `KnotAccount.raw_json["date_shift_seconds"]` so
   future syncs reuse it.
3. Triggers a fresh `recompute_user_score` after shifting so the rolling
   score (and the trend chart) immediately reflect the now-in-window
   DoorDash data. Without this final step, existing `UserScore` rows are
   historical snapshots that won't include the restamped events.

Usage (inside the api container):
    docker compose exec api python -m scripts.restamp_knot_events \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx

Add `--dry-run` to preview without writing.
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


def restamp_for_account(
    db: Session,
    user: models.User,
    account: models.KnotAccount,
    *,
    dry_run: bool,
) -> dict:
    events = (
        db.query(models.FoodEvent)
        .filter(models.FoodEvent.user_id == user.id)
        .filter(models.FoodEvent.source == "knot")
        .filter(models.FoodEvent.merchant == account.merchant_name)
        .all()
    )
    if not events:
        return {"merchant": account.merchant_name, "events": 0, "shift_days": 0.0, "skipped": "no events"}
    max_dt = max(e.occurred_at for e in events)
    shift = datetime.utcnow() - max_dt
    if shift < timedelta(days=14):
        return {
            "merchant": account.merchant_name,
            "events": len(events),
            "shift_days": shift.total_seconds() / 86400,
            "skipped": "already recent",
        }
    if not dry_run:
        for event in events:
            event.occurred_at = event.occurred_at + shift
        raw = dict(account.raw_json or {})
        raw["date_shift_seconds"] = int(shift.total_seconds())
        account.raw_json = raw
        db.commit()
    return {
        "merchant": account.merchant_name,
        "events": len(events),
        "shift_days": round(shift.total_seconds() / 86400, 2),
        "old_max": max_dt.isoformat(),
        "new_max": (max_dt + shift).isoformat(),
        "skipped": None,
    }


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
        accounts = (
            db.query(models.KnotAccount)
            .filter(models.KnotAccount.user_id == user.id)
            .all()
        )
        if not accounts:
            print("No KnotAccount rows for this user.")
            return
        print(f"User id={user.id} email={user.email!r}  dry_run={args.dry_run}")
        any_shifted = False
        for account in accounts:
            summary = restamp_for_account(db, user, account, dry_run=args.dry_run)
            print(f"  {summary}")
            if summary.get("skipped") is None:
                any_shifted = True

        if any_shifted and not args.dry_run:
            rolling = rules.recompute_user_score(db, user, commit=False)
            credit = pricing.recompute_credit(db, user, rolling)
            db.commit()
            print(
                "  recomputed rolling score: "
                f"score={rolling.rolling_score:.2f} band={rolling.risk_band!r} "
                f"events_in_window={rolling.event_count} "
                f"adjusted_premium_cents={credit.adjusted_premium_cents}"
            )
        elif any_shifted:
            print("  (dry run: skipping recompute_user_score)")
        else:
            print("  no shifts applied; rolling score unchanged.")
    finally:
        db.close()


if __name__ == "__main__":
    main()
