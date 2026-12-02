"""add translation cache

Revision ID: 8a3d1c5e7b20
Revises: 7f2c9a1b4d30
Create Date: 2026-12-02 09:30:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '8a3d1c5e7b20'
down_revision: Union[str, None] = '7f2c9a1b4d30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # One row per distinct source sentence: collection runs repeat the same
    # README lines, and a cached hit costs no request.
    op.create_table(
        'translation_cache',
        sa.Column('id', sa.UUID(as_uuid=True), nullable=False),
        sa.Column('source_hash', sa.String(length=64), nullable=False),
        sa.Column('source_text', sa.Text(), nullable=False),
        sa.Column('target_text', sa.Text(), nullable=False),
        sa.Column('provider', sa.String(length=40), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index('ix_translation_cache_source_hash', 'translation_cache', ['source_hash'], unique=True)


def downgrade() -> None:
    op.drop_index('ix_translation_cache_source_hash', table_name='translation_cache')
    op.drop_table('translation_cache')
