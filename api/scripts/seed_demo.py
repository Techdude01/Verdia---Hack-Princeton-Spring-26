"""Seed a demo cohort: 1 insurer, ~50 patients with varied 7-day food histories.

Run inside the api container:
    docker compose exec api python -m scripts.seed_demo

Idempotent: deletes + recreates demo rows keyed by email prefix `demo-`.
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta

from app.db import models
from app.db.session import SessionLocal
from app.scoring import pipeline
from app.config import get_settings

settings = get_settings()

HIGH_FOODS = [
    "Coca-Cola 12oz", "Doritos Nacho Cheese", "Snickers Bar", "Oreo Cookies",
    "White Bread Loaf", "Sugary Breakfast Cereal", "Donut", "Chocolate Cake Slice",
    "French Fries Large", "Ice Cream Pint",
]
MID_FOODS = [
    "Whole Wheat Bread", "Brown Rice", "Banana", "Orange Juice", "Granola Bar",
    "Pasta Spaghetti", "Chicken Nuggets", "Pizza Slice",
]
LOW_FOODS = [
    "Salmon Fillet", "Broccoli", "Spinach", "Avocado", "Almonds",
    "Olive Oil", "Eggs Dozen", "Greek Yogurt Plain", "Quinoa", "Blueberries",
    "Lentils", "Chicken Breast", "Kale", "Tofu", "Walnuts",
]


def _clear_demo(db) -> None:
    users = db.query(models.User).filter(models.User.email.like("demo-%@glycobridge.test")).all()
    for u in users:
        db.delete(u)
    db.commit()


def seed() -> None:
    random.seed(42)
    db = SessionLocal()
    try:
        _clear_demo(db)

        insurer = models.User(
            clerk_user_id="demo-insurer",
            email="demo-insurer@glycobridge.test",
            role="insurer",
            profile_json={"org": "Acme Health"},
            baseline_premium_cents=0,
        )
        db.add(insurer)

        patients: list[models.User] = []
        for i in range(50):
            a1c = round(random.uniform(5.2, 7.0), 2)
            conditions: list[str] = []
            if a1c >= 5.7:
                conditions.append("prediabetes")
            if a1c >= 6.5:
                conditions.append("T2D")
            p = models.User(
                clerk_user_id=f"demo-patient-{i:03d}",
                email=f"demo-patient-{i:03d}@glycobridge.test",
                role="patient",
                profile_json={
                    "age": random.randint(28, 68),
                    "baseline_A1C": a1c,
                    "conditions": conditions,
                    "weight_kg": round(random.uniform(60, 110), 1),
                },
                baseline_premium_cents=settings.DEMO_BASELINE_PREMIUM_CENTS,
            )
            db.add(p)
            patients.append(p)
        db.commit()
        for p in patients:
            db.refresh(p)

        now = datetime.utcnow()
        for p in patients:
            # Each patient has a "diet quality" bias that skews pick probabilities.
            bias = random.random()  # 0 = very healthy, 1 = very unhealthy
            for _ in range(random.randint(5, 18)):
                r = random.random()
                if r < 0.33 + 0.4 * bias:
                    pool = HIGH_FOODS
                elif r < 0.66 + 0.3 * (1 - bias):
                    pool = LOW_FOODS
                else:
                    pool = MID_FOODS
                item = random.choice(pool)
                hours_ago = random.uniform(1, 24 * 6)
                event = models.FoodEvent(
                    user_id=p.id,
                    source="seed",
                    sku=f"SEED-{random.randint(100000, 999999)}",
                    merchant=random.choice(["Whole Foods", "Target", "Walmart", "Trader Joe's"]),
                    item_name=item,
                    quantity=random.choice([1, 1, 1, 2]),
                    unit_price_cents=random.randint(150, 1800),
                    occurred_at=now - timedelta(hours=hours_ago),
                    raw_json={"seed": True},
                )
                db.add(event)
            db.commit()

            events = (
                db.query(models.FoodEvent)
                .filter(models.FoodEvent.user_id == p.id)
                .all()
            )
            for e in events:
                pipeline.process_food_event(db, e)

        print(f"Seeded {len(patients)} patients + 1 insurer.")
    finally:
        db.close()


if __name__ == "__main__":
    seed()
