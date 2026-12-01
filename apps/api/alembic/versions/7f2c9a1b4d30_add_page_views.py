"""add page views

Revision ID: 7f2c9a1b4d30
Revises: 630dbd214db1
Create Date: 2026-12-01 17:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7f2c9a1b4d30'
down_revision: Union[str, None] = '630dbd214db1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # One row per (day, path, visitor): distinct visitors per day is a count of
    # rows, and the unique constraint keeps a refresh from double-counting.
    op.create_table(
        'page_views',
        sa.Column('id', sa.UUID(as_uuid=True), nullable=False),
        sa.Column('view_date', sa.Date(), nullable=False),
        sa.Column('path', sa.String(length=300), nullable=False),
        sa.Column('visitor_hash', sa.String(length=64), nullable=False),
        sa.Column('hits', sa.Integer(), nullable=False),
        sa.Column('first_seen_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('last_seen_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('view_date', 'path', 'visitor_hash', name='uq_page_views_visitor'),
    )
    op.create_index('ix_page_views_day_path', 'page_views', ['view_date', 'path'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_page_views_day_path', table_name='page_views')
    op.drop_table('page_views')
