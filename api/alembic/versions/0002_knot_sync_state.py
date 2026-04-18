"""knot sync state

Revision ID: 0002
Revises: 0001
Create Date: 2026-04-18

"""
from alembic import op
import sqlalchemy as sa


revision = "0002"
down_revision = "0001"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("food_events", sa.Column("source_ref", sa.String(length=255), nullable=True))
    op.create_index("ix_food_events_source_ref", "food_events", ["source_ref"])

    op.create_table(
        "knot_accounts",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column("user_id", sa.Integer(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("merchant_id", sa.Integer(), nullable=False),
        sa.Column("merchant_name", sa.String(length=128), nullable=True),
        sa.Column("connection_status", sa.String(length=32), nullable=False, server_default="connected"),
        sa.Column("sync_cursor", sa.Text(), nullable=True),
        sa.Column("last_webhook_at", sa.DateTime(), nullable=True),
        sa.Column("last_synced_at", sa.DateTime(), nullable=True),
        sa.Column("linked_at", sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column("raw_json", sa.JSON(), nullable=False, server_default="{}"),
        sa.UniqueConstraint("user_id", "merchant_id", name="uq_knot_accounts_user_merchant"),
    )
    op.create_index("ix_knot_accounts_user_id", "knot_accounts", ["user_id"])
    op.create_index("ix_knot_accounts_merchant_id", "knot_accounts", ["merchant_id"])


def downgrade() -> None:
    op.drop_index("ix_knot_accounts_merchant_id", table_name="knot_accounts")
    op.drop_index("ix_knot_accounts_user_id", table_name="knot_accounts")
    op.drop_table("knot_accounts")
    op.drop_index("ix_food_events_source_ref", table_name="food_events")
    op.drop_column("food_events", "source_ref")
