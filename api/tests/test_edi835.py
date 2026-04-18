from datetime import datetime

from app.db import models
from app.insurance.edi835 import generate


def test_edi835_shape():
    user = models.User(
        id=42,
        clerk_user_id="demo",
        email="demo@x.com",
        role="patient",
        profile_json={},
        baseline_premium_cents=42000,
    )
    out = generate(
        user=user,
        rolling_score=35.5,
        risk_band="normal",
        credit_cents=4200,
        adjusted_premium_cents=37800,
        period_start=datetime(2026, 4, 1),
        period_end=datetime(2026, 4, 30, 23, 59, 59),
    )
    assert out["transaction_type"] == "835"
    assert "interchange_control_number" in out
    assert out["claim"]["cpt"]["code"] == "S9445"
    assert out["payment"]["amount_cents"] == 4200
    assert out["metabolic_context"]["risk_band"] == "normal"
    assert out["claim"]["adjustments"][0]["amount_cents"] == 4200
