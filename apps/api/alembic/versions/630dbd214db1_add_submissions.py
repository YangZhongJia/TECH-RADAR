"""add submissions

Revision ID: 630dbd214db1
Revises: e0dcf2cf09b1
Create Date: 2026-12-01 16:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '630dbd214db1'
down_revision: Union[str, None] = 'e0dcf2cf09b1'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Visitor-suggested repositories. Separate from `projects` so nothing a
    # visitor submits can reach a public list before an operator triages it.
    op.create_table(
        'submissions',
        sa.Column('id', sa.UUID(as_uuid=True), nullable=False),
        sa.Column('repo_url', sa.String(length=300), nullable=False),
        sa.Column('repo_full_name', sa.String(length=255), nullable=False),
        sa.Column('reason', sa.Text(), nullable=True),
        sa.Column('status', sa.String(length=30), nullable=False),
        sa.Column('submitter_ip', sa.String(length=64), nullable=True),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )


def downgrade() -> None:
    op.drop_table('submissions')
