"""Insurer dashboard: cohort projection, claims log, MLR."""
from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends
from sqlalchemy import and_, desc, func, select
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
    patient_ids = [p.id for p in patients]

    latest_scores_by_user: dict[int, tuple[float, str]] = {}
    latest_credits_by_user: dict[int, int] = {}

    if patient_ids:
        latest_scores_subq = (
            select(
                models.UserScore.user_id,
                func.max(models.UserScore.computed_at).label("latest_computed_at"),
            )
            .where(models.UserScore.user_id.in_(patient_ids))
            .group_by(models.UserScore.user_id)
            .subquery()
        )
        latest_scores_stmt = (
            select(
                models.UserScore.user_id,
                models.UserScore.rolling_score,
                models.UserScore.risk_band,
            )
            .join(
                latest_scores_subq,
                and_(
                    models.UserScore.user_id == latest_scores_subq.c.user_id,
                    models.UserScore.computed_at == latest_scores_subq.c.latest_computed_at,
                ),
            )
        )
        for user_id, rolling_score, risk_band in db.execute(latest_scores_stmt).all():
            latest_scores_by_user[user_id] = (rolling_score, risk_band)

        latest_credits_subq = (
            select(
                models.InsuranceCredit.user_id,
                func.max(models.InsuranceCredit.created_at).label("latest_created_at"),
            )
            .where(models.InsuranceCredit.user_id.in_(patient_ids))
            .group_by(models.InsuranceCredit.user_id)
            .subquery()
        )
        latest_credits_stmt = (
            select(
                models.InsuranceCredit.user_id,
                models.InsuranceCredit.adjusted_premium_cents,
            )
            .join(
                latest_credits_subq,
                and_(
                    models.InsuranceCredit.user_id == latest_credits_subq.c.user_id,
                    models.InsuranceCredit.created_at == latest_credits_subq.c.latest_created_at,
                ),
            )
        )
        for user_id, adjusted_premium_cents in db.execute(latest_credits_stmt).all():
            latest_credits_by_user[user_id] = adjusted_premium_cents

    out = []
    for p in patients:
        latest_score = latest_scores_by_user.get(p.id)
        out.append({
            "id": p.id,
            "email": p.email,
            "profile": p.profile_json,
            "rolling_score": latest_score[0] if latest_score else None,
            "risk_band": latest_score[1] if latest_score else None,
            "adjusted_premium_cents": latest_credits_by_user.get(p.id, p.baseline_premium_cents),
            "baseline_premium_cents": p.baseline_premium_cents,
        })
    return {"items": out}
