"""add copy_polished_at

Revision ID: a7c1d2e3f4b5
Revises: f1a2b3c4d5e6
Create Date: 2026-12-05 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa

revision: str = 'a7c1d2e3f4b5'
down_revision: Union[str, None] = 'f1a2b3c4d5e6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Marks a row whose Chinese copy came from the polish run, so a second run
    # skips it instead of paying the model to reword itself.
    op.add_column('projects', sa.Column('copy_polished_at', sa.DateTime(timezone=True), nullable=True))
    op.create_index('ix_projects_copy_polished_at', 'projects', ['copy_polished_at'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_projects_copy_polished_at', table_name='projects')
    op.drop_column('projects', 'copy_polished_at')
