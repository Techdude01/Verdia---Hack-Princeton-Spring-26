"""Insurer dashboard: cohort projection, claims log, MLR."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import desc
from sqlalchemy.orm import Session

from app.auth.clerk import require_role
from app.db import models
from app.db.session import get_db
from app.insurance import mlr

router = APIRouter(prefix="/insurer", tags=["insurer"])


@router.get("/cohort")
def cohort(
    _user: models.User = Depends(require_role("insurer")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    projection = mlr.project_cohort(db)
    return mlr.as_dict(projection)


@router.get("/claims")
def claims(
    limit: int = 50,
    _user: models.User = Depends(require_role("insurer")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    q = (
        db.query(models.InsuranceCredit, models.User)
        .join(models.User, models.User.id == models.InsuranceCredit.user_id)
        .order_by(desc(models.InsuranceCredit.created_at))
        .limit(limit)
    )
    items = []
    for credit, u in q.all():
        items.append({
            "id": credit.id,
            "member_id": u.id,
            "member_email": u.email,
            "credit_cents": credit.credit_cents,
            "adjusted_premium_cents": credit.adjusted_premium_cents,
            "period_start": credit.period_start.isoformat(),
            "period_end": credit.period_end.isoformat(),
            "created_at": credit.created_at.isoformat(),
            "edi835": credit.edi835_json,
        })
    return {"items": items}


@router.get("/members")
def members(
    _user: models.User = Depends(require_role("insurer")),
    db: Session = Depends(get_db),
) -> dict[str, Any]:
    patients = db.query(models.User).filter(models.User.role == "patient").all()
    out = []
    for p in patients:
        latest_score = (
            db.query(models.UserScore)
            .filter(models.UserScore.user_id == p.id)
            .order_by(desc(models.UserScore.computed_at))
            .first()
        )
        latest_credit = (
            db.query(models.InsuranceCredit)
            .filter(models.InsuranceCredit.user_id == p.id)
            .order_by(desc(models.InsuranceCredit.created_at))
            .first()
        )
        out.append({
            "id": p.id,
            "email": p.email,
            "profile": p.profile_json,
            "rolling_score": latest_score.rolling_score if latest_score else None,
            "risk_band": latest_score.risk_band if latest_score else None,
            "adjusted_premium_cents": latest_credit.adjusted_premium_cents if latest_credit else p.baseline_premium_cents,
            "baseline_premium_cents": p.baseline_premium_cents,
        })
    return {"items": out}
