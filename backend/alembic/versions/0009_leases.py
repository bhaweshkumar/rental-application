"""Add leases, lease_rent_changes (Phase 32, REQ-3201..3204).

Revision ID: 0009
Revises: 0008
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0009'
down_revision: Union[str, None] = '0008'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'leases',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('unit_id', sa.String(36), sa.ForeignKey('units.id'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('tenant_name', sa.String(200), nullable=False),
        sa.Column('tenant_email', sa.String(254), nullable=True),
        sa.Column('tenant_phone', sa.String(40), nullable=True),
        sa.Column('start_on', sa.Date(), nullable=False),
        sa.Column('end_on', sa.Date(), nullable=True),
        sa.Column('month_to_month', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('monthly_rent', sa.Float(), nullable=False),
        sa.Column('security_deposit', sa.Float(), server_default='0', nullable=False),
        sa.Column('status', sa.String(16), server_default='active', nullable=False),
        sa.Column('ended_on', sa.Date(), nullable=True),
        sa.Column('end_reason', sa.String(16), nullable=True),
        sa.Column('notes', sa.String(2000), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('active','ended')", name='ck_leases_status'),
        sa.CheckConstraint("(status = 'ended') = (ended_on IS NOT NULL)", name='ck_leases_ended'),
        sa.CheckConstraint("end_reason IS NULL OR end_reason IN ('completed','terminated')", name='ck_leases_end_reason'),
    )
    op.create_index('ix_leases_unit_id', 'leases', ['unit_id'])
    op.create_index('ix_leases_user_id', 'leases', ['user_id'])
    op.create_index('ux_leases_one_active', 'leases', ['unit_id'], unique=True,
                    sqlite_where=sa.text("status = 'active'"), postgresql_where=sa.text("status = 'active'"))

    op.create_table(
        'lease_rent_changes',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('lease_id', sa.String(36), sa.ForeignKey('leases.id'), nullable=False),
        sa.Column('old_rent', sa.Float(), nullable=False),
        sa.Column('new_rent', sa.Float(), nullable=False),
        sa.Column('changed_on', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_lease_rent_changes_lease_id', 'lease_rent_changes', ['lease_id'])


def downgrade() -> None:
    op.drop_table('lease_rent_changes')
    op.drop_table('leases')
