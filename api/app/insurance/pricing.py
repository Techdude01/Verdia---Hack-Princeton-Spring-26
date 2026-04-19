"""Score -> premium adjustment -> insurance credit record + mock 835."""
from __future__ import annotations

from datetime import datetime, timedelta, timezone
from sqlalchemy.orm import Session

from app.db import models
from app.scoring.rules import RollingScoreResult
from app.insurance import edi835

# Risk multiplier spans 0.85 (best-case 15% discount) to 1.10 (worst-case 10% surcharge).
MIN_MULT = 0.85
MAX_MULT = 1.10


def risk_multiplier(rolling_score: float) -> float:
    """Map 0..100 rolling score to premium multiplier in [MIN_MULT, MAX_MULT].

    A rolling score of 0 (best behavior) -> 0.85 premium multiplier.
    A rolling score of 100 (worst behavior) -> 1.10 premium multiplier.
    Linear interpolation.
    """
    x = max(0.0, min(100.0, rolling_score)) / 100.0
    mult = MIN_MULT + x * (MAX_MULT - MIN_MULT)
    return round(mult, 4)


def recompute_credit(
    db: Session,
    user: models.User,
    rolling: RollingScoreResult,
    *,
    commit: bool = False,
) -> models.InsuranceCredit:
    """Compute and persist an insurance credit row.

    Flushes by default; pass `commit=True` to persist immediately. The pipeline
    batches all of a request's writes into a single commit.
    """
    mult = risk_multiplier(rolling.rolling_score)
    adjusted = int(round(user.baseline_premium_cents * mult))
    credit = user.baseline_premium_cents - adjusted  # positive = savings

    now = datetime.now(timezone.utc).replace(tzinfo=None)
    period_start = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    if period_start.month == 12:
        period_end = period_start.replace(year=period_start.year + 1, month=1) - timedelta(seconds=1)
    else:
        period_end = period_start.replace(month=period_start.month + 1) - timedelta(seconds=1)

    edi_json = edi835.generate(
        user=user,
        rolling_score=rolling.rolling_score,
        risk_band=rolling.risk_band,
        credit_cents=credit,
        adjusted_premium_cents=adjusted,
        period_start=period_start,
        period_end=period_end,
    )

    record = models.InsuranceCredit(
        user_id=user.id,
        period_start=period_start,
        period_end=period_end,
        credit_cents=credit,
        adjusted_premium_cents=adjusted,
        edi835_json=edi_json,
    )
    db.add(record)
    if commit:
        db.commit()
        db.refresh(record)
    else:
        db.flush()
    return record
