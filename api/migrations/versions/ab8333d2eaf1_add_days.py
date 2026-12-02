"""add days

Revision ID: ab8333d2eaf1
Revises: 2579b12a4528
Create Date: 2026-12-02 20:17:59.908734
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = 'ab8333d2eaf1'
down_revision: str | Sequence[str] | None = '2579b12a4528'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'days',
        sa.Column('day', sa.Date(), nullable=False),
        sa.Column('questions', sa.Integer(), nullable=False),
        sa.Column('sessions', sa.Integer(), nullable=False),
        sa.Column('verdicts', postgresql.JSONB(), nullable=False),
        sa.Column('cost_usd', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.PrimaryKeyConstraint('day'),
    )


def downgrade() -> None:
    op.drop_table('days')
