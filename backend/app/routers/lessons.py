"""Lesson plan endpoints (Beginner to Intermediate). Teachers only."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.services import lessons
from app.services.cache import cached

router = APIRouter(prefix="/courses", tags=["lessons"], dependencies=[Depends(get_current_user)])


@router.get("/{level}/lessons")
def list_lessons(level: str, db: Session = Depends(get_db)):
    return cached(f"lessons:{level}", lambda: lessons.list_lessons(db, level))


@router.get("/{level}/lessons/{number}")
def get_lesson(level: str, number: int, db: Session = Depends(get_db)):
    return cached(f"lesson:{level}:{number}", lambda: lessons.lesson_detail(db, level, number))
