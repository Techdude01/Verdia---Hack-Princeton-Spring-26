"""One-shot Knot sync for a single user/merchant pair.

Mirrors what `POST /patient/knot/sync` does, but runs server-side without
needing an authenticated browser session. Useful when you've seeded
transactions via Knot's `/development/accounts/link` endpoint and the
webhook never reached the API (e.g. local dev without a tunnel).

Usage (inside the api container):
    docker compose exec api python -m scripts.sync_knot_user \
        user_3CXZ2R7S5Nh2vOM7XkgPpZvs0Nx 19 DoorDash
"""
from __future__ import annotations

import argparse
import asyncio
import sys

from app.db import models
from app.db.session import SessionLocal
from app.ingestion import webhooks as knot_ingest
from app.scoring import pipeline
from app.scoring.gemini import NotFoodError


async def run(clerk_user_id: str, merchant_id: int, merchant_name: str | None) -> None:
    db = SessionLocal()
    try:
        user = (
            db.query(models.User)
            .filter(models.User.clerk_user_id == clerk_user_id)
            .first()
        )
        if user is None:
            print(f"ERROR: no user with clerk_user_id={clerk_user_id!r}", file=sys.stderr)
            sys.exit(1)
        print(f"Found user id={user.id} email={user.email}")

        result = await knot_ingest.sync_transactions_for_merchant(
            db,
            user,
            merchant_id=merchant_id,
            merchant_name=merchant_name,
        )
        events = result["events"]
        print(
            f"Knot sync done: pages={result['pages']} "
            f"transactions={result['transactions']} new_or_changed_events={len(events)}"
        )

        scored = 0
        skipped_not_food = 0
        for event in events:
            try:
                await pipeline.process_food_event_async(db, event)
                scored += 1
            except NotFoodError as exc:
                skipped_not_food += 1
                print(f"  skip non-food '{event.item_name}': {exc}")
        print(f"Scoring: scored={scored} skipped_non_food={skipped_not_food}")

        account = result["account"]
        print(
            "Account state:",
            {
                "merchant_id": account.merchant_id,
                "merchant_name": account.merchant_name,
                "connection_status": account.connection_status,
                "sync_cursor": account.sync_cursor,
                "last_synced_at": str(account.last_synced_at),
            },
        )
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("clerk_user_id", help="Clerk user id, e.g. user_2abc...")
    parser.add_argument("merchant_id", type=int, help="Knot merchant id, e.g. 19 for DoorDash")
    parser.add_argument("merchant_name", nargs="?", default=None, help="Optional display name")
    args = parser.parse_args()
    asyncio.run(run(args.clerk_user_id, args.merchant_id, args.merchant_name))


if __name__ == "__main__":
    main()
