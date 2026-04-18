from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.db import models
from app.db.session import Base
from app.insurance.mlr import project_cohort


def make_db():
    engine = create_engine("sqlite:///:memory:", future=True)
    Base.metadata.create_all(engine)
    session_cls = sessionmaker(bind=engine, autoflush=False, autocommit=False, future=True)
    return session_cls()


def test_project_cohort_handles_invalid_or_missing_baseline_a1c():
    db = make_db()

    users = [
        models.User(
            clerk_user_id="p-null-a1c",
            email="null-a1c@example.com",
            role="patient",
            profile_json={"baseline_A1C": None},
            baseline_premium_cents=42000,
        ),
        models.User(
            clerk_user_id="p-bad-a1c",
            email="bad-a1c@example.com",
            role="patient",
            profile_json={"baseline_A1C": "n/a"},
            baseline_premium_cents=42000,
        ),
        models.User(
            clerk_user_id="p-good-a1c",
            email="good-a1c@example.com",
            role="patient",
            profile_json={"baseline_A1C": 6.8},
            baseline_premium_cents=42000,
        ),
    ]
    db.add_all(users)
    db.commit()

    projection = project_cohort(db)

    assert projection.member_count == 3
    assert projection.band_counts["normal"] + projection.band_counts["prediabetic"] + projection.band_counts["diabetic"] == 3
    assert projection.baseline_claims_cents > 0
    assert projection.projected_claims_cents > 0
