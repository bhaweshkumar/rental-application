"""Add deal_actuals and deal_actual_months (Phase 24, NFR-2501).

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

LINES = (
    "rent_cents", "other_income_cents", "property_taxes_cents", "insurance_cents", "hoa_cents",
    "property_management_cents", "maintenance_cents", "utilities_cents", "other_expenses_cents",
    "debt_service_cents",
)


def upgrade() -> None:
    op.create_table(
        'deal_actuals',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('deal_id', sa.String(), nullable=False),
        sa.Column('baseline_snapshot_id', sa.String(), nullable=False),
        sa.Column('revision', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['deal_id'], ['deals.id']),
        sa.ForeignKeyConstraint(['baseline_snapshot_id'], ['analysis_snapshots.id']),
        sa.ForeignKeyConstraint(
            ['deal_id', 'baseline_snapshot_id'],
            ['analysis_snapshots.deal_id', 'analysis_snapshots.id'],
            name='fk_deal_actuals_baseline_snapshot',
        ),
        sa.UniqueConstraint('deal_id', name='uq_deal_actuals_deal_id'),
        sa.CheckConstraint('revision >= 1', name='ck_deal_actuals_revision'),
    )
    op.create_table(
        'deal_actual_months',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('deal_id', sa.String(), nullable=False),
        sa.Column('period', sa.String(length=7), nullable=False),
        *(sa.Column(c, sa.Integer(), nullable=True) for c in LINES),
        sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.ForeignKeyConstraint(['deal_id'], ['deals.id']),
        sa.UniqueConstraint('deal_id', 'period', name='uq_deal_actual_months_deal_id_period'),
        *(
            sa.CheckConstraint(f'{c} IS NULL OR ({c} >= 0 AND {c} <= 9999999999)', name=f'ck_deal_actual_months_{c}')
            for c in LINES
        ),
    )
    op.create_index('ix_deal_actual_months_deal_id', 'deal_actual_months', ['deal_id'])


def downgrade() -> None:
    op.drop_index('ix_deal_actual_months_deal_id', table_name='deal_actual_months')
    op.drop_table('deal_actual_months')
    op.drop_table('deal_actuals')
