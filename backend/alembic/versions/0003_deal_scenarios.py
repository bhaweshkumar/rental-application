"""Add deal_scenarios (Phase 28, REQ-2903).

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
        'deal_scenarios',
        sa.Column('id', sa.String(), nullable=False),
        sa.Column('deal_id', sa.String(), nullable=False),
        sa.Column('user_id', sa.String(), nullable=False),
        sa.Column('name', sa.String(length=60), nullable=False),
        sa.Column('overrides', sa.JSON(), server_default='{}', nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(['deal_id'], ['deals.id']),
        sa.ForeignKeyConstraint(['user_id'], ['users.id']),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_deal_scenarios_deal_id', 'deal_scenarios', ['deal_id'])
    op.create_index('ix_deal_scenarios_user_id', 'deal_scenarios', ['user_id'])
    op.create_index('ux_deal_scenarios_deal_name', 'deal_scenarios', ['deal_id', sa.text('lower(name)')], unique=True)


def downgrade() -> None:
    op.drop_index('ux_deal_scenarios_deal_name', table_name='deal_scenarios')
    op.drop_index('ix_deal_scenarios_user_id', table_name='deal_scenarios')
    op.drop_index('ix_deal_scenarios_deal_id', table_name='deal_scenarios')
    op.drop_table('deal_scenarios')
