"""Add attachments, inspection_checklists and inspection_items (Phase 29).

Revision ID: 0006
Revises: 0003_deal_tasks
Create Date: 2026-12-28

Files on disk are never touched by a downgrade; remove the attachments folder by hand.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0006'
down_revision: Union[str, None] = '0003_deal_tasks'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'attachments',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('deal_id', sa.String(36), sa.ForeignKey('deals.id', ondelete='CASCADE'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('original_name', sa.String(120), nullable=False),
        sa.Column('content_type', sa.String(50), nullable=False),
        sa.Column('kind', sa.String(10), nullable=False),
        sa.Column('size_bytes', sa.Integer(), nullable=False),
        sa.Column('caption', sa.String(250), nullable=True),
        sa.Column('alt_text', sa.String(250), nullable=True),
        sa.Column('orientation', sa.SmallInteger(), nullable=True),
        sa.Column('metadata_stripped', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.CheckConstraint("content_type IN ('image/jpeg','image/png','application/pdf')", name='ck_attachments_content_type'),
        sa.CheckConstraint("kind IN ('photo','document')", name='ck_attachments_kind'),
        sa.CheckConstraint('size_bytes > 0', name='ck_attachments_size'),
        sa.CheckConstraint('orientation IS NULL OR (orientation >= 1 AND orientation <= 8)', name='ck_attachments_orientation'),
    )
    op.create_index('ix_attachments_deal_id', 'attachments', ['deal_id', 'created_at'])
    op.create_table(
        'inspection_checklists',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('deal_id', sa.String(36), sa.ForeignKey('deals.id', ondelete='CASCADE'), nullable=False, unique=True),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('template_version', sa.String(20), nullable=False),
        sa.Column('created_at', sa.DateTime(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
    )
    op.create_table(
        'inspection_items',
        sa.Column('id', sa.String(36), primary_key=True),
        sa.Column('checklist_id', sa.String(36), sa.ForeignKey('inspection_checklists.id', ondelete='CASCADE'), nullable=False),
        sa.Column('group_name', sa.String(40), nullable=False),
        sa.Column('label', sa.String(200), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('state', sa.String(10), nullable=False, server_default='unknown'),
        sa.Column('note', sa.String(1000), nullable=True),
        sa.Column('attachment_ids', sa.JSON(), nullable=False, server_default='[]'),
        sa.Column('is_custom', sa.Boolean(), nullable=False, server_default=sa.false()),
        sa.CheckConstraint("state IN ('pass','fail','unknown')", name='ck_inspection_items_state'),
    )
    op.create_index('ix_inspection_items_checklist_id', 'inspection_items', ['checklist_id', 'position'])


def downgrade() -> None:
    op.drop_index('ix_inspection_items_checklist_id', table_name='inspection_items')
    op.drop_table('inspection_items')
    op.drop_table('inspection_checklists')
    op.drop_index('ix_attachments_deal_id', table_name='attachments')
    op.drop_table('attachments')
