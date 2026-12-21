"""Add explicit owner-scoped legacy deal/event provenance, without backfill.

Revision ID: c8e913fa5320
Revises: b7d802e9f421

Older deals/events have no authoritative import marker. Preserve every row
unchanged; reconciliation of ambiguous prior imports requires explicit review.
"""
from alembic import op
import sqlalchemy as sa

revision = "c8e913fa5320"
down_revision = "b7d802e9f421"
branch_labels = None
depends_on = None


def upgrade():
    op.create_table(
        "legacy_deal_imports",
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("legacy_id", sa.String(255), nullable=False),
        sa.Column("deal_id", sa.String(), sa.ForeignKey("deals.id"), nullable=False),
        sa.Column("source_record", sa.JSON(), nullable=False),
        sa.PrimaryKeyConstraint("user_id", "legacy_id"),
        sa.UniqueConstraint("deal_id", name="uq_legacy_deal_import_backend"),
    )
    op.create_table(
        "legacy_event_imports",
        sa.Column("user_id", sa.String(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("legacy_event_id", sa.String(36), nullable=False),
        sa.Column("legacy_id", sa.String(255), nullable=False),
        sa.Column(
            "activity_event_id", sa.String(),
            sa.ForeignKey("activity_events.id"), nullable=False,
        ),
        sa.PrimaryKeyConstraint("user_id", "legacy_event_id"),
        sa.ForeignKeyConstraint(
            ["user_id", "legacy_id"],
            ["legacy_deal_imports.user_id", "legacy_deal_imports.legacy_id"],
        ),
        sa.UniqueConstraint("activity_event_id", name="uq_legacy_event_import_backend"),
    )


def downgrade():
    connection = op.get_bind()
    for table in ("legacy_event_imports", "legacy_deal_imports"):
        if connection.execute(sa.text(f"SELECT count(*) FROM {table}")).scalar():
            raise RuntimeError(
                "Cannot downgrade while legacy import mappings exist; "
                "preserve provenance and reconcile on a backed-up copy first."
            )
    op.drop_table("legacy_event_imports")
    op.drop_table("legacy_deal_imports")
