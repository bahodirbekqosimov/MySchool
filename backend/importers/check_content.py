"""Check the imported content for typical parsing mistakes and print a short report.

Usage: python -m importers.check_content
Looks for section names that are really sentences or transcript lines, track titles that
are really teacher instructions, and answers that contain a transcript.
"""
import re

from sqlalchemy import select

from app.db import SessionLocal
from app.models.content import Answer, Exercise, Page, Section, Track, Unit
from importers.tb_parser import looks_like_instruction

SPEAKER_LINE = re.compile(r"^[A-Z]{1,2} [A-Z]")  # "M Thank you."
SPEAKER_KEY = re.compile(r"\b[A-Z] = [A-Z][a-z]+")  # "C = Cathy" at the top of a transcript
TRACK_START = re.compile(r"^e\s?\d+\.\d+")  # "e 3.6 ..." = a script heading or a teacher step
EXAMPLES_SHOWN = 8


def bad_section_title(title: str) -> bool:
    """Section titles should be short headings, not sentences or transcript lines."""
    if title.startswith("Page "):
        return False
    return (title[:1].islower() or title.endswith(".") or len(title) > 60
            or bool(SPEAKER_LINE.match(title) and title[-1:] in ".!?"))


def report(name: str, problems: list[str]) -> int:
    """Print one check's result; return how many problems it found."""
    print(f"{name}: {len(problems)}")
    for problem in problems[:EXAMPLES_SHOWN]:
        print(f"    {problem}")
    return len(problems)


def main() -> None:
    with SessionLocal() as db:
        sections = db.execute(select(Section, Unit).join(Unit)).all()
        tracks = db.scalars(select(Track)).all()
        answers = db.execute(select(Answer, Exercise).join(Exercise)).all()
        untitled = sum(1 for section, _ in sections if section.title.startswith("Page "))

        total = report("Section names that look like sentences or transcript lines", [
            f"{unit.book_id} unit {unit.number}: {section.title!r}"
            for section, unit in sections if bad_section_title(section.title)])
        total += report("Track titles that look like teacher instructions or are too long", [
            f"{track.book_id} {track.code}: {track.title!r}"
            for track in tracks if track.title and (looks_like_instruction(track.title) or len(track.title) > 60)])
        total += report("Answers that contain a transcript", [
            f"exercise {exercise.id}: {answer.text[:70]!r}"
            for answer, exercise in answers if SPEAKER_KEY.search(answer.text) or TRACK_START.match(answer.text)])
        printed = {(page.book_id, page.page) for page in db.scalars(select(Page)) if page.page}
        books_with_pages = {book_id for book_id, _ in printed}
        exercise_pages = db.execute(select(Unit.book_id, Exercise.page).join(Section, Exercise.section_id == Section.id)
                                    .join(Unit).where(Exercise.page.is_not(None)).distinct()).all()
        total += report("Exercise pages with no page image (book has pages)", [
            f"{book_id} page {page}" for book_id, page in exercise_pages
            if book_id in books_with_pages and (book_id, page) not in printed])
    print(f"\nSections named after their page (heading missing in the PDF text): {untitled}")
    print("No problems found." if total == 0 else f"Problems found: {total}")


if __name__ == "__main__":
    main()
