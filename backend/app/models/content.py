"""Book content models: books, units, sections, exercises, answers, tracks, videos, pages, resources."""
from sqlalchemy import JSON, Boolean, Column, ForeignKey, Integer, String, Table, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db import Base

# Many-to-many: an exercise can use several tracks, a track can belong to several exercises.
exercise_tracks = Table(
    "exercise_tracks",
    Base.metadata,
    Column("exercise_id", ForeignKey("exercises.id", ondelete="CASCADE"), primary_key=True),
    Column("track_id", ForeignKey("tracks.id", ondelete="CASCADE"), primary_key=True),
)


class Book(Base):
    """One book, e.g. id 'elementary-sb' (level + part: sb = Student's Book, wb = Workbook)."""

    __tablename__ = "books"

    id: Mapped[str] = mapped_column(String(40), primary_key=True)
    level: Mapped[str] = mapped_column(String(30), index=True)
    part: Mapped[str] = mapped_column(String(2))
    title: Mapped[str] = mapped_column(String(120))
    edition: Mapped[int] = mapped_column(Integer, default=5)
    position: Mapped[int] = mapped_column(Integer, default=0)  # sort order in lists
    answers_available: Mapped[bool] = mapped_column(Boolean, default=False)
    transcripts_available: Mapped[bool] = mapped_column(Boolean, default=False)
    pages_available: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    units: Mapped[list["Unit"]] = relationship(back_populates="book", order_by="Unit.number")
    resources: Mapped[list["Resource"]] = relationship(order_by="Resource.position")


class Unit(Base):
    """A unit of a book (number 1..12, or 1..14 for Beginner)."""

    __tablename__ = "units"
    __table_args__ = (UniqueConstraint("book_id", "number"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    title: Mapped[str] = mapped_column(String(120), default="")
    # Printed page numbers where the unit starts and ends (importers/unit_pages.py).
    first_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    # Workbooks: printed pages of the Answer key with this unit's answers (importers/workbook_answers.py).
    answer_first_page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    answer_last_page: Mapped[int | None] = mapped_column(Integer, nullable=True)

    book: Mapped[Book] = relationship(back_populates="units")
    sections: Mapped[list["Section"]] = relationship(
        back_populates="unit", order_by="Section.position", cascade="all, delete-orphan")
    tracks: Mapped[list["Track"]] = relationship(back_populates="unit", order_by="Track.number")
    videos: Mapped[list["Video"]] = relationship(back_populates="unit", order_by="Video.kind.desc()")


class Section(Base):
    """A part of a unit (Grammar, Listening, ...). Exercise numbers restart in each section."""

    __tablename__ = "sections"

    id: Mapped[int] = mapped_column(primary_key=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    title: Mapped[str] = mapped_column(String(120))
    position: Mapped[int] = mapped_column(Integer, default=0)

    unit: Mapped[Unit] = relationship(back_populates="sections")
    exercises: Mapped[list["Exercise"]] = relationship(
        back_populates="section", order_by="Exercise.position", cascade="all, delete-orphan")


class Exercise(Base):
    """One exercise. Answers come from the Teacher's Book or the Workbook key."""

    __tablename__ = "exercises"

    id: Mapped[int] = mapped_column(primary_key=True)
    section_id: Mapped[int] = mapped_column(ForeignKey("sections.id", ondelete="CASCADE"), index=True)
    number: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer, default=0)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    instruction: Mapped[str] = mapped_column(Text, default="")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)

    section: Mapped[Section] = relationship(back_populates="exercises")
    answers: Mapped[list["Answer"]] = relationship(order_by="Answer.position", cascade="all, delete-orphan")
    # In book order: without order_by the database can return the tracks in any order.
    tracks: Mapped[list["Track"]] = relationship(
        secondary=exercise_tracks, back_populates="exercises", order_by="Track.number")


class Answer(Base):
    """One answer line. item is '1', '2', ... for numbered items, None for free text."""

    __tablename__ = "answers"

    id: Mapped[int] = mapped_column(primary_key=True)
    exercise_id: Mapped[int] = mapped_column(ForeignKey("exercises.id", ondelete="CASCADE"), index=True)
    item: Mapped[str | None] = mapped_column(String(10), nullable=True)
    text: Mapped[str] = mapped_column(Text)
    position: Mapped[int] = mapped_column(Integer, default=0)


class Track(Base):
    """An audio track. code is the number printed in the book, e.g. '1.13'."""

    __tablename__ = "tracks"
    __table_args__ = (UniqueConstraint("book_id", "code"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    # None in the reading books: they have no units, their stories are numbered 1, 2, 3 ...
    unit_id: Mapped[int | None] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    code: Mapped[str] = mapped_column(String(10))
    number: Mapped[int] = mapped_column(Integer)  # track number inside the unit, for sorting
    title: Mapped[str] = mapped_column(String(200), default="")
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_path: Mapped[str] = mapped_column(String(255))  # relative to MEDIA_ROOT
    transcript: Mapped[str | None] = mapped_column(Text, nullable=True)

    unit: Mapped[Unit | None] = relationship(back_populates="tracks")
    exercises: Mapped[list[Exercise]] = relationship(secondary=exercise_tracks, back_populates="tracks")


class Video(Base):
    """A unit video. kind is 'opener' (short intro) or 'main' (the 'Watch a video' film); in
    the Kids books 'story', 'skills' or 'fluency'."""

    __tablename__ = "videos"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    unit_id: Mapped[int] = mapped_column(ForeignKey("units.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(10))
    title: Mapped[str] = mapped_column(String(200), default="")
    duration_sec: Mapped[int | None] = mapped_column(Integer, nullable=True)
    file_path: Mapped[str] = mapped_column(String(255))

    unit: Mapped[Unit] = relationship(back_populates="videos")


class Page(Base):
    """One page of a book as an image. index = order in the PDF (from 1); page = the number
    printed on it (None for covers and pages without a number)."""

    __tablename__ = "pages"
    __table_args__ = (UniqueConstraint("book_id", "index"),)

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    index: Mapped[int] = mapped_column(Integer)
    page: Mapped[int | None] = mapped_column(Integer, nullable=True)
    width: Mapped[int] = mapped_column(Integer)
    height: Mapped[int] = mapped_column(Integer)
    file_path: Mapped[str] = mapped_column(String(255))  # relative to MEDIA_ROOT
    # Button places in % of the page size from its top-left corner (importers/hotspots.py):
    # track labels [{"id": "1.4", "x", "y", "w", "h"}], exercise numbers [{"id": 2374, "x", "y"}].
    track_marks: Mapped[list | None] = mapped_column(JSON, nullable=True)
    exercise_marks: Mapped[list | None] = mapped_column(JSON, nullable=True)


class Resource(Base):
    """A PDF worksheet or teacher's note that goes with a book (importers/kids_resources.py).
    first_unit..last_unit = the units it is for; both None = for the whole book."""

    __tablename__ = "resources"

    id: Mapped[int] = mapped_column(primary_key=True)
    book_id: Mapped[str] = mapped_column(ForeignKey("books.id", ondelete="CASCADE"), index=True)
    kind: Mapped[str] = mapped_column(String(20))  # "values", "extra_writing", ... (docs/API.md)
    title: Mapped[str] = mapped_column(String(200))
    first_unit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    last_unit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    pages_count: Mapped[int] = mapped_column(Integer)
    position: Mapped[int] = mapped_column(Integer)  # sort order inside the book
    file_path: Mapped[str] = mapped_column(String(255))  # relative to MEDIA_ROOT
