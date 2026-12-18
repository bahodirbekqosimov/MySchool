"""Import audio and video from the source zips into MEDIA_ROOT and the database.

Usage: python -m importers.media <source folder with the zips>
Safe to run again: files that are already copied are skipped, rows are updated.
"""
import json
import shutil
import subprocess
import sys
import zipfile
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Track, Video
from importers.catalog import CD_NUMBERED_TRACKS, MEDIA_ZIPS, book_track_codes
from importers.common import clear_content_cache, ensure_books, get_unit
from importers.media_names import is_junk, parse_track, parse_video


def media_duration(path: Path) -> int | None:
    """Return the length of an audio/video file in whole seconds (via ffprobe)."""
    result = subprocess.run(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "json", str(path)],
        capture_output=True, text=True)
    try:
        return round(float(json.loads(result.stdout)["format"]["duration"]))
    except (KeyError, ValueError, json.JSONDecodeError):
        return None


def extract(archive: zipfile.ZipFile, entry: zipfile.ZipInfo, target: Path) -> None:
    """Copy one zip entry to target, unless a file of the same size is already there."""
    if target.exists() and target.stat().st_size == entry.file_size:
        return
    target.parent.mkdir(parents=True, exist_ok=True)
    with archive.open(entry) as source, open(target, "wb") as destination:
        shutil.copyfileobj(source, destination, length=1024 * 1024)


def find_zip(source: Path, pattern: str) -> Path | None:
    """Return the first zip in source that matches the glob pattern."""
    matches = sorted(source.glob(pattern))
    return matches[0] if matches else None


def cd_to_book_codes(codes: dict, tracks_per_unit: list[int]) -> dict:
    """Map CD-numbered files (sorted by CD, track) onto book codes in the same order."""
    ordered = sorted((name for name, code in codes.items() if code), key=lambda name: codes[name])
    book_codes = book_track_codes(tracks_per_unit)
    if len(ordered) != len(book_codes):
        print(f"  warning: {len(ordered)} files but {len(book_codes)} book tracks; check the mapping")
    return {name: book_code for name, book_code in zip(ordered, book_codes)}


def import_audio(db: Session, book_id: str, zip_path: Path, media_root: Path) -> int:
    """Import all tracks of one book. Returns how many tracks were imported."""
    count = 0
    with zipfile.ZipFile(zip_path) as archive:
        entries = [entry for entry in archive.infolist()
                   if not is_junk(entry.filename) and entry.filename.lower().endswith(".mp3")]
        codes = {entry.filename: parse_track(entry.filename) for entry in entries}
        if book_id in CD_NUMBERED_TRACKS:
            codes = cd_to_book_codes(codes, CD_NUMBERED_TRACKS[book_id])
        for entry in entries:
            parsed = codes[entry.filename]
            unit = parsed and get_unit(db, book_id, parsed[0])
            if not unit:
                print(f"  skipped (no unit/track code): {entry.filename}")
                continue
            code = f"{parsed[0]}.{parsed[1]}"
            relative = f"audio/{book_id}/{code}.mp3"
            extract(archive, entry, media_root / relative)
            track = db.scalar(select(Track).where(Track.book_id == book_id, Track.code == code))
            if track is None:
                track = Track(book_id=book_id, code=code)
                db.add(track)
            track.unit_id, track.number, track.file_path = unit.id, parsed[1], relative
            track.duration_sec = media_duration(media_root / relative)
            count += 1
    db.commit()
    return count


def import_video(db: Session, book_id: str, zip_path: Path, media_root: Path) -> int:
    """Import all videos of one book. Returns how many videos were imported."""
    count = 0
    with zipfile.ZipFile(zip_path) as archive:
        for entry in archive.infolist():
            if is_junk(entry.filename) or not entry.filename.lower().endswith(".mp4"):
                continue
            parsed = parse_video(entry.filename)
            unit = parsed and get_unit(db, book_id, parsed[0])
            if not unit:
                print(f"  skipped (no unit): {entry.filename}")
                continue
            _, kind, title = parsed
            relative = f"video/{book_id}/unit-{parsed[0]:02d}-{kind}.mp4"
            extract(archive, entry, media_root / relative)
            video = db.scalar(select(Video).where(Video.book_id == book_id, Video.file_path == relative))
            if video is None:
                video = Video(book_id=book_id, file_path=relative)
                db.add(video)
            video.unit_id, video.kind, video.title = unit.id, kind, title
            video.duration_sec = media_duration(media_root / relative)
            count += 1
    db.commit()
    return count


def main(source: Path) -> None:
    """Import media for every book listed in the catalog."""
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        ensure_books(db)
        for book_id, zips in MEDIA_ZIPS.items():
            for media_type, pattern in zips.items():
                zip_path = find_zip(source, pattern)
                if zip_path is None:
                    print(f"{book_id}: {media_type} zip not found ({pattern})")
                    continue
                importer = import_audio if media_type == "audio" else import_video
                count = importer(db, book_id, zip_path, media_root)
                print(f"{book_id}: {count} {media_type} files")
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
