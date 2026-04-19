"""Print the current Knot / FoodEvent / FoodScore state for a user.

Use this to debug why DoorDash (or any merchant) data isn't showing on
the dashboard. It surfaces:
  - All KnotAccount rows (linked merchants + connection status)
  - FoodEvent counts grouped by source / merchant / scoring_status
  - The last 20 Knot FoodEvents (with their scoring_status + score)
  - Whether each FoodEvent.merchant matches the latest KnotAccount.merchant_name
    (the dashboard's "Merchant transactions" panel filters on exact match)

Usage:
    docker compose exec api python -m scripts.inspect_knot_state \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx

If you're running the API outside Docker:
    cd api && python -m scripts.inspect_knot_state <clerk_user_id>
"""
from __future__ import annotations

import argparse
import sys
from collections import Counter

from sqlalchemy import desc
from sqlalchemy.orm import joinedload

from app.db import models
from app.db.session import SessionLocal


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clerk_user_id", help="Clerk user id, e.g. user_2abc...")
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
        print(f"User id={user.id} email={user.email!r}")
        print()

        accounts = (
            db.query(models.KnotAccount)
            .filter(models.KnotAccount.user_id == user.id)
            .order_by(desc(models.KnotAccount.last_synced_at), desc(models.KnotAccount.linked_at))
            .all()
        )
        print(f"=== KnotAccounts ({len(accounts)}) ===")
        for acc in accounts:
            print(
                f"  merchant_id={acc.merchant_id} "
                f"merchant_name={acc.merchant_name!r} "
                f"status={acc.connection_status!r} "
                f"cursor={acc.sync_cursor!r} "
                f"last_synced_at={acc.last_synced_at}"
            )
        latest = next((a for a in accounts if a.connection_status == "connected"), None)
        latest_merchant_name = latest.merchant_name if latest else None
        print(f"Dashboard treats latest connected merchant as: {latest_merchant_name!r}")
        print()

        all_events = (
            db.query(models.FoodEvent)
            .options(joinedload(models.FoodEvent.score))
            .filter(models.FoodEvent.user_id == user.id)
            .all()
        )
        print(f"=== FoodEvents (total={len(all_events)}) ===")
        by_source = Counter(e.source for e in all_events)
        print(f"  by source: {dict(by_source)}")
        merchant_counts = Counter((e.source, e.merchant) for e in all_events)
        print("  by (source, merchant):")
        for (src, mer), n in merchant_counts.most_common():
            mismatch = (
                ""
                if not (src == "knot" and latest_merchant_name)
                else " <-- MATCHES latest KnotAccount" if mer == latest_merchant_name
                else " <-- DOES NOT MATCH latest KnotAccount.merchant_name"
            )
            print(f"    {src:8s} merchant={mer!r:30s} n={n}{mismatch}")
        status_counts = Counter(
            (e.source, (e.raw_json or {}).get("scoring_status"), e.score is not None)
            for e in all_events
        )
        print("  by (source, scoring_status, has_score):")
        for (src, status, has_score), n in status_counts.most_common():
            print(f"    {src:8s} scoring_status={status!r:14s} has_score={has_score} n={n}")
        print()

        knot_events = [e for e in all_events if e.source == "knot"]
        knot_events.sort(key=lambda e: e.occurred_at, reverse=True)
        print(f"=== Most recent 20 Knot FoodEvents ===")
        for e in knot_events[:20]:
            score = e.score
            raw = e.raw_json if isinstance(e.raw_json, dict) else {}
            print(
                f"  id={e.id} "
                f"merchant={e.merchant!r} "
                f"item={e.item_name[:40]!r} "
                f"occurred_at={e.occurred_at.isoformat()} "
                f"scoring_status={raw.get('scoring_status')!r} "
                f"score={score.gemini_risk_score if score else None}"
            )
        if not knot_events:
            print("  (no Knot events at all — sync probably never ran for this user)")
        print()

        scored_knot = [e for e in knot_events if e.score is not None]
        unscored_knot = [e for e in knot_events if e.score is None]
        print("=== Dashboard-visibility verdict ===")
        print(
            f"Knot events with a FoodScore = {len(scored_knot)} "
            f"(these CAN show in the timeline / contribution-factor card)"
        )
        print(
            f"Knot events without a FoodScore = {len(unscored_knot)} "
            f"(these are hidden until K2 finishes)"
        )
        if latest_merchant_name:
            matching = [e for e in scored_knot if e.merchant == latest_merchant_name]
            print(
                f"Scored Knot events whose merchant matches the merchant-transactions panel "
                f"(=={latest_merchant_name!r}): {len(matching)}"
            )
    finally:
        db.close()


if __name__ == "__main__":
    main()
