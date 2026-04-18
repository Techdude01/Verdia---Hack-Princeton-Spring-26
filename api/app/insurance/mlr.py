"""Cohort-level projections for the insurer dashboard.

Computes projected annual claims cost for the cohort under two scenarios:
- Baseline: every member treated as their baseline-A1C risk band.
- Program:  rolling-score-aware band (can be better OR worse than baseline).

Uses published-ish annual medical cost per member by risk band as constants.
Real actuarial tables would replace these for production.
"""
from __future__ import annotations

from dataclasses import dataclass, asdict

from sqlalchemy import select, func
from sqlalchemy.orm import Session

from app.db import models
from app.scoring.rules import ada_band

# Annual medical cost per member, by band (USD cents). Calibrated against
# published CDC/ADA cost-of-diabetes ranges, not precise.
ANNUAL_COST_BY_BAND = {
    "normal": 550_000,      # $5,500
    "prediabetic": 900_000,  # $9,000
    "diabetic": 1_350_000,   # $13,500
}


@dataclass
class CohortProjection:
    member_count: int
    avg_rolling_score: float
    band_counts: dict
    baseline_claims_cents: int
    projected_claims_cents: int
    projected_savings_cents: int
    mlr_delta_pct: float


def project_cohort(db: Session) -> CohortProjection:
    patients = db.query(models.User).filter(models.User.role == "patient").all()
    if not patients:
        return CohortProjection(
            member_count=0,
            avg_rolling_score=0.0,
            band_counts={"normal": 0, "prediabetic": 0, "diabetic": 0},
            baseline_claims_cents=0,
            projected_claims_cents=0,
            projected_savings_cents=0,
            mlr_delta_pct=0.0,
        )

    latest_scores: dict[int, float] = {}
    subq = (
        select(
            models.UserScore.user_id,
            func.max(models.UserScore.computed_at).label("latest"),
        )
        .group_by(models.UserScore.user_id)
        .subquery()
    )
    stmt = (
        select(models.UserScore)
        .join(
            subq,
            (models.UserScore.user_id == subq.c.user_id)
            & (models.UserScore.computed_at == subq.c.latest),
        )
    )
    for us in db.execute(stmt).scalars().all():
        latest_scores[us.user_id] = us.rolling_score

    band_counts = {"normal": 0, "prediabetic": 0, "diabetic": 0}
    baseline_band_counts = {"normal": 0, "prediabetic": 0, "diabetic": 0}
    rolling_sum = 0.0
    rolling_n = 0

    for p in patients:
        a1c = float((p.profile_json or {}).get("baseline_A1C", 5.9))
        if a1c >= 6.5:
            baseline_band = "diabetic"
        elif a1c >= 5.7:
            baseline_band = "prediabetic"
        else:
            baseline_band = "normal"
        baseline_band_counts[baseline_band] += 1

        rolling = latest_scores.get(p.id, 50.0)
        band = ada_band(rolling, a1c)
        band_counts[band] += 1
        rolling_sum += rolling
        rolling_n += 1

    baseline_claims = sum(ANNUAL_COST_BY_BAND[b] * c for b, c in baseline_band_counts.items())
    projected_claims = sum(ANNUAL_COST_BY_BAND[b] * c for b, c in band_counts.items())
    savings = baseline_claims - projected_claims

    # MLR delta (simplified): claims / premium dollars. With a notional $6K/yr
    # premium per member, compute pct-point delta in MLR.
    notional_premium_per_member = 600_000
    total_premium = notional_premium_per_member * len(patients)
    baseline_mlr = baseline_claims / total_premium if total_premium else 0.0
    projected_mlr = projected_claims / total_premium if total_premium else 0.0
    mlr_delta_pct = (baseline_mlr - projected_mlr) * 100.0

    return CohortProjection(
        member_count=len(patients),
        avg_rolling_score=(rolling_sum / rolling_n) if rolling_n else 0.0,
        band_counts=band_counts,
        baseline_claims_cents=baseline_claims,
        projected_claims_cents=projected_claims,
        projected_savings_cents=savings,
        mlr_delta_pct=round(mlr_delta_pct, 2),
    )


def as_dict(p: CohortProjection) -> dict:
    return asdict(p)
