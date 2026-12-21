"""add page hotspots

Revision ID: 7b3e5f1c2d48
Revises: 4d2b7c9e1a35
Create Date: 2026-12-21 04:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '7b3e5f1c2d48'
down_revision: Union[str, Sequence[str], None] = '4d2b7c9e1a35'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add where track labels and exercise numbers are on each page (importers.hotspots)."""
    op.add_column('pages', sa.Column('track_marks', sa.JSON(), nullable=True))
    op.add_column('pages', sa.Column('exercise_marks', sa.JSON(), nullable=True))


def downgrade() -> None:
    """Remove the page hotspots."""
    op.drop_column('pages', 'exercise_marks')
    op.drop_column('pages', 'track_marks')
