"""Add local decision foundation fields.

Revision ID: 9c1735d2a8f1
Revises: 50287f78097c
"""

from alembic import op
import sqlalchemy as sa


revision = "9c1735d2a8f1"
down_revision = "50287f78097c"
branch_labels = None
depends_on = None


def upgrade() -> None:
    with op.batch_alter_table("deals") as batch_op:
        batch_op.add_column(
            sa.Column("revision", sa.Integer(), nullable=False, server_default="1")
        )
        batch_op.add_column(
            sa.Column("archived", sa.Boolean(), nullable=False, server_default="0")
        )
    with op.batch_alter_table("deals") as batch_op:
        batch_op.create_index("ix_deals_archived", ["archived"], unique=False)

    with op.batch_alter_table("deal_verdicts") as batch_op:
        batch_op.add_column(
            sa.Column("decision_type", sa.String(length=30), nullable=True)
        )
        batch_op.add_column(
            sa.Column(
                "assessment_revision",
                sa.Integer(),
                nullable=False,
                server_default="1",
            )
        )
        batch_op.add_column(
            sa.Column("snapshot_payload", sa.JSON(), nullable=True)
        )
        batch_op.add_column(
            sa.Column("missing_fields", sa.JSON(), nullable=False, server_default="[]")
        )
        batch_op.add_column(
            sa.Column("outdated", sa.Boolean(), nullable=False, server_default="0")
        )
    with op.batch_alter_table("deal_verdicts") as batch_op:
        batch_op.create_index("ix_deal_verdicts_outdated", ["outdated"], unique=False)


def downgrade() -> None:
    with op.batch_alter_table("deal_verdicts") as batch_op:
        batch_op.drop_index("ix_deal_verdicts_outdated")
        batch_op.drop_column("outdated")
        batch_op.drop_column("missing_fields")
        batch_op.drop_column("snapshot_payload")
        batch_op.drop_column("assessment_revision")
        batch_op.drop_column("decision_type")
    with op.batch_alter_table("deals") as batch_op:
        batch_op.drop_index("ix_deals_archived")
        batch_op.drop_column("archived")
        batch_op.drop_column("revision")
