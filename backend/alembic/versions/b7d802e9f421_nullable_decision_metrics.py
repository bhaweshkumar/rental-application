"""Preserve unavailable decision metrics as NULL.

Revision ID: b7d802e9f421
Revises: a6c591d8e13b
"""
from alembic import op
import sqlalchemy as sa

revision = "b7d802e9f421"
down_revision = "a6c591d8e13b"
branch_labels = None
depends_on = None

FIELDS = (
    "monthly_cash_flow", "dscr", "cap_rate", "cash_on_cash_return",
    "total_cash_required", "noi",
)


def upgrade():
    with op.batch_alter_table("deal_verdicts") as batch:
        for field in FIELDS:
            batch.alter_column(field, existing_type=sa.Float(), nullable=True)
    op.create_table(
        "wizard_create_operations",
        sa.Column("id", sa.String(length=36), primary_key=True),
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("deal_id", sa.String(), sa.ForeignKey("deals.id"), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("request", sa.JSON(), nullable=False),
    )


def downgrade():
    connection = op.get_bind()
    condition = " OR ".join(f"{field} IS NULL" for field in FIELDS)
    if connection.execute(sa.text(f"SELECT COUNT(*) FROM deal_verdicts WHERE {condition}")).scalar():
        raise RuntimeError("Cannot downgrade while unavailable decision metrics exist.")
    if connection.execute(sa.text("SELECT COUNT(*) FROM wizard_create_operations")).scalar():
        raise RuntimeError("Cannot downgrade while wizard operation records exist.")
    op.drop_table("wizard_create_operations")
    with op.batch_alter_table("deal_verdicts") as batch:
        for field in FIELDS:
            batch.alter_column(field, existing_type=sa.Float(), nullable=False)
