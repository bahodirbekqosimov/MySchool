"""add resources

Revision ID: c3d4e5f60718
Revises: b2c3d4e5f607
Create Date: 2026-12-28 04:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'c3d4e5f60718'
down_revision: Union[str, Sequence[str], None] = 'b2c3d4e5f607'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the resources table (PDF worksheets and teacher's notes of a book)."""
    op.create_table(
        'resources',
        sa.Column('id', sa.Integer(), primary_key=True),
        sa.Column('book_id', sa.String(length=40), sa.ForeignKey('books.id', ondelete='CASCADE'), nullable=False),
        sa.Column('kind', sa.String(length=20), nullable=False),
        sa.Column('title', sa.String(length=200), nullable=False),
        sa.Column('first_unit', sa.Integer(), nullable=True),
        sa.Column('last_unit', sa.Integer(), nullable=True),
        sa.Column('pages_count', sa.Integer(), nullable=False),
        sa.Column('position', sa.Integer(), nullable=False),
        sa.Column('file_path', sa.String(length=255), nullable=False),
    )
    op.create_index(op.f('ix_resources_book_id'), 'resources', ['book_id'], unique=False)


def downgrade() -> None:
    """Remove the resources table."""
    op.drop_index(op.f('ix_resources_book_id'), table_name='resources')
    op.drop_table('resources')
