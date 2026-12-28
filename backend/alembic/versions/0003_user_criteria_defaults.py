"""Add user_criteria_defaults (Phase 25, REQ-2601, NFR-2601).

Downgrade drops the table and destroys the owner's stored default targets.

Revision ID: 0003
Revises: 0002
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0003'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'user_criteria_defaults',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=False),
        sa.Column('monthly_cash_flow_target', sa.Float(), nullable=True),
        sa.Column('dscr_target', sa.Float(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.CheckConstraint(
            'dscr_target IS NULL OR (dscr_target >= 0 AND dscr_target <= 100)',
            name='ck_user_criteria_defaults_dscr',
        ),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('user_id', name='uq_user_criteria_defaults_user_id'),
    )


def downgrade() -> None:
    op.drop_table('user_criteria_defaults')
