"""Add properties, units, listings, listing_rent_changes (Phase 31, REQ-3101..3105).

Revision ID: 0008
Revises: 0007
Create Date: 2026-12-28
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = '0008'
down_revision: Union[str, None] = '0007'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'properties',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('deal_id', sa.String(36), sa.ForeignKey('deals.id'), nullable=True),
        sa.Column('name', sa.String(200), nullable=False),
        sa.Column('address', sa.String(500), nullable=False),
        sa.Column('property_type', sa.String(100), nullable=True),
        sa.Column('notes', sa.String(2000), nullable=True),
        sa.Column('archived', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ux_properties_deal_id', 'properties', ['deal_id'], unique=True,
                    sqlite_where=sa.text('deal_id IS NOT NULL'), postgresql_where=sa.text('deal_id IS NOT NULL'))
    op.create_index('ix_properties_user_archived', 'properties', ['user_id', 'archived'])

    op.create_table(
        'units',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('property_id', sa.String(36), sa.ForeignKey('properties.id'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('label', sa.String(60), nullable=False),
        sa.Column('beds', sa.Integer(), nullable=True),
        sa.Column('baths', sa.Float(), nullable=True),
        sa.Column('sq_ft', sa.Integer(), nullable=True),
        sa.Column('status', sa.String(16), server_default='vacant', nullable=False),
        sa.Column('target_rent', sa.Float(), nullable=True),
        sa.Column('notes', sa.String(2000), nullable=True),
        sa.Column('archived', sa.Boolean(), server_default=sa.false(), nullable=False),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('vacant','listed','leased','offline')", name='ck_units_status'),
    )
    op.create_index('ix_units_property_id', 'units', ['property_id'])
    op.create_index('ix_units_user_id', 'units', ['user_id'])
    op.create_index('ux_units_property_label', 'units', ['property_id', sa.text('lower(label)')], unique=True,
                    sqlite_where=sa.text('archived = 0'), postgresql_where=sa.text('archived = false'))

    op.create_table(
        'listings',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('unit_id', sa.String(36), sa.ForeignKey('units.id'), nullable=False),
        sa.Column('user_id', sa.String(36), sa.ForeignKey('users.id'), nullable=False),
        sa.Column('asking_rent', sa.Float(), nullable=False),
        sa.Column('available_on', sa.Date(), nullable=False),
        sa.Column('channels', sa.JSON(), server_default='[]', nullable=False),
        sa.Column('description', sa.String(4000), nullable=True),
        sa.Column('status', sa.String(16), server_default='active', nullable=False),
        sa.Column('started_on', sa.Date(), nullable=False),
        sa.Column('ended_on', sa.Date(), nullable=True),
        sa.Column('end_reason', sa.String(16), nullable=True),
        sa.Column('created_at', sa.DateTime(), server_default=sa.func.now(), nullable=False),
        sa.Column('updated_at', sa.DateTime(), nullable=True),
        sa.PrimaryKeyConstraint('id'),
        sa.CheckConstraint("status IN ('active','ended')", name='ck_listings_status'),
        sa.CheckConstraint("(status = 'ended') = (ended_on IS NOT NULL)", name='ck_listings_ended'),
        sa.CheckConstraint("end_reason IS NULL OR end_reason IN ('rented','withdrawn','expired')", name='ck_listings_end_reason'),
    )
    op.create_index('ix_listings_unit_id', 'listings', ['unit_id'])
    op.create_index('ix_listings_user_id', 'listings', ['user_id'])
    op.create_index('ux_listings_one_active', 'listings', ['unit_id'], unique=True,
                    sqlite_where=sa.text("status = 'active'"), postgresql_where=sa.text("status = 'active'"))

    op.create_table(
        'listing_rent_changes',
        sa.Column('id', sa.String(36), nullable=False),
        sa.Column('listing_id', sa.String(36), sa.ForeignKey('listings.id'), nullable=False),
        sa.Column('asking_rent', sa.Float(), nullable=False),
        sa.Column('changed_on', sa.Date(), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_listing_rent_changes_listing_id', 'listing_rent_changes', ['listing_id'])


def downgrade() -> None:
    op.drop_table('listing_rent_changes')
    op.drop_table('listings')
    op.drop_table('units')
    op.drop_table('properties')
