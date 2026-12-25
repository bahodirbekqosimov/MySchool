"""Import audio that came as single mp3 files instead of a zip, for example
"Beginner_WB_7.1.mp3" (catalog.LOOSE_AUDIO) or a Kids book's "Track001.mp3" (catalog.KIDS_AUDIO).

Usage: python -m importers.loose_audio <folder with the mp3 files> [book id]
Give the book id to import only that book: names like "Track 01.mp3" (Kids 2) are so common
that another album in the folder could match them.
Safe to run again: files that are already copied are skipped, rows are updated.
"""
import re
import shutil
import sys
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Track, Unit
from importers.catalog import KIDS_AUDIO, KIDS_CD_START, LOOSE_AUDIO
from importers.common import clear_content_cache, ensure_books, get_unit
from importers.media import media_duration


def import_book(db: Session, book_id: str, pattern: str, source: Path, media_root: Path) -> int:
    """Copy one book's mp3 files to MEDIA_ROOT/audio/<book>/<code>.mp3 and store the tracks.
    Returns how many tracks were imported."""
    count = 0
    for path in sorted(source.iterdir()):
        match = re.match(pattern, path.name)
        if not match or not path.is_file():
            continue
        unit_number, track_number = int(match.group(1)), int(match.group(2))
        unit = get_unit(db, book_id, unit_number)
        if unit is None:
            print(f"  skipped (no unit {unit_number}): {path.name}")
            continue
        code = f"{unit_number}.{track_number}"
        relative = f"audio/{book_id}/{code}.mp3"
        target = media_root / relative
        if not (target.exists() and target.stat().st_size == path.stat().st_size):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        track = db.scalar(select(Track).where(Track.book_id == book_id, Track.code == code))
        if track is None:
            track = Track(book_id=book_id, code=code)
            db.add(track)
        track.unit_id, track.number, track.file_path = unit.id, track_number, relative
        track.duration_sec = media_duration(target)
        count += 1
    db.commit()
    return count


def kids_track_number(book_id: str, file_name: str) -> int | None:
    """Return the track number printed in the Kids book for this file, or None for other files."""
    match = re.match(KIDS_AUDIO[book_id][0], file_name)
    if not match:
        return None
    number = int(match.group(1))
    if book_id in KIDS_CD_START:
        number += KIDS_CD_START[book_id][match.group(2)]
    return number


def import_kids(db: Session, book_id: str, unit_title: str, source: Path, media_root: Path) -> int:
    """Copy a Kids book's numbered tracks into one unit 1 (made if missing); the code is the
    track number ("1" ... "117"). Returns how many tracks were imported."""
    unit = get_unit(db, book_id, 1)
    if unit is None:
        unit = Unit(book_id=book_id, number=1)
        db.add(unit)
        db.flush()
    unit.title = unit_title
    count = 0
    for path in sorted(source.iterdir()):
        number = kids_track_number(book_id, path.name)
        if number is None or not path.is_file():
            continue
        relative = f"audio/{book_id}/{number}.mp3"
        target = media_root / relative
        if not (target.exists() and target.stat().st_size == path.stat().st_size):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(path, target)
        track = db.scalar(select(Track).where(Track.book_id == book_id, Track.code == str(number)))
        if track is None:
            track = Track(book_id=book_id, code=str(number))
            db.add(track)
        track.unit_id, track.number, track.file_path = unit.id, number, relative
        track.duration_sec = media_duration(target)
        count += 1
    db.commit()
    return count


def main(source: Path, only_book: str | None = None) -> None:
    """Import every known book found in the folder, or only the given one."""
    if only_book and only_book not in LOOSE_AUDIO and only_book not in KIDS_AUDIO:
        sys.exit(f"No loose audio is set up for the book {only_book}")
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        ensure_books(db)
        for book_id, pattern in LOOSE_AUDIO.items():
            if only_book in (None, book_id):
                print(f"{book_id}: {import_book(db, book_id, pattern, source, media_root)} tracks")
        for book_id, (_, unit_title) in KIDS_AUDIO.items():
            if only_book in (None, book_id):
                print(f"{book_id}: {import_kids(db, book_id, unit_title, source, media_root)} tracks")
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) not in (2, 3):
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser(), *sys.argv[2:])
