"""add unit page range

Revision ID: 4d2b7c9e1a35
Revises: 163642f9e1b6
Create Date: 2026-12-21 03:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '4d2b7c9e1a35'
down_revision: Union[str, Sequence[str], None] = '163642f9e1b6'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the printed first and last page of each unit (filled by importers.unit_pages)."""
    op.add_column('units', sa.Column('first_page', sa.Integer(), nullable=True))
    op.add_column('units', sa.Column('last_page', sa.Integer(), nullable=True))


def downgrade() -> None:
    """Remove the unit page range."""
    op.drop_column('units', 'last_page')
    op.drop_column('units', 'first_page')
