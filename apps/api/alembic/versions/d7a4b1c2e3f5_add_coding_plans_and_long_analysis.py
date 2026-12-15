"""add coding_plans and project_analysis_long

Both tables were declared in the models but never got a migration: databases
built by `create_all` (production bootstrap) had them, while any database built
from Alembic alone was missing both and answered 500 on /api/v1/coding-plans and
on project deep analysis. Created only when absent, so the production database
that already carries them upgrades as a no-op.

Revision ID: d7a4b1c2e3f5
Revises: c9e1f2a3b4d5
Create Date: 2026-12-15 00:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = 'd7a4b1c2e3f5'
down_revision: Union[str, None] = 'c9e1f2a3b4d5'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def _tables() -> set[str]:
    return set(sa.inspect(op.get_bind()).get_table_names())


def upgrade() -> None:
    existing = _tables()

    if 'project_analysis_long' not in existing:
        op.create_table(
            'project_analysis_long',
            sa.Column('id', UUID(as_uuid=True), nullable=False),
            sa.Column('project_id', UUID(as_uuid=True), nullable=False),
            sa.Column('positioning', sa.Text(), nullable=True),
            sa.Column('problem_solved', sa.Text(), nullable=True),
            sa.Column('how_it_works', sa.Text(), nullable=True),
            sa.Column('key_features', JSONB(), nullable=False),
            sa.Column('use_cases', JSONB(), nullable=False),
            sa.Column('target_users', JSONB(), nullable=False),
            sa.Column('strengths', JSONB(), nullable=False),
            sa.Column('limitations', JSONB(), nullable=False),
            sa.Column('adoption_notes', JSONB(), nullable=False),
            sa.Column('getting_started', sa.Text(), nullable=True),
            sa.Column('model_provider', sa.String(length=80), nullable=False),
            sa.Column('model_name', sa.String(length=120), nullable=False),
            sa.Column('prompt_version', sa.String(length=50), nullable=False),
            sa.Column('generated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.ForeignKeyConstraint(['project_id'], ['projects.id']),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('project_id'),
        )

    if 'coding_plans' not in existing:
        op.create_table(
            'coding_plans',
            sa.Column('id', UUID(as_uuid=True), nullable=False),
            sa.Column('vendor_id', sa.String(length=80), nullable=False),
            sa.Column('vendor_name', sa.String(length=160), nullable=False),
            sa.Column('plan_key', sa.String(length=160), nullable=False),
            sa.Column('plan_name', sa.String(length=160), nullable=False),
            sa.Column('region', sa.String(length=20), nullable=False),
            sa.Column('category', sa.String(length=120), nullable=True),
            sa.Column('price_usd', sa.Numeric(precision=12, scale=2), nullable=False),
            sa.Column('price_original', sa.String(length=80), nullable=True),
            sa.Column('billing', sa.String(length=40), nullable=True),
            sa.Column('included', sa.Text(), nullable=True),
            sa.Column('limits', sa.Text(), nullable=True),
            sa.Column('overage', sa.Text(), nullable=True),
            sa.Column('reset', sa.String(length=120), nullable=True),
            sa.Column('notes', sa.Text(), nullable=True),
            sa.Column('free_tier', sa.Boolean(), nullable=False),
            sa.Column('source_url', sa.Text(), nullable=True),
            sa.Column('vendor_domain', sa.String(length=160), nullable=True),
            sa.Column('verified_at', sa.Date(), nullable=True),
            sa.Column('observed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
            sa.PrimaryKeyConstraint('id'),
            sa.UniqueConstraint('vendor_id', 'plan_key', name='uq_coding_plans_vendor_plan'),
        )
        op.create_index('ix_coding_plans_price', 'coding_plans', ['price_usd'])


def downgrade() -> None:
    existing = _tables()
    if 'coding_plans' in existing:
        op.drop_index('ix_coding_plans_price', table_name='coding_plans')
        op.drop_table('coding_plans')
    if 'project_analysis_long' in existing:
        op.drop_table('project_analysis_long')
