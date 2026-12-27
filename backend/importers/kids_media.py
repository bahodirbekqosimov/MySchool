"""Import the Kids books' units, class audio and videos into MEDIA_ROOT and the database.
Usage: python -m importers.kids_media <Kids folder> (it has files/ and video_files/)
Safe to run again: files that are already copied are skipped, rows are updated."""
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Track, Unit, Video
from importers.common import clear_content_cache, ensure_books, get_unit
from importers.kids_catalog import KIDS_BOOKS, KIDS_FIRST_TRACKS, KIDS_TRACK_COUNTS
from importers.kids_units import UNIT_TITLES, kids_units
from importers.kids_videos import kids_videos
from importers.media import media_duration

PARALLEL_FILES = 4


def track_file_name(level: str, number: int) -> str:
    """The file of a class audio track. Every level's files have the same names, and the
    channel numbered the repeated ones in level order: "Track005.mp3" is the first level that
    has a track 5, "Track005 (1).mp3" the next one, and so on."""
    levels = list(KIDS_TRACK_COUNTS)
    earlier = sum(1 for other in levels[:levels.index(level)] if KIDS_TRACK_COUNTS[other] >= number)
    return f"Track{number:03d} ({earlier}).mp3" if earlier else f"Track{number:03d}.mp3"


def track_unit(level: str, number: int) -> int:
    """The unit whose pages have the track: tracks are numbered in page order."""
    first_tracks = KIDS_FIRST_TRACKS[level]
    return max(unit for unit, first in enumerate(first_tracks) if first <= number)


def copy_file(source: Path, target: Path) -> int | None:
    """Copy a file unless it is already there; return its length in seconds."""
    if not (target.exists() and target.stat().st_size == source.stat().st_size):
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(source, target)
    return media_duration(target)


def import_units(db: Session) -> None:
    """Create or update the units (title, printed pages) of every Kids book."""
    for book_id, *_ in KIDS_BOOKS:
        for number, title, first_page, last_page in kids_units(book_id):
            unit = get_unit(db, book_id, number)
            if unit is None:
                unit = Unit(book_id=book_id, number=number)
                db.add(unit)
            unit.title, unit.first_page, unit.last_page = title, first_page, last_page
    db.commit()


def import_tracks(db: Session, level: str, source: Path, media_root: Path) -> int:
    """Import the class audio of one level; the track id is the number printed in the book."""
    book_id = f"{level}-cb"
    numbers = range(1, KIDS_TRACK_COUNTS[level] + 1)
    paths = [f"audio/{book_id}/{number}.mp3" for number in numbers]
    with ThreadPoolExecutor(PARALLEL_FILES) as pool:
        durations = list(pool.map(copy_file, [source / track_file_name(level, number) for number in numbers],
                                  [media_root / path for path in paths]))
    for number, path, duration in zip(numbers, paths, durations):
        track = db.scalar(select(Track).where(Track.book_id == book_id, Track.code == str(number)))
        if track is None:
            track = Track(book_id=book_id, code=str(number), number=number)
            db.add(track)
        track.unit_id = get_unit(db, book_id, track_unit(level, number)).id
        track.file_path, track.duration_sec = path, duration
    db.commit()
    return len(numbers)


def import_videos(db: Session, source: Path, media_root: Path) -> int:
    """Import the videos of every level into the Class Book units."""
    videos = kids_videos(source, UNIT_TITLES)
    paths = [f"video/{level}-cb/unit-{unit:02d}-{kind}.mp4" for level, unit, kind, _, _ in videos]
    with ThreadPoolExecutor(PARALLEL_FILES) as pool:
        durations = list(pool.map(copy_file, [video[4] for video in videos], [media_root / path for path in paths]))
    for (level, unit, kind, title, _), path, duration in zip(videos, paths, durations):
        book_id = f"{level}-cb"
        video = db.scalar(select(Video).where(Video.book_id == book_id, Video.file_path == path))
        if video is None:
            video = Video(book_id=book_id, file_path=path)
            db.add(video)
        video.unit_id = get_unit(db, book_id, unit).id
        video.kind, video.title, video.duration_sec = kind, title, duration
    db.commit()
    return len(videos)


def main(source: Path) -> None:
    """Import the units, class audio and videos of every Kids level from the given folder."""
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        ensure_books(db)
        import_units(db)
        for level in KIDS_TRACK_COUNTS:
            print(f"{level}: {import_tracks(db, level, source / 'files', media_root)} tracks")
        print(f"{import_videos(db, source / 'video_files', media_root)} videos")
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
