from app.insurance.pricing import risk_multiplier, MIN_MULT, MAX_MULT


def test_risk_multiplier_bounds():
    assert risk_multiplier(0.0) == MIN_MULT
    assert risk_multiplier(100.0) == MAX_MULT


def test_risk_multiplier_clamp():
    assert risk_multiplier(-50.0) == MIN_MULT
    assert risk_multiplier(500.0) == MAX_MULT


def test_risk_multiplier_monotonic():
    prev = risk_multiplier(0)
    for s in range(5, 105, 5):
        cur = risk_multiplier(s)
        assert cur >= prev
        prev = cur


def test_risk_multiplier_midpoint():
    mid = risk_multiplier(50.0)
    expected = (MIN_MULT + MAX_MULT) / 2
    assert abs(mid - expected) < 0.01
