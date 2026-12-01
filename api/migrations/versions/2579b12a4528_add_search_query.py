"""add search query

Revision ID: 2579b12a4528
Revises: 773e97addd6d
Create Date: 2026-12-01 10:08:17.438217
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '2579b12a4528'
down_revision: str | Sequence[str] | None = '773e97addd6d'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('questions', sa.Column('search_query', sa.Text(), nullable=True))


def downgrade() -> None:
    op.drop_column('questions', 'search_query')
