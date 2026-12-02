"""add knowledge

Revision ID: d617de51d84e
Revises: ab8333d2eaf1
Create Date: 2026-12-02 21:24:54.439043
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = 'd617de51d84e'
down_revision: str | Sequence[str] | None = 'ab8333d2eaf1'
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        'topics',
        sa.Column('key', sa.Text(), nullable=False),
        sa.Column('title', sa.Text(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.PrimaryKeyConstraint('key'),
    )
    op.create_table(
        'sections',
        sa.Column('id', sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column('topic', sa.Text(), nullable=False),
        sa.Column('heading', sa.Text(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('updated_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.ForeignKeyConstraint(['topic'], ['topics.key']),
        sa.PrimaryKeyConstraint('id'),
        sa.UniqueConstraint('topic', 'heading'),
    )
    op.create_table(
        'section_versions',
        sa.Column('id', sa.Integer(), sa.Identity(always=True), nullable=False),
        sa.Column('section_id', sa.Integer(), nullable=False),
        sa.Column('topic', sa.Text(), nullable=False),
        sa.Column('heading', sa.Text(), nullable=False),
        sa.Column('text', sa.Text(), nullable=False),
        sa.Column('deleted', sa.Boolean(), nullable=False),
        sa.Column('saved_at', sa.DateTime(timezone=True), server_default=sa.text('now()'), nullable=False),
        sa.PrimaryKeyConstraint('id'),
    )
    op.create_index(op.f('ix_section_versions_section_id'), 'section_versions', ['section_id'])


def downgrade() -> None:
    op.drop_index(op.f('ix_section_versions_section_id'), table_name='section_versions')
    op.drop_table('section_versions')
    op.drop_table('sections')
    op.drop_table('topics')
