"""Import the story audio of MySchool's reading books (mp3) listed in data/reading_audio.csv.
Usage: python -m importers.reading_audio <folder that holds the audio folders>
Run it after importers.pages. Safe to run again: copied files are skipped, rows are updated."""
import csv
import subprocess
import sys
from collections import defaultdict
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Page, Track
from importers.common import clear_content_cache, ensure_books
from importers.kids_media import PARALLEL_FILES, copy_file
from importers.media import media_duration

# One row per story: book, number, printed title, audio file, and the page and box (in %)
# of the title. Made from the text of the book PDFs, so the PDFs are not needed here.
# Beginner+ story 19 (Sammy Seal) is left out: its audio file reads another story.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "reading_audio.csv"

# The audio folders have the names they were saved with. Pre-Intermediate has no audio yet.
AUDIO_FOLDERS = {
    "beginner-rb": "Beginer reading",
    "beginner-plus-rb": "Hight beginner",
    "elementary-rb": "Elementary",
}

# (book, story): seconds to keep. After "Healthy Food" its file goes on with a piece of
# "The Bald Eagle"; the cut is right after the last word of the story.
KEEP_SECONDS = {("beginner-plus-rb", 24): 46.35}


def read_stories(path: Path = CSV_PATH) -> dict[str, list[dict]]:
    """Read the CSV; return the stories of every book in book order."""
    stories = defaultdict(list)
    with open(path, newline="", encoding="utf-8") as file:
        for row in csv.DictReader(file):
            box = {side: float(row[side]) for side in ("x", "y", "w", "h")}
            stories[row["book_id"]].append({
                "number": int(row["number"]), "title": row["title"], "file": row["file"],
                "page_index": int(row["page_index"]),
                "mark": {"id": row["number"], **box},  # the frontend puts the play button here
            })
    return dict(stories)


def copy_audio(source: Path, target: Path, seconds: float | None) -> int | None:
    """Copy an audio file, or only its first `seconds`; return the length of the copy."""
    if seconds is None:
        return copy_file(source, target)
    target.parent.mkdir(parents=True, exist_ok=True)
    fade = f"afade=t=out:st={seconds - 0.05}:d=0.05"  # a sudden cut would click
    subprocess.run(["ffmpeg", "-v", "error", "-nostdin", "-y", "-i", str(source), "-t", str(seconds), "-af", fade,
                    "-b:a", "96k", str(target)], check=True)
    return media_duration(target)


def import_tracks(db: Session, book_id: str, stories: list[dict], source: Path, media_root: Path) -> None:
    """Copy the audio of one book and create or update its tracks. The track id is the number
    of the story; the reading books have no units, so the tracks have none either. Tracks of
    stories that are no longer in the CSV are deleted."""
    paths = [f"audio/{book_id}/{story['number']}.mp3" for story in stories]
    with ThreadPoolExecutor(PARALLEL_FILES) as pool:
        durations = list(pool.map(copy_audio, [source / story["file"] for story in stories],
                                  [media_root / path for path in paths],
                                  [KEEP_SECONDS.get((book_id, story["number"])) for story in stories]))
    saved = {track.code: track for track in db.scalars(select(Track).where(Track.book_id == book_id))}
    for story, path, duration in zip(stories, paths, durations):
        track = saved.get(str(story["number"]))
        if track is None:
            track = Track(book_id=book_id, code=str(story["number"]), number=story["number"])
            db.add(track)
        track.title, track.file_path, track.duration_sec = story["title"], path, duration
    for code in saved.keys() - {str(story["number"]) for story in stories}:
        db.delete(saved[code])


def place_marks(db: Session, book_id: str, stories: list[dict]) -> int:
    """Mark the title of every story on its page; return how many marks were placed."""
    placed = 0
    for page in db.scalars(select(Page).where(Page.book_id == book_id)):
        page.track_marks = [story["mark"] for story in stories if story["page_index"] == page.index]
        placed += len(page.track_marks)
    return placed


def main(source: Path) -> None:
    """Import the audio of every reading book that has some."""
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        ensure_books(db)
        for book_id, stories in read_stories().items():
            import_tracks(db, book_id, stories, source / AUDIO_FOLDERS[book_id] / "files", media_root)
            placed = place_marks(db, book_id, stories)
            db.commit()
            print(f"{book_id}: {len(stories)} tracks, {placed} titles marked on the pages")
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
