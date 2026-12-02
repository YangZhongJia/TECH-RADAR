"""add english copy for intelligence items

Revision ID: c3a8e1f70d42
Revises: b7f2a4d91c30
Create Date: 2026-12-02 19:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3a8e1f70d42'
down_revision: Union[str, None] = 'b7f2a4d91c30'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Daily-briefing cards are written at collection time. Without an English
    # column the English page showed Chinese bodies under English headings.
    op.add_column('intelligence_items', sa.Column('title_en', sa.String(length=300), nullable=True))
    op.add_column('intelligence_items', sa.Column('summary_en', sa.Text(), nullable=True))
    op.add_column('intelligence_items', sa.Column('body_md_en', sa.Text(), nullable=True))
    op.add_column('daily_reports', sa.Column('title_en', sa.String(length=255), nullable=True))
    op.add_column('daily_reports', sa.Column('intro_en', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('daily_reports', 'intro_en')
    op.drop_column('daily_reports', 'title_en')
    op.drop_column('intelligence_items', 'body_md_en')
    op.drop_column('intelligence_items', 'summary_en')
    op.drop_column('intelligence_items', 'title_en')
