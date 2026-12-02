"""add model prices

Revision ID: 9c5e2f8a1d34
Revises: 8a3d1c5e7b20
Create Date: 2026-12-02 14:10:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c5e2f8a1d34'
down_revision: Union[str, None] = '8a3d1c5e7b20'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # USD per million tokens. One row per (model, provider): the same model sold
    # through several channels is the comparison the board exists to show.
    op.create_table(
        'model_prices',
        sa.Column('id', sa.UUID(as_uuid=True), nullable=False),
        sa.Column('model_key', sa.String(length=255), nullable=False),
        sa.Column('display_name', sa.String(length=255), nullable=False),
        sa.Column('provider', sa.String(length=80), nullable=False),
        sa.Column('input_cost_per_million', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('output_cost_per_million', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('blended_cost_per_million', sa.Numeric(precision=12, scale=4), nullable=False),
        sa.Column('context_window', sa.Integer(), nullable=True),
        sa.Column('max_output_tokens', sa.Integer(), nullable=True),
        sa.Column('supports_function_calling', sa.Boolean(), nullable=True),
        sa.Column('supports_vision', sa.Boolean(), nullable=True),
        sa.Column('source', sa.Text(), nullable=True),
        sa.Column('observed_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('created_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('model_key', 'provider', name='uq_model_prices_key_provider'),
    )
    op.create_index('ix_model_prices_input_cost', 'model_prices', ['input_cost_per_million'], unique=False)


def downgrade() -> None:
    op.drop_index('ix_model_prices_input_cost', table_name='model_prices')
    op.drop_table('model_prices')
