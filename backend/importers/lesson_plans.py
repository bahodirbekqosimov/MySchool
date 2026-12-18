"""Import MySchool lesson plans from data/lesson_plans/<level>.csv.

The CSV files were made by hand from the lesson plan PDFs.
Columns: lesson, unit, sb_pages, tb_pages, wb_pages, extra (items joined with " | ").
Usage: python -m importers.lesson_plans
"""
import csv
from pathlib import Path

from sqlalchemy import delete

from app.db import SessionLocal
from app.models.lesson import Lesson
from importers.common import clear_content_cache, ensure_books, get_unit

DATA_DIR = Path(__file__).resolve().parent.parent / "data" / "lesson_plans"


def read_lessons(path: Path) -> list[dict]:
    """Read one CSV file into a list of lesson dicts (empty cells become None)."""
    lessons = []
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            lessons.append({
                "number": int(row["lesson"]),
                "unit_number": int(row["unit"]) if row["unit"] else None,
                "sb_pages": row["sb_pages"] or None,
                "tb_pages": row["tb_pages"] or None,
                "wb_homework_pages": row["wb_pages"] or None,
                "extra": [item.strip() for item in row["extra"].split("|") if item.strip()],
            })
    return lessons


def main() -> None:
    """Replace the lessons of every level that has a CSV file."""
    with SessionLocal() as db:
        ensure_books(db)
        for path in sorted(DATA_DIR.glob("*.csv")):
            level = path.stem
            db.execute(delete(Lesson).where(Lesson.level == level))
            lessons = read_lessons(path)
            for data in lessons:
                unit = get_unit(db, f"{level}-sb", data["unit_number"]) if data["unit_number"] else None
                title = unit.title if unit else (data["extra"][0] if data["extra"] else "")
                db.add(Lesson(level=level, title=title[:200], **data))
            db.commit()
            print(f"{level}: {len(lessons)} lessons")
    clear_content_cache()


if __name__ == "__main__":
    main()
