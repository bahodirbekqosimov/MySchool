"""Import every model here so Base.metadata knows all tables."""
from app.models.content import Answer, Book, Exercise, Section, Track, Unit, Video, exercise_tracks  # noqa: F401
from app.models.lesson import Lesson  # noqa: F401
from app.models.user import User  # noqa: F401
