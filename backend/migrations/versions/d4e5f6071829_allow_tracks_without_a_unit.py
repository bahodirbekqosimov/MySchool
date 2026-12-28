"""allow tracks without a unit

Revision ID: d4e5f6071829
Revises: c3d4e5f60718
Create Date: 2026-12-28 11:40:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'd4e5f6071829'
down_revision: Union[str, Sequence[str], None] = 'c3d4e5f60718'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """The reading books have audio but no units, so a track may have no unit."""
    op.alter_column('tracks', 'unit_id', existing_type=sa.Integer(), nullable=True)


def downgrade() -> None:
    """Every track needs a unit again; tracks without one cannot stay."""
    op.execute('DELETE FROM tracks WHERE unit_id IS NULL')
    op.alter_column('tracks', 'unit_id', existing_type=sa.Integer(), nullable=False)
