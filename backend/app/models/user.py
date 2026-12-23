"""User model: the superadmin, admins and teachers who can log in."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

ROLE_SUPERADMIN = "superadmin"  # manages admins and teachers; created only with app.cli
ROLE_ADMIN = "admin"  # manages only the teachers they created
ROLE_TEACHER = "teacher"
STAFF_ROLES = (ROLE_SUPERADMIN, ROLE_ADMIN)  # roles that can open the admin endpoints


def utc_now() -> datetime:
    """Current time in UTC (used as a column default)."""
    return datetime.now(timezone.utc)


class User(Base):
    """A person who can log in. role is 'superadmin', 'admin' or 'teacher'.
    created_by_id is the account that created this one (None for accounts made with the
    command line, or when the creator was deleted)."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLE_TEACHER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
    created_by_id: Mapped[int | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)

    created_by: Mapped["User | None"] = relationship(remote_side="User.id")

    @property
    def created_by_username(self) -> str | None:
        """Username of the account that created this one, or None."""
        return self.created_by.username if self.created_by else None
