"""add unit answer pages

Revision ID: 9c1d2e3f4a56
Revises: 7b3e5f1c2d48
Create Date: 2026-12-22 01:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = '9c1d2e3f4a56'
down_revision: Union[str, Sequence[str], None] = '7b3e5f1c2d48'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add the Workbook Answer key pages of each unit (filled by importers.workbook_answers)."""
    op.add_column('units', sa.Column('answer_first_page', sa.Integer(), nullable=True))
    op.add_column('units', sa.Column('answer_last_page', sa.Integer(), nullable=True))


def downgrade() -> None:
    """Remove the Answer key pages."""
    op.drop_column('units', 'answer_last_page')
    op.drop_column('units', 'answer_first_page')
