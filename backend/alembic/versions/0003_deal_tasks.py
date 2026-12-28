"""Add deal_tasks (Phase 26, REQ-2701).

Revision ID: 0003_deal_tasks
Revises: 0002
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0003_deal_tasks'
down_revision: Union[str, None] = '0002'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'deal_tasks',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('deal_id', sa.String(36), sa.ForeignKey('deals.id'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('title', sa.String(200), nullable=False),
        sa.Column('due_on', sa.Date(), nullable=True),
        sa.Column('status', sa.String(16), nullable=False, server_default='open'),
        sa.Column('snoozed_until', sa.DateTime(), nullable=True),
        sa.Column('completed_at', sa.DateTime(), nullable=True),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.CheckConstraint("status IN ('open','done')", name='ck_deal_tasks_status'),
        sa.CheckConstraint("(status = 'done') = (completed_at IS NOT NULL)", name='ck_deal_tasks_completed'),
    )
    op.create_index('ix_deal_tasks_deal_id', 'deal_tasks', ['deal_id'])
    op.create_index('ix_deal_tasks_user_status_due', 'deal_tasks', ['user_id', 'status', 'due_on'])


def downgrade() -> None:
    op.drop_index('ix_deal_tasks_user_status_due', table_name='deal_tasks')
    op.drop_index('ix_deal_tasks_deal_id', table_name='deal_tasks')
    op.drop_table('deal_tasks')
