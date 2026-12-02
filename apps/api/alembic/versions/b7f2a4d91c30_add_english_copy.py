"""add english copy columns

Revision ID: b7f2a4d91c30
Revises: 9c5e2f8a1d34
Create Date: 2026-12-02 18:05:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b7f2a4d91c30'
down_revision: Union[str, None] = '9c5e2f8a1d34'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Each language column holds one language only. The zh columns used to be the
    # single copy for every reader, so an English visitor got Chinese text; these
    # columns let the API answer in the language that was asked for.
    for table in ('projects', 'agents', 'models'):
        op.add_column(table, sa.Column('description_en', sa.Text(), nullable=True))
        op.add_column(table, sa.Column('one_liner_en', sa.String(length=200), nullable=True))


def downgrade() -> None:
    for table in ('projects', 'agents', 'models'):
        op.drop_column(table, 'one_liner_en')
        op.drop_column(table, 'description_en')
