"""User model: teachers and admins who can log in."""
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, String
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base

ROLE_ADMIN = "admin"
ROLE_TEACHER = "teacher"


def utc_now() -> datetime:
    """Current time in UTC (used as a column default)."""
    return datetime.now(timezone.utc)


class User(Base):
    """A person who can log in. role is 'admin' or 'teacher'."""

    __tablename__ = "users"

    id: Mapped[int] = mapped_column(primary_key=True)
    username: Mapped[str] = mapped_column(String(50), unique=True, index=True)
    full_name: Mapped[str] = mapped_column(String(120), default="")
    password_hash: Mapped[str] = mapped_column(String(255))
    role: Mapped[str] = mapped_column(String(20), default=ROLE_TEACHER)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utc_now)
