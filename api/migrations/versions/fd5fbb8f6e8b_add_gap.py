"""add gap

Revision ID: fd5fbb8f6e8b
Revises: d617de51d84e
Create Date: 2026-12-02 21:57:17.711719
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'fd5fbb8f6e8b'
down_revision: str | Sequence[str] | None = 'd617de51d84e'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column('questions', sa.Column('gap', sa.Text(), nullable=True))
    op.execute("UPDATE questions SET gap = 'open' WHERE verdict = 'no_sections'")


def downgrade() -> None:
    op.drop_column('questions', 'gap')
