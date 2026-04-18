"""Seed Knot-like demo users with many transaction examples.

Run inside the api container:
    docker compose exec api python -m scripts.seed_knot_demo

This creates demo patients with persistent Knot account state plus many
TransactionLink-style purchases that are ingested through the same path used by
real Knot syncs.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.config import get_settings
from app.db import models
from app.db.session import SessionLocal
from app.ingestion import webhooks as knot_ingest
from app.scoring import pipeline

settings = get_settings()

MERCHANTS = [
    {"id": 19, "name": "DoorDash"},
    {"id": 36, "name": "Uber Eats"},
    {"id": 46, "name": "Walmart"},
]

HIGH_FOODS = [
    "Sprite 12-pack",
    "Doritos Nacho Cheese",
    "Cinnamon Toast Crunch",
    "Chocolate Donuts",
    "Frozen Pepperoni Pizza",
    "Cookies & Cream Ice Cream",
    "Mac and Cheese Family Tray",
    "Loaded Cheese Fries",
]

MID_FOODS = [
    "Turkey Sandwich",
    "Granola Bar",
    "Chicken Burrito Bowl",
    "Sourdough Bread",
    "Yogurt Parfait",
    "Trail Mix",
    "Chicken Tikka Masala",
    "Protein Pancakes",
]

LOW_FOODS = [
    "Greek Yogurt Plain",
    "Blueberries",
    "Baby Spinach",
    "Salmon Fillet",
    "Broccoli Crowns",
    "Avocado",
    "Egg White Bites",
    "Quinoa Bowl",
    "Tofu Stir Fry Kit",
    "Mixed Nuts Unsalted",
]


def _clear_demo(db) -> None:
    users = db.query(models.User).filter(models.User.email.like("knot-demo-%@glycobridge.test")).all()
    for user in users:
        db.delete(user)
    db.commit()


def _rand_price(low: float, high: float) -> str:
    return f"{random.uniform(low, high):.2f}"


def _pick_products(bias: float) -> list[dict]:
    products: list[dict] = []
    for idx in range(random.randint(2, 5)):
        roll = random.random()
        if roll < 0.35 + 0.35 * bias:
            pool = HIGH_FOODS
            lo, hi = 3.5, 11.5
        elif roll < 0.70 + 0.15 * (1 - bias):
            pool = LOW_FOODS
            lo, hi = 2.5, 14.5
        else:
            pool = MID_FOODS
            lo, hi = 4.0, 13.0
        name = random.choice(pool)
        unit_price = _rand_price(lo, hi)
        quantity = random.choice([1, 1, 1, 2, 3])
        total = f"{float(unit_price) * quantity:.2f}"
        products.append({
            "external_id": f"seed-prod-{random.randint(100000, 999999)}-{idx}",
            "name": name,
            "description": f"Demo product for {name}",
            "quantity": quantity,
            "price": {
                "unit_price": unit_price,
                "total": total,
            },
        })
    return products


def _transaction_total(products: list[dict]) -> str:
    total = sum(float(product["price"]["total"]) for product in products)
    return f"{total:.2f}"


def seed() -> None:
    random.seed(26)
    db = SessionLocal()
    try:
        _clear_demo(db)

        insurer = models.User(
            clerk_user_id="knot-demo-insurer",
            email="knot-demo-insurer@glycobridge.test",
            role="insurer",
            profile_json={"org": "Knot Demo Health"},
            baseline_premium_cents=0,
        )
        db.add(insurer)

        patients: list[tuple[models.User, float]] = []
        for idx in range(8):
            bias = round(random.uniform(0.1, 0.95), 2)
            a1c = round(5.2 + bias * 1.9, 2)
            conditions: list[str] = []
            if a1c >= 5.7:
                conditions.append("prediabetes")
            if a1c >= 6.5:
                conditions.append("T2D")
            user = models.User(
                clerk_user_id=f"knot-demo-patient-{idx:03d}",
                email=f"knot-demo-patient-{idx:03d}@glycobridge.test",
                role="patient",
                profile_json={
                    "age": random.randint(27, 66),
                    "baseline_A1C": a1c,
                    "conditions": conditions,
                    "weight_kg": round(random.uniform(58, 112), 1),
                },
                baseline_premium_cents=settings.DEMO_BASELINE_PREMIUM_CENTS,
            )
            db.add(user)
            patients.append((user, bias))

        db.commit()
        for user, _bias in patients:
            db.refresh(user)

        now = datetime.utcnow()
        total_events = 0
        total_transactions = 0

        for user, bias in patients:
            merchant = random.choice(MERCHANTS)
            knot_ingest.upsert_knot_account(
                db,
                user,
                merchant["id"],
                merchant["name"],
                connection_status="connected",
                sync_cursor=f"seed-cursor-{user.clerk_user_id}",
                last_webhook_at=now,
                last_synced_at=now,
                raw_json={"seed": True},
            )
            db.commit()

            transactions: list[dict] = []
            for tx_idx in range(random.randint(10, 16)):
                products = _pick_products(bias)
                occurred_at = now - timedelta(hours=random.uniform(4, 24 * 9))
                transactions.append({
                    "id": f"seed-tx-{user.clerk_user_id}-{tx_idx}",
                    "external_id": f"seed-ext-{random.randint(100000, 999999)}",
                    "datetime": occurred_at.isoformat() + "Z",
                    "order_status": random.choice(["DELIVERED", "COMPLETED", "PICKED_UP"]),
                    "merchant_name": merchant["name"],
                    "price": {
                        "total": _transaction_total(products),
                        "currency": "USD",
                    },
                    "products": products,
                })

            events = knot_ingest.ingest_transactions(db, user, transactions, merchant=merchant)
            for event in events:
                pipeline.process_food_event(db, event)

            total_transactions += len(transactions)
            total_events += len(events)

        print(
            f"Seeded {len(patients)} Knot demo patients, "
            f"{total_transactions} transactions, and {total_events} food events."
        )
    finally:
        db.close()


if __name__ == "__main__":
    seed()
