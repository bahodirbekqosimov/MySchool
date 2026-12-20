"""Import every model here so Base.metadata knows all tables."""
from app.models.content import (  # noqa: F401
    Answer, Book, Exercise, Page, Section, Track, Unit, Video, exercise_tracks)
from app.models.lesson import Lesson  # noqa: F401
from app.models.user import User  # noqa: F401
