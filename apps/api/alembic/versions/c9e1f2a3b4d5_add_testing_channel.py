"""add testing channel tables

One migration for the seven additive tables of the /testing channel. Purely
additive: no existing table is altered, so a rollback only drops what this
release created.

Revision ID: c9e1f2a3b4d5
Revises: b8d2e3f4a5c6
Create Date: 2026-12-08 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import JSONB, UUID

revision: str = 'c9e1f2a3b4d5'
down_revision: Union[str, None] = 'b8d2e3f4a5c6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'testing_tools',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('slug', sa.String(length=180), nullable=False),
        sa.Column('name', sa.String(length=160), nullable=False),
        sa.Column('vendor', sa.String(length=160), nullable=True),
        sa.Column('website_url', sa.Text(), nullable=False),
        sa.Column('repo_url', sa.Text(), nullable=True),
        sa.Column('project_id', UUID(as_uuid=True), nullable=True),
        sa.Column('logo_url', sa.Text(), nullable=True),
        sa.Column('category_key', sa.String(length=60), nullable=False),
        sa.Column('summary_zh', sa.String(length=300), nullable=False),
        sa.Column('summary_en', sa.String(length=300), nullable=True),
        sa.Column('description_md_zh', sa.Text(), nullable=False),
        sa.Column('description_md_en', sa.Text(), nullable=True),
        sa.Column('pricing_model', sa.String(length=30), nullable=False),
        sa.Column('price_note', sa.String(length=200), nullable=True),
        sa.Column('deployment', sa.String(length=30), nullable=False),
        sa.Column('features', JSONB(), nullable=False),
        sa.Column('pros', JSONB(), nullable=False),
        sa.Column('cons', JSONB(), nullable=False),
        sa.Column('best_for', JSONB(), nullable=False),
        sa.Column('not_for', JSONB(), nullable=False),
        sa.Column('editor_score', sa.Numeric(precision=4, scale=1), nullable=True),
        sa.Column('verdict', sa.String(length=30), nullable=False),
        sa.Column('tested_at', sa.Date(), nullable=True),
        sa.Column('last_verified_at', sa.Date(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('featured_rank', sa.Integer(), nullable=True),
        sa.Column('sponsor_label', sa.String(length=60), nullable=True),
        sa.Column('seo_title', sa.String(length=200), nullable=True),
        sa.Column('seo_description', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['project_id'], ['projects.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_testing_tools_status_category', 'testing_tools', ['status', 'category_key'])
    op.create_index('ix_testing_tools_featured', 'testing_tools', ['featured_rank'])

    op.create_table(
        'testing_reviews',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('slug', sa.String(length=180), nullable=False),
        sa.Column('tool_id', UUID(as_uuid=True), nullable=True),
        sa.Column('title', sa.String(length=300), nullable=False),
        sa.Column('dek', sa.String(length=500), nullable=True),
        sa.Column('body_md', sa.Text(), nullable=False),
        sa.Column('body_md_en', sa.Text(), nullable=True),
        sa.Column('verdict', sa.String(length=30), nullable=False),
        sa.Column('tested_at', sa.Date(), nullable=True),
        sa.Column('test_env', JSONB(), nullable=False),
        sa.Column('author', sa.String(length=120), nullable=False),
        sa.Column('cover_image_url', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('published_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('seo_title', sa.String(length=200), nullable=True),
        sa.Column('seo_description', sa.String(length=300), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['tool_id'], ['testing_tools.id'], ondelete='SET NULL'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('slug'),
    )
    op.create_index('ix_testing_reviews_status_published', 'testing_reviews', ['status', 'published_at'])

    op.create_table(
        'subscribers',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('email', sa.String(length=320), nullable=True),
        sa.Column('email_hash', sa.String(length=64), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('frequency', sa.String(length=20), nullable=False),
        sa.Column('interests', JSONB(), nullable=False),
        sa.Column('source', sa.String(length=80), nullable=True),
        sa.Column('utm_source', sa.String(length=120), nullable=True),
        sa.Column('utm_medium', sa.String(length=120), nullable=True),
        sa.Column('utm_campaign', sa.String(length=160), nullable=True),
        sa.Column('referrer', sa.Text(), nullable=True),
        sa.Column('consent_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('confirm_token_hash', sa.String(length=64), nullable=True),
        sa.Column('confirm_expires_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('manage_token_hash', sa.String(length=64), nullable=True),
        sa.Column('manage_token_version', sa.Integer(), nullable=False),
        sa.Column('confirmed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('unsubscribed_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('last_sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('bounce_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('email_hash', name='uq_subscribers_email_hash'),
        sa.UniqueConstraint('manage_token_hash'),
    )
    op.create_index('ix_subscribers_status_created', 'subscribers', ['status', 'created_at'])
    op.create_index('ix_subscribers_confirm_token_hash', 'subscribers', ['confirm_token_hash'])
    op.create_index('ix_subscribers_manage_token_hash', 'subscribers', ['manage_token_hash'])

    op.create_table(
        'subscriber_events',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('subscriber_id', UUID(as_uuid=True), nullable=False),
        sa.Column('event', sa.String(length=30), nullable=False),
        sa.Column('source', sa.String(length=80), nullable=True),
        sa.Column('payload', JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['subscriber_id'], ['subscribers.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_subscriber_events_subscriber_created', 'subscriber_events', ['subscriber_id', 'created_at'])
    op.create_index('ix_subscriber_events_event_created', 'subscriber_events', ['event', 'created_at'])

    op.create_table(
        'email_campaigns',
        sa.Column('id', UUID(as_uuid=True), nullable=False),
        sa.Column('subject', sa.String(length=300), nullable=False),
        sa.Column('preheader', sa.String(length=300), nullable=True),
        sa.Column('body_md', sa.Text(), nullable=False),
        sa.Column('segment', JSONB(), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('scheduled_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_by', UUID(as_uuid=True), nullable=True),
        sa.Column('total_recipients', sa.Integer(), nullable=False),
        sa.Column('sent_count', sa.Integer(), nullable=False),
        sa.Column('failed_count', sa.Integer(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['created_by'], ['admin_users.id']),
        sa.PrimaryKeyConstraint('id'),
    )

    op.create_table(
        'email_deliveries',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('campaign_id', UUID(as_uuid=True), nullable=False),
        sa.Column('subscriber_id', UUID(as_uuid=True), nullable=False),
        sa.Column('status', sa.String(length=20), nullable=False),
        sa.Column('error', sa.Text(), nullable=True),
        sa.Column('sent_at', sa.DateTime(timezone=True), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['campaign_id'], ['email_campaigns.id'], ondelete='CASCADE'),
        sa.ForeignKeyConstraint(['subscriber_id'], ['subscribers.id'], ondelete='CASCADE'),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('campaign_id', 'subscriber_id', name='uq_email_delivery_campaign_subscriber'),
    )
    op.create_index('ix_email_deliveries_campaign_status', 'email_deliveries', ['campaign_id', 'status'])

    op.create_table(
        'analytics_events',
        sa.Column('id', sa.BigInteger(), autoincrement=True, nullable=False),
        sa.Column('event_name', sa.String(length=40), nullable=False),
        sa.Column('path', sa.String(length=300), nullable=False),
        sa.Column('visitor_hash', sa.String(length=64), nullable=False),
        sa.Column('session_id', sa.String(length=64), nullable=True),
        sa.Column('referrer', sa.Text(), nullable=True),
        sa.Column('utm_source', sa.String(length=120), nullable=True),
        sa.Column('utm_medium', sa.String(length=120), nullable=True),
        sa.Column('utm_campaign', sa.String(length=160), nullable=True),
        sa.Column('utm_content', sa.String(length=160), nullable=True),
        sa.Column('utm_term', sa.String(length=160), nullable=True),
        sa.Column('payload', JSONB(), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_analytics_events_name_created', 'analytics_events', ['event_name', 'created_at'])
    op.create_index('ix_analytics_events_source_created', 'analytics_events', ['utm_source', 'created_at'])


def downgrade() -> None:
    op.drop_table('analytics_events')
    op.drop_table('email_deliveries')
    op.drop_table('email_campaigns')
    op.drop_table('subscriber_events')
    op.drop_table('subscribers')
    op.drop_table('testing_reviews')
    op.drop_table('testing_tools')
