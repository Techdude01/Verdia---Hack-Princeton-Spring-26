"""Rules engine: aggregate per-food scores into a user-level rolling metabolic score.

Rolling score = time-decay weighted mean of the last 7 days of food scores.
weight(event) = exp(-hours_ago / 72)  # ~3-day half-life

ADA risk banding combines the rolling behavioral score with the user's
baseline A1C to produce one of: 'normal' | 'prediabetic' | 'diabetic'.

Thresholds are constants at the top so they're easy to tune at demo time.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from typing import Iterable, Sequence

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db import models

ROLLING_WINDOW_DAYS = 7
DECAY_HOURS = 72.0  # ~3-day half-life for weight

NORMAL_A1C_MAX = 5.7
PREDIABETIC_A1C_MAX = 6.4

NORMAL_ROLLING_MAX = 40.0
PREDIABETIC_ROLLING_MAX = 65.0

DEFAULT_ROLLING_SCORE = 50.0


@dataclass
class RollingScoreResult:
    rolling_score: float
    risk_band: str
    window_start: datetime
    window_end: datetime
    event_count: int


def _weight(now: datetime, occurred_at: datetime) -> float:
    hours_ago = max(0.0, (now - occurred_at).total_seconds() / 3600.0)
    return math.exp(-hours_ago / DECAY_HOURS)


def compute_rolling_score(
    events_and_scores: Sequence[tuple[datetime, int]],
    now: datetime | None = None,
) -> float:
    """Pure function: given [(occurred_at, score_0_to_100), ...], return rolling score.

    Exposed separately from recompute_user_score so tests can drive it with
    synthetic data without a database.
    """
    now = now or datetime.now(timezone.utc).replace(tzinfo=None)
    if not events_and_scores:
        return DEFAULT_ROLLING_SCORE
    num = 0.0
    den = 0.0
    for occurred_at, score in events_and_scores:
        w = _weight(now, occurred_at)
        num += w * score
        den += w
    if den == 0:
        return DEFAULT_ROLLING_SCORE
    return num / den


def ada_band(rolling_score: float, baseline_a1c: float) -> str:
    """Combine behavioral rolling score with A1C to assign risk band.

    If A1C already diabetic, band is diabetic regardless of behavior.
    If A1C prediabetic, behavioral score can nudge up to diabetic.
    If A1C normal, behavioral score can push up to prediabetic.
    """
    if baseline_a1c >= PREDIABETIC_A1C_MAX + 0.01:
        return "diabetic"
    if baseline_a1c >= NORMAL_A1C_MAX:
        return "diabetic" if rolling_score >= PREDIABETIC_ROLLING_MAX else "prediabetic"
    if rolling_score >= PREDIABETIC_ROLLING_MAX:
        return "prediabetic"
    if rolling_score >= NORMAL_ROLLING_MAX:
        return "prediabetic"
    return "normal"


def recompute_user_score(
    db: Session, user: models.User, *, commit: bool = False
) -> RollingScoreResult:
    """Read last-7-days food scores for user, compute rolling + band, persist.

    Flushes by default; pass `commit=True` to persist immediately. The pipeline
    batches its writes into a single commit at the end of the request.
    """
    now = datetime.now(timezone.utc).replace(tzinfo=None)
    window_start = now - timedelta(days=ROLLING_WINDOW_DAYS)

    stmt = (
        select(models.FoodEvent.occurred_at, models.FoodScore.gemini_risk_score)
        .join(models.FoodScore, models.FoodScore.food_event_id == models.FoodEvent.id)
        .where(models.FoodEvent.user_id == user.id)
        .where(models.FoodEvent.occurred_at >= window_start)
    )
    rows: Iterable[tuple[datetime, int]] = db.execute(stmt).all()
    rows_list = [(r[0], r[1]) for r in rows]

    rolling = compute_rolling_score(rows_list, now=now)
    baseline_a1c = float((user.profile_json or {}).get("baseline_A1C", 5.9))
    band = ada_band(rolling, baseline_a1c)

    db.add(
        models.UserScore(
            user_id=user.id,
            window_start=window_start,
            window_end=now,
            rolling_score=rolling,
            risk_band=band,
        )
    )
    if commit:
        db.commit()
    else:
        db.flush()
    return RollingScoreResult(
        rolling_score=rolling,
        risk_band=band,
        window_start=window_start,
        window_end=now,
        event_count=len(rows_list),
    )
