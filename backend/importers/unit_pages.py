"""Import where each unit starts and ends (printed page numbers) by reading the footers
of the page images made by importers/pages.py (see importers/unit_ranges.py).

Usage: python -m importers.unit_pages [--dry-run] [book id ...]
--dry-run only prints the ranges. Safe to run again: the ranges are replaced.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from functools import cache
from pathlib import Path

from PIL import Image, ImageOps
from sqlalchemy import select

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Book, Page
from importers.common import clear_content_cache
from importers.ocr_pages import run_tesseract
from importers.page_images import FOOTER_SHARE
from importers.unit_ranges import unit_ranges

TOP_SHARE = 0.25  # a unit's opening page has its title in the top quarter


def footer_lines(image_path: Path) -> list[str]:
    """OCR the footer strip of a page image; returns the last three text lines of each
    version: as it is, inverted (white text on photos) and with strong contrast."""
    image = Image.open(image_path).convert("L")
    strip = image.crop((0, int(image.height * (1 - FOOTER_SHARE)), image.width, image.height))
    contrast = ImageOps.autocontrast(strip).point(lambda value: 255 if value > 150 else 0)
    lines = []
    for version in (strip, ImageOps.invert(strip), contrast):
        lines += [line for line in run_tesseract(version, "--psm", "6").splitlines() if line.strip()][-3:]
    return lines


def top_text(image_path: Path) -> str:
    """OCR the top of a page. Titles are often white on colour, so the inverted image is
    read too."""
    image = Image.open(image_path).convert("L")
    band = image.crop((0, 0, image.width, int(image.height * TOP_SHARE)))
    return " ".join(run_tesseract(version, "--psm", "11") for version in (band, ImageOps.invert(band)))


def book_unit_pages(pages: list[Page], units_count: int, media_root: Path) -> dict[int, tuple[int, int]]:
    """Return {unit: (first printed page, last printed page)} for one book."""
    paths = {page.index: media_root / page.file_path for page in pages}
    with ProcessPoolExecutor() as pool:
        footers = dict(zip(paths, pool.map(footer_lines, paths.values(), chunksize=8)))
    read_top = cache(lambda index: top_text(paths[index]))
    printed = {page.index: page.page for page in pages}
    result = {}
    for unit, (first, last) in unit_ranges(footers, units_count, read_top).items():
        if printed.get(first) is not None and printed.get(last) is not None:
            result[unit] = (printed[first], printed[last])
    return result


def main(dry_run: bool, only_books: list[str]) -> None:
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        books = db.scalars(select(Book).where(Book.pages_available).order_by(Book.position)).all()
        for book in books:
            if only_books and book.id not in only_books:
                continue
            pages = db.scalars(select(Page).where(Page.book_id == book.id).order_by(Page.index)).all()
            ranges = book_unit_pages(pages, len(book.units), media_root)
            report = " ".join(f"{unit}:{first}-{last}" for unit, (first, last) in sorted(ranges.items()))
            missing = [unit.number for unit in book.units if unit.number not in ranges]
            print(f"{book.id}: {report}" + (f"  MISSING {missing}" if missing else ""))
            if not dry_run:
                for unit in book.units:
                    unit.first_page, unit.last_page = ranges.get(unit.number, (None, None))
        if not dry_run:
            db.commit()
    if not dry_run:
        clear_content_cache()


if __name__ == "__main__":
    arguments = sys.argv[1:]
    main("--dry-run" in arguments, [argument for argument in arguments if argument != "--dry-run"])
