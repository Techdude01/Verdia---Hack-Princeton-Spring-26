from datetime import datetime
from sqlalchemy import String, Integer, Float, DateTime, ForeignKey, JSON, Text, func
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.session import Base


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    clerk_user_id: Mapped[str] = mapped_column(String(128), unique=True, index=True)
    email: Mapped[str | None] = mapped_column(String(256), nullable=True)
    role: Mapped[str] = mapped_column(String(16), default="patient")  # patient | insurer
    profile_json: Mapped[dict] = mapped_column(JSON, default=dict)
    baseline_premium_cents: Mapped[int] = mapped_column(Integer, default=42000)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    food_events: Mapped[list["FoodEvent"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    knot_accounts: Mapped[list["KnotAccount"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    scores: Mapped[list["UserScore"]] = relationship(back_populates="user", cascade="all, delete-orphan")
    credits: Mapped[list["InsuranceCredit"]] = relationship(back_populates="user", cascade="all, delete-orphan")


class FoodEvent(Base):
    __tablename__ = "food_events"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    source: Mapped[str] = mapped_column(String(16))  # knot | manual | seed
    source_ref: Mapped[str | None] = mapped_column(String(255), nullable=True, index=True)
    sku: Mapped[str | None] = mapped_column(String(128), nullable=True)
    merchant: Mapped[str | None] = mapped_column(String(128), nullable=True)
    item_name: Mapped[str] = mapped_column(String(256))
    quantity: Mapped[float] = mapped_column(Float, default=1.0)
    unit_price_cents: Mapped[int | None] = mapped_column(Integer, nullable=True)
    occurred_at: Mapped[datetime] = mapped_column(DateTime, index=True)
    raw_json: Mapped[dict] = mapped_column(JSON, default=dict)

    user: Mapped[User] = relationship(back_populates="food_events")
    score: Mapped["FoodScore | None"] = relationship(back_populates="food_event", uselist=False, cascade="all, delete-orphan")


class FoodScore(Base):
    __tablename__ = "food_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    food_event_id: Mapped[int] = mapped_column(ForeignKey("food_events.id", ondelete="CASCADE"), unique=True)
    gemini_risk_score: Mapped[int] = mapped_column(Integer)  # 0-100
    glycemic_impact: Mapped[str] = mapped_column(String(8))  # low | medium | high
    reasoning: Mapped[str] = mapped_column(Text)
    model_version: Mapped[str] = mapped_column(String(64), default="MBZUAI-IFM/K2-Think-v2")
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())

    food_event: Mapped[FoodEvent] = relationship(back_populates="score")


class UserScore(Base):
    __tablename__ = "user_scores"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    window_start: Mapped[datetime] = mapped_column(DateTime)
    window_end: Mapped[datetime] = mapped_column(DateTime)
    rolling_score: Mapped[float] = mapped_column(Float)
    risk_band: Mapped[str] = mapped_column(String(16))  # normal | prediabetic | diabetic
    computed_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="scores")


class InsuranceCredit(Base):
    __tablename__ = "insurance_credits"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    period_start: Mapped[datetime] = mapped_column(DateTime)
    period_end: Mapped[datetime] = mapped_column(DateTime)
    credit_cents: Mapped[int] = mapped_column(Integer)
    adjusted_premium_cents: Mapped[int] = mapped_column(Integer)
    edi835_json: Mapped[dict] = mapped_column(JSON, default=dict)
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), index=True)

    user: Mapped[User] = relationship(back_populates="credits")


class CohortSnapshot(Base):
    __tablename__ = "cohort_snapshots"

    id: Mapped[int] = mapped_column(primary_key=True)
    insurer_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"))
    snapshot_date: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    avg_score: Mapped[float] = mapped_column(Float)
    projected_claims_cents: Mapped[int] = mapped_column(Integer)
    baseline_claims_cents: Mapped[int] = mapped_column(Integer)
    mlr_delta: Mapped[float] = mapped_column(Float)


class KnotAccount(Base):
    __tablename__ = "knot_accounts"

    id: Mapped[int] = mapped_column(primary_key=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), index=True)
    merchant_id: Mapped[int] = mapped_column(Integer, index=True)
    merchant_name: Mapped[str | None] = mapped_column(String(128), nullable=True)
    connection_status: Mapped[str] = mapped_column(String(32), default="connected")
    sync_cursor: Mapped[str | None] = mapped_column(Text, nullable=True)
    last_webhook_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    last_synced_at: Mapped[datetime | None] = mapped_column(DateTime, nullable=True)
    linked_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    raw_json: Mapped[dict] = mapped_column(JSON, default=dict)

    user: Mapped[User] = relationship(back_populates="knot_accounts")
