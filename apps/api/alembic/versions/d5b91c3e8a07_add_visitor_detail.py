"""record visitor ip, user agent and human/bot verdict

Revision ID: d5b91c3e8a07
Revises: c3a8e1f70d42
Create Date: 2026-12-02 20:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd5b91c3e8a07'
down_revision: Union[str, None] = 'c3a8e1f70d42'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # The hash alone answered "how many", never "who" or "was it a person".
    # These columns keep the address and the verdict so an operator can audit
    # the counter instead of trusting it.
    op.add_column('page_views', sa.Column('ip', sa.String(length=64), nullable=True))
    op.add_column('page_views', sa.Column('user_agent', sa.Text(), nullable=True))
    op.add_column('page_views', sa.Column('is_bot', sa.Boolean(), nullable=False, server_default=sa.text('false')))
    op.add_column('page_views', sa.Column('bot_reason', sa.String(length=120), nullable=True))
    op.add_column('page_views', sa.Column('country', sa.String(length=8), nullable=True))
    op.create_index('ix_page_views_ip', 'page_views', ['ip'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_page_views_ip', table_name='page_views')
    op.drop_column('page_views', 'country')
    op.drop_column('page_views', 'bot_reason')
    op.drop_column('page_views', 'is_bot')
    op.drop_column('page_views', 'user_agent')
    op.drop_column('page_views', 'ip')
