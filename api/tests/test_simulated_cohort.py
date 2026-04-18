from datetime import datetime
import random

from scripts.seed_simulated_cohort import (
    ARCHETYPES,
    _build_event_timestamp,
    _build_profile,
    _pick_archetype,
    _pick_food_for_risk,
    _local_score_food,
    DEFAULT_MIN_EVENTS,
    DEFAULT_MAX_EVENTS,
)


def test_build_profile_stays_within_constrained_health_ranges():
    rng = random.Random(7)
    archetype = ARCHETYPES[2]
    profile = _build_profile(rng, archetype)

    assert archetype.a1c_range[0] <= profile["baseline_A1C"] <= archetype.a1c_range[1]
    assert archetype.weight_range[0] <= profile["weight_kg"] <= archetype.weight_range[1]
    assert profile["diet_style"] == archetype.name
    assert profile["age"] >= 26
    assert profile["age"] <= 69


def test_pick_food_uses_known_categorized_catalog():
    rng = random.Random(11)
    item_name, unit_price_cents = _pick_food_for_risk(rng, "low")

    assert isinstance(item_name, str) and item_name
    assert 100 <= unit_price_cents <= 2000


def test_event_timestamp_is_recent_and_obeys_hour_choices():
    rng = random.Random(19)
    now = datetime(2026, 4, 18, 12, 0, 0)
    archetype = _pick_archetype(rng)

    ts = _build_event_timestamp(rng, now, archetype)

    assert ts <= now
    assert 0 <= (now - ts).total_seconds() <= 14 * 24 * 3600
    assert ts.hour in archetype.hour_choices


def test_local_scoring_prefers_low_and_medium_risk_foods():
    low = _local_score_food("Greek Yogurt Cup", 1)
    medium = _local_score_food("Turkey Sandwich", 1)
    high = _local_score_food("Chocolate Cake Slice", 2)

    assert low["glycemic_impact"] == "low"
    assert low["score"] < medium["score"]
    assert medium["glycemic_impact"] in {"low", "medium"}
    assert high["glycemic_impact"] == "high"
    assert high["score"] > medium["score"]


def test_medium_picker_stays_in_medium_basket():
    rng = random.Random(23)
    item_name, _ = _pick_food_for_risk(rng, "medium")

    medium_signal_words = (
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
    )
    assert any(word in item_name.lower() for word in medium_signal_words)


def test_default_event_window_is_small():
    assert DEFAULT_MIN_EVENTS <= 2
    assert DEFAULT_MAX_EVENTS <= 4
