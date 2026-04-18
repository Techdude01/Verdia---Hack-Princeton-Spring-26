"""initial schema

Revision ID: 0001
Revises:
Create Date: 2026-04-17

"""
from alembic import op
import sqlalchemy as sa


revision = "0001"
down_revision = None
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "users",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("clerk_user_id", sa.String(128), nullable=False),
        sa.Column("email", sa.String(256), nullable=True),
        sa.Column("role", sa.String(16), nullable=False, server_default="patient"),
        sa.Column("profile_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("baseline_premium_cents", sa.Integer(), nullable=False, server_default="42000"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("clerk_user_id"),
    )
    op.create_index("ix_users_clerk_user_id", "users", ["clerk_user_id"])

    op.create_table(
        "food_events",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("source", sa.String(16), nullable=False),
        sa.Column("sku", sa.String(128), nullable=True),
        sa.Column("merchant", sa.String(128), nullable=True),
        sa.Column("item_name", sa.String(256), nullable=False),
        sa.Column("quantity", sa.Float(), nullable=False, server_default="1.0"),
        sa.Column("unit_price_cents", sa.Integer(), nullable=True),
        sa.Column("occurred_at", sa.DateTime(), nullable=False),
        sa.Column("raw_json", sa.JSON(), nullable=False, server_default="{}"),
    )
    op.create_index("ix_food_events_user_id", "food_events", ["user_id"])
    op.create_index("ix_food_events_occurred_at", "food_events", ["occurred_at"])

    op.create_table(
        "food_scores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("food_event_id", sa.Integer(), sa.ForeignKey("food_events.id", ondelete="CASCADE"), nullable=False),
        sa.Column("gemini_risk_score", sa.Integer(), nullable=False),
        sa.Column("glycemic_impact", sa.String(8), nullable=False),
        sa.Column("reasoning", sa.Text(), nullable=False),
        sa.Column("model_version", sa.String(64), nullable=False, server_default="MBZUAI-IFM/K2-Think-v2"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("food_event_id"),
    )

    op.create_table(
        "user_scores",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("window_start", sa.DateTime(), nullable=False),
        sa.Column("window_end", sa.DateTime(), nullable=False),
        sa.Column("rolling_score", sa.Float(), nullable=False),
        sa.Column("risk_band", sa.String(16), nullable=False),
        sa.Column("computed_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_user_scores_user_id", "user_scores", ["user_id"])
    op.create_index("ix_user_scores_computed_at", "user_scores", ["computed_at"])

    op.create_table(
        "insurance_credits",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("period_start", sa.DateTime(), nullable=False),
        sa.Column("period_end", sa.DateTime(), nullable=False),
        sa.Column("credit_cents", sa.Integer(), nullable=False),
        sa.Column("adjusted_premium_cents", sa.Integer(), nullable=False),
        sa.Column("edi835_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.Column("created_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
    )
    op.create_index("ix_insurance_credits_user_id", "insurance_credits", ["user_id"])
    op.create_index("ix_insurance_credits_created_at", "insurance_credits", ["created_at"])

    op.create_table(
        "cohort_snapshots",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("insurer_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("snapshot_date", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("avg_score", sa.Float(), nullable=False),
        sa.Column("projected_claims_cents", sa.Integer(), nullable=False),
        sa.Column("baseline_claims_cents", sa.Integer(), nullable=False),
        sa.Column("mlr_delta", sa.Float(), nullable=False),
    )


def downgrade() -> None:
    op.drop_table("cohort_snapshots")
    op.drop_table("insurance_credits")
    op.drop_table("user_scores")
    op.drop_table("food_scores")
    op.drop_index("ix_food_events_occurred_at", table_name="food_events")
    op.drop_index("ix_food_events_user_id", table_name="food_events")
    op.drop_table("food_events")
    op.drop_index("ix_users_clerk_user_id", table_name="users")
    op.drop_table("users")
