"""add site likes

Revision ID: f1a2b3c4d5e6
Revises: c74173712f0b
Create Date: 2026-12-03 20:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

# revision identifiers, used by Alembic.
revision: str = 'f1a2b3c4d5e6'
down_revision: Union[str, None] = 'c74173712f0b'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.create_table(
        'site_likes',
        sa.Column('id', sa.UUID(), nullable=False),
        sa.Column('voter_key', sa.String(length=64), nullable=False),
        sa.Column('fingerprint', sa.String(length=64), nullable=False),
        sa.Column('ip', sa.String(length=64), nullable=True),
        sa.Column('user_agent', sa.String(length=500), nullable=True),
        sa.Column('user_id', sa.UUID(), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('voter_key', name='uq_site_likes_voter'),
    )
    op.create_index('ix_site_likes_fingerprint', 'site_likes', ['fingerprint'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_site_likes_fingerprint', table_name='site_likes')
    op.drop_table('site_likes')
