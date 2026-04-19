"""composite indexes for hot dashboard queries

Revision ID: 0003
Revises: 0002
Create Date: 2026-04-18

Adds composite indexes that cover the queries hit on every food event,
dashboard render, and insurer view. Existing single-column indexes are
left in place to keep the down-grade simple.
"""
from alembic import op


revision = "0003"
down_revision = "0002"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_index(
        "ix_food_events_user_occurred",
        "food_events",
        ["user_id", "occurred_at"],
    )
    op.create_index(
        "ix_user_scores_user_computed",
        "user_scores",
        ["user_id", "computed_at"],
    )
    op.create_index(
        "ix_insurance_credits_user_created",
        "insurance_credits",
        ["user_id", "created_at"],
    )


def downgrade() -> None:
    op.drop_index("ix_insurance_credits_user_created", table_name="insurance_credits")
    op.drop_index("ix_user_scores_user_computed", table_name="user_scores")
    op.drop_index("ix_food_events_user_occurred", table_name="food_events")
