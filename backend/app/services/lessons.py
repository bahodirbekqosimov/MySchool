"""Lesson plan endpoints' logic: list lessons of a level and build one lesson's content."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.errors import AppError
from app.models.content import Exercise, Section, Unit, Video
from app.models.lesson import Lesson


def page_range(pages: str | None) -> tuple[int, int] | None:
    """'9-12' -> (9, 12), '37' -> (37, 37), None/invalid -> None."""
    if not pages:
        return None
    parts = pages.split("-")
    try:
        return int(parts[0]), int(parts[-1])
    except ValueError:
        return None


def list_lessons(db: Session, level: str) -> list[dict]:
    lessons = db.scalars(select(Lesson).where(Lesson.level == level).order_by(Lesson.number)).all()
    if not lessons:
        raise AppError(404, f"No lesson plan for level '{level}'")
    return [{"number": lesson.number, "unit": lesson.unit_number, "title": lesson.title,
             "sb_pages": lesson.sb_pages} for lesson in lessons]


def lesson_detail(db: Session, level: str, number: int) -> dict:
    """One lesson with the exercises, tracks and videos on its Student's Book pages."""
    lesson = db.scalar(select(Lesson).where(Lesson.level == level, Lesson.number == number))
    if lesson is None:
        raise AppError(404, f"Lesson {number} does not exist for level '{level}'")
    exercise_ids: list[int] = []
    track_ids: list[str] = []
    video_ids: list[int] = []
    pages = page_range(lesson.sb_pages)
    if lesson.unit_number and pages:
        unit_filter = (Unit.book_id == f"{level}-sb", Unit.number == lesson.unit_number)
        exercises = db.scalars(
            select(Exercise).join(Section).join(Unit).where(*unit_filter, Exercise.page.between(*pages))
            .order_by(Section.position, Exercise.position)).all()
        exercise_ids = [exercise.id for exercise in exercises]
        for exercise in exercises:
            track_ids += [track.code for track in exercise.tracks if track.code not in track_ids]
        video_ids = list(db.scalars(select(Video.id).join(Unit).where(*unit_filter).order_by(Video.id)))
    return {
        "level": level, "number": lesson.number, "unit": lesson.unit_number, "title": lesson.title,
        "sb_pages": lesson.sb_pages, "tb_pages": lesson.tb_pages,
        "wb_homework_pages": lesson.wb_homework_pages, "extra": lesson.extra,
        "exercise_ids": exercise_ids, "track_ids": track_ids, "video_ids": video_ids,
    }
