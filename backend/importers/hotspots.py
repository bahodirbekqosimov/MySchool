"""Import hotspots: where the track labels and exercise numbers are on each book page
image, so the frontend can put the Play and answer buttons on the page itself.

Usage: python -m importers.hotspots [book id ...]
Needs the page images (importers.pages) and the unit page ranges (importers.unit_pages;
for the Kids books importers.kids_media).
Safe to run again: the hotspots are replaced.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Book, Page, Track, Unit
from importers.common import clear_content_cache
from importers.exercise_marks import exercise_marks, page_digits
from importers.kids_labels import kids_page_labels
from importers.page_labels import page_labels


def percent(value: float, total: int) -> float:
    """value as a percentage of total, rounded to 0.1."""
    return round(100 * value / total, 1)


def page_unit(printed: int | None, units: list[Unit]) -> int | None:
    """The unit whose printed page range holds the page, or None (front and back matter)."""
    for unit in units:
        if None not in (printed, unit.first_page, unit.last_page) and unit.first_page <= printed <= unit.last_page:
            return unit.number
    return None


def track_marks(size: tuple[int, int], labels: list, codes: set[str]) -> list[dict]:
    """Label boxes whose code is in `codes`, as % boxes. A code can be printed twice on a
    page ("Listen again"), so it can have two boxes."""
    width, height = size
    marks = []
    for (x0, y0, x1, y1), candidates in labels:
        code = next((candidate for candidate in candidates if candidate in codes), None)
        if code:
            marks.append({"id": code, "x": percent(x0, width), "y": percent(y0, height),
                          "w": percent(x1 - x0, width), "h": percent(y1 - y0, height)})
    return marks


def scan_page(image_path: Path, with_digits: bool, valid_codes: set[str], is_kids: bool) -> tuple:
    """Run in a worker process: (page size, track labels, coloured digits or [])."""
    size, labels = (kids_page_labels if is_kids else page_labels)(image_path, valid_codes)
    return size, labels, page_digits(image_path, [box for box, _ in labels]) if with_digits else []


def import_book(db: Session, book: Book, media_root: Path) -> None:
    """Find and store the hotspots of every page of one book."""
    pages = db.scalars(select(Page).where(Page.book_id == book.id).order_by(Page.index)).all()
    unit_of_code = {track.code: track.unit.number for track in
                    db.scalars(select(Track).where(Track.book_id == book.id))}
    with_digits = any(section.exercises for unit in book.units for section in unit.sections)
    if not unit_of_code and not with_digits:
        for page in pages:  # a book without audio and exercises has nothing to place
            page.track_marks, page.exercise_marks = [], []
        print(f"{book.id}: no tracks or exercises")
        return
    # A unit page can only have its own unit's tracks; front and back pages any track.
    page_codes = [{code for code, number in unit_of_code.items()
                   if page_unit(page.page, book.units) in (None, number)} for page in pages]
    with ProcessPoolExecutor() as pool:
        scans = list(pool.map(scan_page, [media_root / page.file_path for page in pages],
                              [with_digits] * len(pages), page_codes,
                              [book.level.startswith("kids-")] * len(pages), chunksize=2))
    on_unit_pages: set[str] = set()
    for page, codes, (size, labels, _) in zip(pages, page_codes, scans):
        unit = page_unit(page.page, book.units)
        page.track_marks = track_marks(size, labels, codes)
        if unit is not None:
            on_unit_pages |= {mark["id"] for mark in page.track_marks}
    placed = exercise_marks(book, pages, scans, page_unit) if with_digits else 0
    print(f"{book.id}: {len(on_unit_pages)} of {len(unit_of_code)} tracks have a label on a unit page; "
          f"{placed} exercise numbers placed")


def main(only_books: list[str]) -> None:
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        for book in db.scalars(select(Book).where(Book.pages_available).order_by(Book.position)).all():
            if only_books and book.id not in only_books:
                continue
            if book.part == "rb":  # no labels to read there: importers.reading_audio marks the titles
                continue
            import_book(db, book, media_root)
            db.commit()
    clear_content_cache()


if __name__ == "__main__":
    main(sys.argv[1:])
