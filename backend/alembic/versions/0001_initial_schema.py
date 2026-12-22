"""Initial schema (squashed from the five pre-Vue revisions).

Revision ID: 0001
Revises:
Create Date: 2026-12-21

Generated from the SQLModel models with the legacy import tables removed.
"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
import sqlmodel
from sqlalchemy import inspect


# revision identifiers, used by Alembic.
revision: str = '0001'
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    existing_tables = set(inspect(op.get_bind()).get_table_names())
    unversioned_tables = existing_tables - {"alembic_version"}
    if unversioned_tables:
        # Alembic creates an empty version table before invoking the first
        # migration. Remove that bookkeeping artifact so a rejected upgrade
        # leaves an unverified create_all database unchanged.
        if "alembic_version" in existing_tables:
            op.drop_table("alembic_version")
        raise RuntimeError(
            "Refusing to initialize an unversioned database containing existing "
            "tables. Recovery guidance: make a backup, verify the schema and data "
            "against the migration history, then follow the documented manual "
            "reconciliation process; do not stamp or overwrite this database."
        )
    op.create_table('users',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('email', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
    sa.Column('display_name', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('is_active', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_users_email'), ['email'], unique=True)
        batch_op.create_index(batch_op.f('ix_users_id'), ['id'], unique=False)

    op.create_table('auth_providers',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('user_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('provider', sa.Enum('password', 'google', 'microsoft', name='providertype'), nullable=False),
    sa.Column('provider_user_id', sqlmodel.sql.sqltypes.AutoString(length=255), nullable=False),
    sa.Column('hashed_credential', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('failed_attempts', sa.Integer(), nullable=False),
    sa.Column('locked_until', sa.DateTime(), nullable=True),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('auth_providers', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_auth_providers_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_auth_providers_provider'), ['provider'], unique=False)
        batch_op.create_index(batch_op.f('ix_auth_providers_provider_user_id'), ['provider_user_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_auth_providers_user_id'), ['user_id'], unique=False)

    op.create_table('deals',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('user_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('address', sqlmodel.sql.sqltypes.AutoString(length=500), nullable=True),
    sa.Column('asset_type', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=True),
    sa.Column('status', sa.Enum('analysis', 'under_contract', 'closed', 'rejected', 'deleted', name='dealstatus'), nullable=False),
    sa.Column('deal_data', sa.JSON(), nullable=True),
    sa.Column('revision', sa.Integer(), nullable=False, server_default='1'),
    sa.Column('archived', sa.Boolean(), nullable=False, server_default='0'),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.Column('updated_at', sa.DateTime(), nullable=True),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('deals', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_deals_archived'), ['archived'], unique=False)
        batch_op.create_index(batch_op.f('ix_deals_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_deals_status'), ['status'], unique=False)
        batch_op.create_index(batch_op.f('ix_deals_user_id'), ['user_id'], unique=False)

    op.create_table('refresh_tokens',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('user_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('token_hash', sqlmodel.sql.sqltypes.AutoString(length=128), nullable=False),
    sa.Column('expires_at', sa.DateTime(), nullable=False),
    sa.Column('revoked', sa.Boolean(), nullable=False),
    sa.Column('created_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_refresh_tokens_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_refresh_tokens_revoked'), ['revoked'], unique=False)
        batch_op.create_index(batch_op.f('ix_refresh_tokens_token_hash'), ['token_hash'], unique=False)
        batch_op.create_index(batch_op.f('ix_refresh_tokens_user_id'), ['user_id'], unique=False)

    op.create_table('activity_events',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('deal_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('event_type', sa.String(length=32), nullable=False),
    sa.Column('source_record_id', sqlmodel.sql.sqltypes.AutoString(length=36), nullable=True),
    sa.Column('old_status', sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True),
    sa.Column('new_status', sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True),
    sa.Column('expected_revision', sa.Integer(), nullable=True),
    sa.CheckConstraint("event_type IN ('analysis_saved', 'decision_recorded', 'status_changed')", name='ck_activity_events_event_type'),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('deal_id', 'event_type', 'source_record_id', name='uq_activity_events_source')
    )
    with op.batch_alter_table('activity_events', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_activity_events_deal_id'), ['deal_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_activity_events_event_type'), ['event_type'], unique=False)

    op.create_table('analysis_snapshots',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('deal_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('assessment_revision', sa.Integer(), nullable=False),
    sa.Column('created_at', sa.DateTime(timezone=True), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ),
    sa.PrimaryKeyConstraint('id'),
    sa.UniqueConstraint('deal_id', 'assessment_revision', 'id', name='uq_analysis_snapshots_revision_operation'),
    sa.UniqueConstraint('deal_id', 'id', name='uq_analysis_snapshots_deal_id_id')
    )
    with op.batch_alter_table('analysis_snapshots', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_analysis_snapshots_deal_id'), ['deal_id'], unique=False)

    op.create_table('reports',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('user_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('deal_id', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('report_type', sqlmodel.sql.sqltypes.AutoString(length=100), nullable=False),
    sa.Column('payload', sa.JSON(), nullable=True),
    sa.Column('generated_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('reports', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_reports_deal_id'), ['deal_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_reports_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_reports_user_id'), ['user_id'], unique=False)

    op.create_table('wizard_create_operations',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(length=36), nullable=False),
    sa.Column('user_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('deal_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('kind', sqlmodel.sql.sqltypes.AutoString(length=16), nullable=False),
    sa.Column('request', sa.JSON(), nullable=False),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ),
    sa.ForeignKeyConstraint(['user_id'], ['users.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    op.create_table('deal_verdicts',
    sa.Column('id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('deal_id', sqlmodel.sql.sqltypes.AutoString(), nullable=False),
    sa.Column('verdict_status', sqlmodel.sql.sqltypes.AutoString(length=20), nullable=False),
    sa.Column('monthly_cash_flow', sa.Float(), nullable=True),
    sa.Column('dscr', sa.Float(), nullable=True),
    sa.Column('cap_rate', sa.Float(), nullable=True),
    sa.Column('cash_on_cash_return', sa.Float(), nullable=True),
    sa.Column('total_cash_required', sa.Float(), nullable=True),
    sa.Column('noi', sa.Float(), nullable=True),
    sa.Column('decision_type', sqlmodel.sql.sqltypes.AutoString(length=30), nullable=True),
    sa.Column('assessment_revision', sa.Integer(), nullable=False, server_default='1'),
    sa.Column('snapshot_payload', sa.JSON(), nullable=True),
    sa.Column('missing_fields', sa.JSON(), nullable=True, server_default='[]'),
    sa.Column('outdated', sa.Boolean(), nullable=False, server_default='0'),
    sa.Column('analysis_snapshot_id', sqlmodel.sql.sqltypes.AutoString(), nullable=True),
    sa.Column('computed_at', sa.DateTime(), nullable=False),
    sa.ForeignKeyConstraint(['analysis_snapshot_id'], ['analysis_snapshots.id'], name='fk_deal_verdicts_analysis_snapshot_id_analysis_snapshots'),
    sa.ForeignKeyConstraint(['deal_id'], ['deals.id'], ),
    sa.PrimaryKeyConstraint('id')
    )
    with op.batch_alter_table('deal_verdicts', schema=None) as batch_op:
        batch_op.create_index(batch_op.f('ix_deal_verdicts_analysis_snapshot_id'), ['analysis_snapshot_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_deal_verdicts_deal_id'), ['deal_id'], unique=False)
        batch_op.create_index(batch_op.f('ix_deal_verdicts_id'), ['id'], unique=False)
        batch_op.create_index(batch_op.f('ix_deal_verdicts_outdated'), ['outdated'], unique=False)



def downgrade() -> None:
    """Downgrade schema."""
    with op.batch_alter_table('deal_verdicts', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_deal_verdicts_outdated'))
        batch_op.drop_index(batch_op.f('ix_deal_verdicts_id'))
        batch_op.drop_index(batch_op.f('ix_deal_verdicts_deal_id'))
        batch_op.drop_index(batch_op.f('ix_deal_verdicts_analysis_snapshot_id'))

    op.drop_table('deal_verdicts')
    op.drop_table('wizard_create_operations')
    with op.batch_alter_table('reports', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_reports_user_id'))
        batch_op.drop_index(batch_op.f('ix_reports_id'))
        batch_op.drop_index(batch_op.f('ix_reports_deal_id'))

    op.drop_table('reports')
    with op.batch_alter_table('analysis_snapshots', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_analysis_snapshots_deal_id'))

    op.drop_table('analysis_snapshots')
    with op.batch_alter_table('activity_events', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_activity_events_event_type'))
        batch_op.drop_index(batch_op.f('ix_activity_events_deal_id'))

    op.drop_table('activity_events')
    with op.batch_alter_table('refresh_tokens', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_user_id'))
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_token_hash'))
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_revoked'))
        batch_op.drop_index(batch_op.f('ix_refresh_tokens_id'))

    op.drop_table('refresh_tokens')
    with op.batch_alter_table('deals', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_deals_user_id'))
        batch_op.drop_index(batch_op.f('ix_deals_status'))
        batch_op.drop_index(batch_op.f('ix_deals_id'))
        batch_op.drop_index(batch_op.f('ix_deals_archived'))

    op.drop_table('deals')
    with op.batch_alter_table('auth_providers', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_auth_providers_user_id'))
        batch_op.drop_index(batch_op.f('ix_auth_providers_provider_user_id'))
        batch_op.drop_index(batch_op.f('ix_auth_providers_provider'))
        batch_op.drop_index(batch_op.f('ix_auth_providers_id'))

    op.drop_table('auth_providers')
    with op.batch_alter_table('users', schema=None) as batch_op:
        batch_op.drop_index(batch_op.f('ix_users_id'))
        batch_op.drop_index(batch_op.f('ix_users_email'))

    op.drop_table('users')
