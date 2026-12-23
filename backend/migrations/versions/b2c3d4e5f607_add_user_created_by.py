"""add user created_by

Revision ID: b2c3d4e5f607
Revises: 9c1d2e3f4a56
Create Date: 2026-12-23 10:00:00.000000

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'b2c3d4e5f607'
down_revision: Union[str, Sequence[str], None] = '9c1d2e3f4a56'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Add users.created_by_id (who created the account; admins manage only their own
    teachers). Until now there was one admin and it created every teacher, so existing
    teachers are given to the first admin."""
    op.add_column('users', sa.Column('created_by_id', sa.Integer(), nullable=True))
    op.create_index(op.f('ix_users_created_by_id'), 'users', ['created_by_id'], unique=False)
    op.create_foreign_key('fk_users_created_by_id_users', 'users', 'users', ['created_by_id'], ['id'],
                          ondelete='SET NULL')
    op.execute("UPDATE users SET created_by_id = (SELECT id FROM users WHERE role = 'admin' ORDER BY id LIMIT 1) "
               "WHERE role = 'teacher'")


def downgrade() -> None:
    """Remove users.created_by_id."""
    op.drop_constraint('fk_users_created_by_id_users', 'users', type_='foreignkey')
    op.drop_index(op.f('ix_users_created_by_id'), table_name='users')
    op.drop_column('users', 'created_by_id')
