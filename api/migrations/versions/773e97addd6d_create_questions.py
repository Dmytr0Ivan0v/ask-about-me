"""create questions

Revision ID: 773e97addd6d
Revises: 
Create Date: 2026-12-01 09:11:57.047694
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = '773e97addd6d'
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'questions',
        sa.Column('id', sa.BigInteger(), sa.Identity(always=True), nullable=False),
        sa.Column('asked_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.Column('session', sa.Text(), nullable=False),
        sa.Column('lang', sa.Text(), nullable=False),
        sa.Column('question', sa.Text(), nullable=False),
        sa.Column('answer', sa.Text(), nullable=False),
        sa.Column('top_score', sa.REAL(), nullable=True),
        sa.Column('verdict', sa.Text(), nullable=False),
        sa.Column('input_tokens', sa.Integer(), nullable=False),
        sa.Column('output_tokens', sa.Integer(), nullable=False),
        sa.Column('cost_usd', sa.Numeric(precision=10, scale=6), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_questions_asked_at'), 'questions', ['asked_at'])


def downgrade() -> None:
    op.drop_index(op.f('ix_questions_asked_at'), table_name='questions')
    op.drop_table('questions')
