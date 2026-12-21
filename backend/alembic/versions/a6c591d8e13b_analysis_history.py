"""Add immutable analysis history and activity.

Revision ID: a6c591d8e13b
Revises: 9c1735d2a8f1
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "a6c591d8e13b"
down_revision: Union[str, None] = "9c1735d2a8f1"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        "analysis_snapshots",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("deal_id", sa.String(), nullable=False),
        sa.Column("assessment_revision", sa.Integer(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("payload", sa.JSON(), nullable=False),
        sa.ForeignKeyConstraint(["deal_id"], ["deals.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint("deal_id", "id", name="uq_analysis_snapshots_deal_id_id"),
        sa.UniqueConstraint(
            "deal_id",
            "assessment_revision",
            "id",
            name="uq_analysis_snapshots_revision_operation",
        ),
    )
    op.create_index(
        "ix_analysis_snapshots_deal_id",
        "analysis_snapshots",
        ["deal_id"],
        unique=False,
    )

    op.create_table(
        "activity_events",
        sa.Column("id", sa.String(), nullable=False),
        sa.Column("deal_id", sa.String(), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("source_record_id", sa.String(length=36), nullable=True),
        sa.Column("old_status", sa.String(length=30), nullable=True),
        sa.Column("new_status", sa.String(length=30), nullable=True),
        sa.Column("expected_revision", sa.Integer(), nullable=True),
        sa.CheckConstraint(
            "event_type IN ('analysis_saved', 'decision_recorded', 'status_changed')",
            name="ck_activity_events_event_type",
        ),
        sa.ForeignKeyConstraint(["deal_id"], ["deals.id"]),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "deal_id",
            "event_type",
            "source_record_id",
            name="uq_activity_events_source",
        ),
    )
    op.create_index(
        "ix_activity_events_deal_id",
        "activity_events",
        ["deal_id"],
        unique=False,
    )
    op.create_index(
        "ix_activity_events_event_type",
        "activity_events",
        ["event_type"],
        unique=False,
    )

    with op.batch_alter_table("deal_verdicts") as batch_op:
        batch_op.add_column(sa.Column("analysis_snapshot_id", sa.String(), nullable=True))
        batch_op.create_foreign_key(
            "fk_deal_verdicts_analysis_snapshot_id_analysis_snapshots",
            "analysis_snapshots",
            ["analysis_snapshot_id"],
            ["id"],
        )
        batch_op.create_index(
            "ix_deal_verdicts_analysis_snapshot_id",
            ["analysis_snapshot_id"],
            unique=False,
        )


def downgrade() -> None:
    with op.batch_alter_table("deal_verdicts") as batch_op:
        batch_op.drop_index("ix_deal_verdicts_analysis_snapshot_id")
        batch_op.drop_constraint(
            "fk_deal_verdicts_analysis_snapshot_id_analysis_snapshots",
            type_="foreignkey",
        )
        batch_op.drop_column("analysis_snapshot_id")

    op.drop_index("ix_activity_events_event_type", table_name="activity_events")
    op.drop_index("ix_activity_events_deal_id", table_name="activity_events")
    op.drop_table("activity_events")
    op.drop_index(
        "ix_analysis_snapshots_deal_id",
        table_name="analysis_snapshots",
    )
    op.drop_table("analysis_snapshots")
