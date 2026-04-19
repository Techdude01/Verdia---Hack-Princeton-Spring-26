"""Generate a realistic synthetic cohort and stream updates into Redis.

Run inside the api container:
    docker compose exec api python -m scripts.seed_simulated_cohort

This script creates dozens of mock patients with constrained dietary habits,
feeds their purchases through the same scoring pipeline used by the product,
and publishes score/cohort updates through Redis so the insurer dashboard
lights up in real time.
"""
from __future__ import annotations

import argparse
import json
import random
from dataclasses import dataclass
from datetime import datetime, timedelta, time
from typing import Iterable, TypedDict

from app.config import get_settings
from app.db import models
from app.db.session import SessionLocal
from app.insurance.edi835 import generate as generate_edi835
from app.insurance import mlr
from app.redis_client import get_redis
from app.insurance import pricing
from app.scoring import pipeline, rules

settings = get_settings()

DEFAULT_USER_COUNT = 50
DEFAULT_MIN_EVENTS = 2
DEFAULT_MAX_EVENTS = 4
DEFAULT_LOW_RISK_SHARE = 0.70
DEFAULT_MEDIUM_RISK_SHARE = 0.30

class Merchant(TypedDict):
    name: str
    channels: tuple[str, ...]


class LocalScore(TypedDict):
    score: int
    glycemic_impact: str
    reasoning: str


MERCHANTS: list[Merchant] = [
    {"name": "Whole Foods", "channels": ("fresh", "balanced", "bulk")},
    {"name": "Trader Joe's", "channels": ("fresh", "balanced", "bulk")},
    {"name": "Target", "channels": ("fresh", "balanced", "snacks")},
    {"name": "Walmart", "channels": ("balanced", "bulk", "snacks")},
    {"name": "DoorDash", "channels": ("balanced", "snacks", "late_night")},
    {"name": "Uber Eats", "channels": ("balanced", "snacks", "late_night")},
]

FOOD_CATALOG = {
    "fresh": [
        ("Salmon Fillet", 899, 1499),
        ("Greek Yogurt Plain", 399, 699),
        ("Blueberries", 299, 799),
        ("Broccoli Crowns", 199, 499),
        ("Avocado", 179, 349),
        ("Eggs Dozen", 299, 599),
        ("Kale Bunch", 149, 299),
        ("Tofu Stir Fry Kit", 699, 1099),
        ("Chicken Breast", 799, 1499),
    ],
    "balanced": [
        ("Turkey Sandwich", 699, 1299),
        ("Quinoa Bowl", 899, 1599),
        ("Chicken Burrito Bowl", 899, 1699),
        ("Granola Bar", 149, 399),
        ("Protein Pancakes", 499, 999),
        ("Brown Rice Bowl", 499, 999),
        ("Yogurt Parfait", 399, 899),
        ("Trail Mix", 299, 799),
        ("Chicken Salad Wrap", 699, 1299),
        ("Veggie Omelet", 599, 1199),
    ],
    "snacks": [
        ("Mixed Nuts Unsalted", 499, 999),
        ("String Cheese Pack", 299, 599),
        ("Greek Yogurt Cup", 349, 699),
        ("Apple Slices", 149, 299),
        ("Hummus Snack Pack", 399, 699),
        ("Pretzels Bag", 249, 499),
        ("Fruit Snack Pouch", 149, 299),
        ("Protein Bar", 199, 499),
    ],
    "convenience": [
        ("Chicken Burrito Bowl", 899, 1699),
        ("Turkey Wrap", 699, 1299),
        ("Veggie Sushi Box", 799, 1499),
        ("Salad Bowl", 699, 1299),
        ("Protein Box", 899, 1599),
        ("Brown Rice Bowl", 499, 999),
        ("Veggie Soup", 399, 799),
        ("Fruit and Cheese Plate", 599, 1199),
    ],
    "late_night": [
        ("Ice Cream Pint", 499, 1099),
        ("Nacho Plate", 699, 1299),
        ("Cheeseburger Combo", 799, 1499),
        ("Milkshake", 399, 799),
        ("Late Night Tacos", 699, 1299),
        ("Chocolate Cake Slice", 299, 599),
    ],
    "bulk": [
        ("Whole Wheat Bread", 249, 499),
        ("Brown Rice", 299, 699),
        ("Lentils", 299, 699),
        ("Walnuts", 499, 999),
        ("Olive Oil", 699, 1499),
        ("Mixed Nuts Unsalted", 499, 999),
        ("Quinoa", 399, 899),
        ("Chickpeas", 199, 499),
    ],
}

LOW_RISK_FOODS: tuple[str, ...] = (
    "Salmon Fillet",
    "Greek Yogurt Plain",
    "Blueberries",
    "Broccoli Crowns",
    "Avocado",
    "Eggs Dozen",
    "Kale Bunch",
    "Tofu Stir Fry Kit",
    "Chicken Breast",
    "Mixed Nuts Unsalted",
    "String Cheese Pack",
    "Greek Yogurt Cup",
    "Apple Slices",
    "Hummus Snack Pack",
    "Salad Bowl",
    "Veggie Soup",
    "Fruit and Cheese Plate",
)

MEDIUM_RISK_FOODS: tuple[str, ...] = (
    "Turkey Sandwich",
    "Quinoa Bowl",
    "Chicken Burrito Bowl",
    "Granola Bar",
    "Protein Pancakes",
    "Brown Rice Bowl",
    "Yogurt Parfait",
    "Trail Mix",
    "Chicken Salad Wrap",
    "Veggie Omelet",
    "Turkey Wrap",
    "Veggie Sushi Box",
    "Protein Box",
    "Brown Rice",
    "Quinoa",
    "Chickpeas",
    "Pretzels Bag",
    "Protein Bar",
)


@dataclass(frozen=True)
class Archetype:
    name: str
    a1c_range: tuple[float, float]
    weight_range: tuple[float, float]
    event_count_range: tuple[int, int]
    category_weights: tuple[tuple[str, float], ...]
    hour_choices: tuple[int, ...]
    merchant_weights: tuple[float, ...]
    condition_flags: tuple[str, ...]


ARCHETYPES: tuple[Archetype, ...] = (
    Archetype(
        name="health_conscious",
        a1c_range=(4.9, 5.5),
        weight_range=(58.0, 88.0),
        event_count_range=(2, 4),
        category_weights=(("fresh", 0.55), ("balanced", 0.25), ("bulk", 0.15), ("snacks", 0.05)),
        hour_choices=(7, 8, 12, 13, 18, 19),
        merchant_weights=(0.36, 0.26, 0.16, 0.10, 0.06, 0.06),
        condition_flags=(),
    ),
    Archetype(
        name="balanced",
        a1c_range=(5.0, 5.6),
        weight_range=(62.0, 96.0),
        event_count_range=(2, 4),
        category_weights=(("fresh", 0.30), ("balanced", 0.40), ("bulk", 0.20), ("snacks", 0.10)),
        hour_choices=(7, 8, 12, 13, 18, 19, 20),
        merchant_weights=(0.26, 0.24, 0.18, 0.14, 0.09, 0.09),
        condition_flags=("prediabetes",),
    ),
    Archetype(
        name="convenience",
        a1c_range=(5.3, 6.0),
        weight_range=(70.0, 108.0),
        event_count_range=(2, 4),
        category_weights=(("fresh", 0.16), ("balanced", 0.34), ("bulk", 0.18), ("snacks", 0.18), ("convenience", 0.14)),
        hour_choices=(8, 12, 13, 17, 18, 20, 21),
        merchant_weights=(0.18, 0.16, 0.20, 0.18, 0.14, 0.14),
        condition_flags=("prediabetes",),
    ),
    Archetype(
        name="late_night",
        a1c_range=(5.4, 6.2),
        weight_range=(74.0, 116.0),
        event_count_range=(2, 3),
        category_weights=(("fresh", 0.12), ("balanced", 0.26), ("bulk", 0.10), ("snacks", 0.28), ("convenience", 0.14), ("late_night", 0.10)),
        hour_choices=(18, 19, 20, 21, 22, 23),
        merchant_weights=(0.12, 0.10, 0.16, 0.18, 0.22, 0.22),
        condition_flags=("prediabetes",),
    ),
)


def _weighted_choice(rng: random.Random, items: Iterable[tuple[str, float]]) -> str:
    labels, weights = zip(*items)
    return rng.choices(list(labels), weights=list(weights), k=1)[0]


def _pick_archetype(rng: random.Random) -> Archetype:
    # Favor low/medium-risk shoppers so the cohort reflects the insurance goal.
    return rng.choices(
        list(ARCHETYPES),
        weights=[0.50, 0.30, 0.15, 0.05],
        k=1,
    )[0]


def _build_profile(rng: random.Random, archetype: Archetype) -> dict:
    a1c = round(rng.uniform(*archetype.a1c_range), 2)
    conditions: list[str] = []
    if a1c >= 5.7:
        conditions.append("prediabetes")
    if a1c >= 6.5:
        conditions.append("T2D")
    for flag in archetype.condition_flags:
        if flag not in conditions and rng.random() < 0.5:
            conditions.append(flag)
    return {
        "age": rng.randint(26, 69),
        "baseline_A1C": a1c,
        "weight_kg": round(rng.uniform(*archetype.weight_range), 1),
        "conditions": conditions,
        "diet_style": archetype.name,
        "goal": rng.choice(["stabilize glucose", "lose weight", "reduce snacking", "stay on track"]),
    }


def _pick_merchant(rng: random.Random, archetype: Archetype) -> Merchant:
    return rng.choices(MERCHANTS, weights=list(archetype.merchant_weights), k=1)[0]


def _pick_food(rng: random.Random, archetype: Archetype, merchant: Merchant) -> tuple[str, int]:
    preferred_channels = list(merchant["channels"])
    category = _weighted_choice(rng, archetype.category_weights)
    if category not in preferred_channels and rng.random() < 0.65:
        category = rng.choice(preferred_channels)
    item_name, lo, hi = rng.choice(FOOD_CATALOG[category])
    unit_price_cents = rng.randint(lo, hi)
    return item_name, unit_price_cents


def _pick_risk_target(rng: random.Random) -> str:
    return rng.choices(
        ["low", "medium"],
        weights=[DEFAULT_LOW_RISK_SHARE, DEFAULT_MEDIUM_RISK_SHARE],
        k=1,
    )[0]


def _pick_food_for_risk(rng: random.Random, risk_target: str) -> tuple[str, int]:
    if risk_target == "medium":
        item_name = rng.choice(MEDIUM_RISK_FOODS)
    else:
        item_name = rng.choice(LOW_RISK_FOODS)
    for category, items in FOOD_CATALOG.items():
        for candidate_name, lo, hi in items:
            if candidate_name == item_name:
                return candidate_name, rng.randint(lo, hi)
    # Fallback should never happen, but keeps the generator robust if the lists diverge.
    return item_name, rng.randint(199, 1499)


def _build_event_timestamp(rng: random.Random, now: datetime, archetype: Archetype) -> datetime:
    days_ago = rng.randint(0, 13)
    hour = rng.choice(archetype.hour_choices)
    minute = rng.choice([0, 5, 10, 15, 20, 30, 45])
    day = (now - timedelta(days=days_ago)).date()
    ts = datetime.combine(day, time(hour=hour, minute=minute))
    if ts > now:
        ts -= timedelta(days=1)
    return ts


def _local_score_food(item_name: str, quantity: float) -> LocalScore:
    """Deterministic, demo-safe scoring that never touches K2 or Tavily."""
    name = item_name.lower()
    high = [
        "ice cream",
        "pastry",
        "syrup",
        "sugar",
        "sweetened",
        "nacho",
        "cheeseburger",
        "cake",
        "cookie",
        "donut",
        "frozen pepperoni pizza",
    ]
    low = [
        "salmon",
        "broccoli",
        "spinach",
        "kale",
        "avocado",
        "almond",
        "walnut",
        "olive oil",
        "egg",
        "chicken breast",
        "lentil",
        "chickpea",
        "greek yogurt",
        "blueberr",
        "strawberr",
        "tofu",
        "apple slices",
        "hummus",
        "string cheese",
        "salad",
        "soup",
        "protein box",
    ]
    medium = [
        "milkshake",
        "turkey",
        "quinoa",
        "brown rice",
        "granola bar",
        "protein pancake",
        "trail mix",
        "pretzels",
        "protein bar",
        "veggie sushi",
        "wrap",
        "burrito bowl",
        "yogurt parfait",
        "omelet",
    ]

    qty_penalty = max(0.0, quantity - 1.0) * 4.0

    for k in high:
        if k in name:
            score = min(100, int(round(82 + qty_penalty)))
            return {
                "score": score,
                "glycemic_impact": "high",
                "reasoning": f"{item_name} is likely high in refined carbohydrates and added sugar, so larger portions can drive a stronger glucose spike.",
            }
    for k in low:
        if k in name:
            score = max(0, int(round(15 + qty_penalty / 2)))
            return {
                "score": score,
                "glycemic_impact": "low",
                "reasoning": f"{item_name} is nutrient-dense with lower glycemic load, and the portion size is less likely to cause a sharp glucose rise.",
            }
    for k in medium:
        if k in name:
            score = max(0, min(100, int(round(38 + qty_penalty / 2))))
            return {
                "score": score,
                "glycemic_impact": "medium",
                "reasoning": f"{item_name} has a moderate expected impact on blood glucose; portion size and preparation matter.",
            }

    score = max(0, min(100, int(round(42 + qty_penalty / 2))))
    return {
        "score": score,
        "glycemic_impact": "medium",
        "reasoning": f"{item_name} has a moderate expected impact on blood glucose; portion size and preparation matter.",
    }


def _clear_demo(db) -> None:
    users = db.query(models.User).filter(models.User.email.like("cohort-demo-%@mcb.test")).all()
    for user in users:
        db.delete(user)
    db.commit()


def _publish_cohort_snapshot(redis_client, db) -> None:
    if redis_client is None:
        return
    payload = mlr.as_dict(mlr.project_cohort(db))
    payload["source"] = "seed_simulated_cohort"
    payload["generated_at"] = datetime.utcnow().isoformat()
    redis_client.publish("cohort:update", json.dumps(payload, default=str))


def _seed_user(
    *,
    db,
    redis_client,
    rng: random.Random,
    index: int,
    now: datetime,
    min_events: int,
    max_events: int,
    live_score: bool,
) -> tuple[models.User, int]:
    archetype = _pick_archetype(rng)
    user = models.User(
        clerk_user_id=f"cohort-demo-patient-{index:03d}",
        email=f"cohort-demo-patient-{index:03d}@mcb.test",
        role="patient",
        profile_json=_build_profile(rng, archetype),
        baseline_premium_cents=settings.DEMO_BASELINE_PREMIUM_CENTS,
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    event_floor = max(min_events, archetype.event_count_range[0])
    event_ceiling = min(max_events, archetype.event_count_range[1])
    if event_ceiling < event_floor:
        event_ceiling = event_floor
    event_count = rng.randint(event_floor, event_ceiling)
    events_created = 0
    generated_scores: list[tuple[datetime, int]] = []
    event_payloads: list[dict[str, object]] = []
    for event_idx in range(event_count):
        merchant = _pick_merchant(rng, archetype)
        risk_target = _pick_risk_target(rng)
        item_name, unit_price_cents = _pick_food_for_risk(rng, risk_target)
        quantity = rng.choice([1, 1, 1, 1, 2])
        occurred_at = _build_event_timestamp(rng, now, archetype)
        event = models.FoodEvent(
            user_id=user.id,
            source="simulated",
            source_ref=f"sim:{user.clerk_user_id}:{event_idx}",
            sku=f"SIM-{rng.randint(100000, 999999)}",
            merchant=merchant["name"],
            item_name=item_name,
            quantity=quantity,
            unit_price_cents=unit_price_cents,
            occurred_at=occurred_at,
            raw_json={
                "seed": True,
                "archetype": archetype.name,
                "merchant_channels": merchant["channels"],
                "risk_target": risk_target,
            },
        )
        db.add(event)
        db.flush()
        db.refresh(event)

        if live_score:
            summary = pipeline.process_food_event(db, event)
            if redis_client is not None:
                pipeline.publish_score_update(redis_client, user.id, summary)
            events_created += 1
            continue

        score = _local_score_food(item_name, quantity)
        food_score = models.FoodScore(
            food_event_id=event.id,
            gemini_risk_score=score["score"],
            glycemic_impact=score["glycemic_impact"],
            reasoning=score["reasoning"],
            model_version="simulated-v1",
        )
        db.add(food_score)
        generated_scores.append((occurred_at, score["score"]))
        event_payloads.append(
            {
                "event_id": event.id,
                "food_score": {
                    "score": score["score"],
                    "glycemic_impact": score["glycemic_impact"],
                    "reasoning": score["reasoning"],
                    "model": "simulated-v1",
                },
            }
        )
        events_created += 1

    if not live_score:
        rolling_score = rules.compute_rolling_score(generated_scores, now=now)
        baseline_a1c = float((user.profile_json or {}).get("baseline_A1C", 5.9))
        risk_band = rules.ada_band(rolling_score, baseline_a1c)
        rolling_window_start = now - timedelta(days=rules.ROLLING_WINDOW_DAYS)
        rolling = rules.RollingScoreResult(
            rolling_score=rolling_score,
            risk_band=risk_band,
            window_start=rolling_window_start,
            window_end=now,
            event_count=len(generated_scores),
        )
        db.add(
            models.UserScore(
                user_id=user.id,
                window_start=rolling.window_start,
                window_end=rolling.window_end,
                rolling_score=rolling.rolling_score,
                risk_band=rolling.risk_band,
            )
        )

        mult = pricing.risk_multiplier(rolling.rolling_score)
        adjusted = int(round(user.baseline_premium_cents * mult))
        credit = user.baseline_premium_cents - adjusted
        period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        if period_start.month == 12:
            period_end = period_start.replace(year=period_start.year + 1, month=1) - timedelta(seconds=1)
        else:
            period_end = period_start.replace(month=period_start.month + 1) - timedelta(seconds=1)
        db.add(
            models.InsuranceCredit(
                user_id=user.id,
                period_start=period_start,
                period_end=period_end,
                credit_cents=credit,
                adjusted_premium_cents=adjusted,
                edi835_json=generate_edi835(
                    user=user,
                    rolling_score=rolling.rolling_score,
                    risk_band=rolling.risk_band,
                    credit_cents=credit,
                    adjusted_premium_cents=adjusted,
                    period_start=period_start,
                    period_end=period_end,
                ),
            )
        )
        db.commit()

        if event_payloads:
            summary = {
                **event_payloads[-1],
                "rolling": {
                    "score": rolling.rolling_score,
                    "risk_band": rolling.risk_band,
                },
                "premium": {
                    "baseline_cents": user.baseline_premium_cents,
                    "adjusted_cents": adjusted,
                    "credit_cents": credit,
                },
                "ts": datetime.utcnow().isoformat(),
            }
            if redis_client is not None:
                pipeline.publish_score_update(redis_client, user.id, summary)
        return user, events_created

    return user, events_created


def seed(*, user_count: int, min_events: int, max_events: int, seed_value: int, live_score: bool) -> None:
    rng = random.Random(seed_value)
    db = SessionLocal()
    redis_client = get_redis()
    try:
        _clear_demo(db)

        insurer = models.User(
            clerk_user_id="cohort-demo-insurer",
            email="cohort-demo-insurer@mcb.test",
            role="insurer",
            profile_json={"org": "Synthetic Cohort Health"},
            baseline_premium_cents=0,
        )
        db.add(insurer)
        db.commit()

        now = datetime.utcnow()
        total_events = 0
        patients: list[models.User] = []
        for index in range(user_count):
            user, events_created = _seed_user(
                db=db,
                redis_client=redis_client,
                rng=rng,
                index=index,
                now=now,
                min_events=min_events,
                max_events=max_events,
                live_score=live_score,
            )
            patients.append(user)
            total_events += events_created

            if (index + 1) % 5 == 0 or index == user_count - 1:
                # Refresh the cohort view in small batches so the demo stays responsive.
                _publish_cohort_snapshot(redis_client, db)

        print(
            f"Seeded {len(patients)} synthetic patients, 1 insurer, and {total_events} food events."
        )
    finally:
        db.close()


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Seed a synthetic metabolic cohort and stream it to Redis.")
    parser.add_argument("--users", type=int, default=DEFAULT_USER_COUNT, help="Number of synthetic patients to create.")
    parser.add_argument("--min-events", type=int, default=DEFAULT_MIN_EVENTS, help="Minimum food events per patient.")
    parser.add_argument("--max-events", type=int, default=DEFAULT_MAX_EVENTS, help="Maximum food events per patient.")
    parser.add_argument("--seed", type=int, default=26, help="RNG seed for reproducible demos.")
    parser.add_argument(
        "--live-score",
        action="store_true",
        help="Use the normal K2/Tavily scoring pipeline instead of the local simulator.",
    )
    return parser.parse_args()


if __name__ == "__main__":
    args = parse_args()
    seed(
        user_count=max(1, args.users),
        min_events=max(1, args.min_events),
        max_events=max(args.min_events, args.max_events),
        seed_value=args.seed,
        live_score=args.live_score,
    )
