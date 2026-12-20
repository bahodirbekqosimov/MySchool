"""Import answers, exercises and audioscripts from the Teacher's Book PDFs.

Usage: python -m importers.teachers_book <source folder with the PDFs>
Safe to run again: each unit's sections/exercises are replaced, tracks are updated.
"""
import re
import subprocess
import sys
from pathlib import Path

from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.db import SessionLocal
from app.models.content import Answer, Book, Exercise, Section, Track, Unit
from importers.common import clear_content_cache, ensure_books, get_unit
from importers.tb_parser import ParsedUnit, parse_teachers_book

# Teacher's Book file name (glob) for each level that has one.
TEACHERS_BOOKS = {
    "beginner": "Beginner Teacher*book*.pdf",
    "elementary": "Elementary Teacher*book*.pdf",
    "pre-intermediate": "Pre-Intermediate Teacher*ook*.pdf",
    "intermediate": "Intermediate teacher*book*.pdf",
}
NUMBERED_ITEM = re.compile(r"^(\d{1,2})\s+(.+)$")
OWN_ANSWERS = re.compile(r"students[’'] own answers", re.I)


def split_answers(lines: list[str]) -> list[tuple[str | None, str]]:
    """Turn raw answer lines into (item, text) pairs.

    Numbered items are sorted by number, because two-column answer boxes come out of
    the PDF in mixed order ("2 ..., 9 ..., 3 ..."). Wrapped lines are joined to the item
    above; other lines become free text (item None).
    """
    numbered: dict[int, str] = {}
    before: list[str] = []
    after: list[str] = []
    last_item: int | None = None
    in_free_text = False  # True once free text started after the numbered items
    previous_line = ""
    for line in lines:
        match = NUMBERED_ITEM.match(line)
        if match and int(match.group(1)) not in numbered:
            last_item = int(match.group(1))
            numbered[last_item] = match.group(2)
            in_free_text = False
        elif last_item is None:
            before.append(line)
        else:
            # A wrapped line continues the item above; a new sentence is free text.
            wrapped = line[:1].islower() or (len(previous_line) > 45 and previous_line[-1:] not in ".!?)")
            if wrapped and not in_free_text:
                numbered[last_item] += " " + line
            else:
                after.append(line)
                in_free_text = True
        previous_line = line
    result: list[tuple[str | None, str]] = []
    if before:
        result.append((None, " ".join(before)))
    result += [(str(number), numbered[number]) for number in sorted(numbered)]
    if after:
        result.append((None, " ".join(after)))
    return result


def import_unit(db: Session, book_id: str, unit: Unit, parsed: ParsedUnit) -> tuple[int, int]:
    """Replace the unit's sections and exercises. Returns (exercises, missing track links)."""
    db.execute(delete(Section).where(Section.unit_id == unit.id))
    tracks = {track.code: track for track in db.scalars(select(Track).where(Track.unit_id == unit.id))}
    exercise_count = missing = 0
    for position, parsed_section in enumerate(s for s in parsed.sections if s.exercises):
        section = Section(unit_id=unit.id, title=parsed_section.title, position=position)
        db.add(section)
        for ex_position, parsed_exercise in enumerate(parsed_section.exercises):
            exercise = Exercise(number=parsed_exercise.number, position=ex_position,
                                page=parsed_section.page, instruction=parsed_exercise.instruction)
            for index, (item, text) in enumerate(split_answers(parsed_exercise.answer_lines)):
                exercise.answers.append(Answer(item=item, text=text, position=index))
            if any(OWN_ANSWERS.search(answer.text) for answer in exercise.answers):
                exercise.note = "Students' own answers"
            elif parsed_exercise.script_track:
                exercise.note = f"The answers are in the audioscript of track {parsed_exercise.script_track}."
            for code in parsed_exercise.track_codes:
                if code in tracks:
                    exercise.tracks.append(tracks[code])
                else:
                    missing += 1
            section.exercises.append(exercise)
            exercise_count += 1
    # Titles and scripts of these books come only from the Teacher's Book: clear the old
    # ones first, so a wrong title from an earlier import does not stay.
    for track in tracks.values():
        track.title, track.transcript = "", None
    for code, (title, text) in parsed.transcripts.items():
        if code in tracks:
            tracks[code].title = title[:200]
            tracks[code].transcript = text or None
    return exercise_count, missing


def import_level(db: Session, level: str, pdf_path: Path) -> None:
    """Parse one Teacher's Book and store it for the level's Student's Book."""
    text = subprocess.run(["pdftotext", str(pdf_path), "-"], capture_output=True, text=True, check=True).stdout
    book_id = f"{level}-sb"
    totals = [0, 0]
    for parsed in parse_teachers_book(text):
        for part in ("sb", "wb"):  # both books of a level share unit titles
            same_unit = get_unit(db, f"{level}-{part}", parsed.number)
            if same_unit:
                same_unit.title = parsed.title
        unit = get_unit(db, book_id, parsed.number)
        if unit is None:
            print(f"  {book_id}: unit {parsed.number} not in catalog, skipped")
            continue
        exercises, missing = import_unit(db, book_id, unit, parsed)
        totals[0] += exercises
        totals[1] += missing
    book = db.get(Book, book_id)
    book.answers_available = book.transcripts_available = True
    db.commit()
    print(f"{book_id}: {totals[0]} exercises, {totals[1]} track links without audio")


def main(source: Path) -> None:
    """Import every Teacher's Book found in the source folder."""
    with SessionLocal() as db:
        ensure_books(db)
        for level, pattern in TEACHERS_BOOKS.items():
            matches = sorted(source.glob(pattern))
            if not matches:
                print(f"{level}: Teacher's Book not found ({pattern})")
                continue
            import_level(db, level, matches[0])
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
