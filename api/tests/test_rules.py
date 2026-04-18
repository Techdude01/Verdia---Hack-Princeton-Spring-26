from datetime import datetime, timedelta

from app.scoring.rules import compute_rolling_score, ada_band, DEFAULT_ROLLING_SCORE


def test_rolling_score_empty():
    assert compute_rolling_score([]) == DEFAULT_ROLLING_SCORE


def test_rolling_score_recency_weighted():
    now = datetime(2026, 4, 17, 12, 0)
    # recent bad event should dominate an older good event
    events = [
        (now - timedelta(days=5), 20),   # old, low risk
        (now - timedelta(hours=1), 90),  # fresh, high risk
    ]
    s = compute_rolling_score(events, now=now)
    assert s > 70, f"expected recent bad event to dominate, got {s}"


def test_rolling_score_old_decays():
    now = datetime(2026, 4, 17, 12, 0)
    events = [
        (now - timedelta(days=6), 100),  # very old
        (now - timedelta(hours=1), 10),  # fresh low
    ]
    s = compute_rolling_score(events, now=now)
    assert s < 40, f"expected decay to favor fresh low, got {s}"


def test_ada_band_diabetic_a1c():
    # once diabetic, always diabetic regardless of behavior
    assert ada_band(10.0, 7.2) == "diabetic"


def test_ada_band_normal_a1c_good_behavior():
    assert ada_band(20.0, 5.3) == "normal"


def test_ada_band_normal_a1c_bad_behavior():
    assert ada_band(80.0, 5.3) == "prediabetic"


def test_ada_band_prediabetic_a1c_bad_behavior():
    assert ada_band(80.0, 6.0) == "diabetic"


def test_ada_band_prediabetic_a1c_good_behavior():
    assert ada_band(20.0, 6.0) == "prediabetic"
