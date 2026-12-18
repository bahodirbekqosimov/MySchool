"""Lesson model: one row of a MySchool lesson plan."""
from sqlalchemy import JSON, Integer, String, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base


class Lesson(Base):
    """A planned lesson: which Student's Book, Teacher's Book and Workbook pages it covers."""

    __tablename__ = "lessons"
    __table_args__ = (UniqueConstraint("level", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    level: Mapped[str] = mapped_column(String(30), index=True)
    number: Mapped[int] = mapped_column(Integer)
    unit_number: Mapped[int | None] = mapped_column(Integer, nullable=True)
    title: Mapped[str] = mapped_column(String(200), default="")
    sb_pages: Mapped[str | None] = mapped_column(String(20), nullable=True)  # e.g. "9-12"
    tb_pages: Mapped[str | None] = mapped_column(String(20), nullable=True)
    wb_homework_pages: Mapped[str | None] = mapped_column(String(20), nullable=True)
    extra: Mapped[list] = mapped_column(JSON, default=list)  # other materials, plain strings
