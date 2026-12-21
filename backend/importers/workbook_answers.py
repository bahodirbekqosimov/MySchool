"""Import where each Workbook unit's answers are in the Answer key at the back of the
book: Unit.answer_first_page / answer_last_page (printed page numbers). The frontend
shows those key pages as images (see importers/workbook_key.py for why).

Usage: python -m importers.workbook_answers [book id ...]
Safe to run again: the page ranges are replaced.
"""
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sqlalchemy import select

from app.db import SessionLocal
from app.models.content import Book, Page
from importers.catalog import PAGE_PDFS
from importers.common import clear_content_cache
from importers.workbook_key import KEY_PAGES, answer_ranges, page_headings

SOURCE = Path.home() / "Desktop"  # the folder with the Workbook PDFs


def main(only_books: list[str]) -> None:
    with SessionLocal() as db:
        for book_id, (first, last) in KEY_PAGES.items():
            if only_books and book_id not in only_books:
                continue
            pdf_path = sorted(SOURCE.glob(PAGE_PDFS[book_id]))[0]
            numbers = list(range(first, last + 1))
            with ProcessPoolExecutor() as pool:
                headings = list(zip(numbers, pool.map(page_headings, [pdf_path] * len(numbers), numbers)))
            book = db.get(Book, book_id)
            printed = {page.index: page.page for page in db.scalars(select(Page).where(Page.book_id == book_id))}
            ranges = answer_ranges(headings, len(book.units))
            for unit in book.units:
                start, end = ranges[unit.number]
                unit.answer_first_page, unit.answer_last_page = printed[start], printed[end]
            found = sum(1 for _, units in headings for _ in units)
            print(f"{book_id}: {found} unit headings read; " + " ".join(
                f"{unit.number}:{unit.answer_first_page}-{unit.answer_last_page}" for unit in book.units))
        db.commit()
    clear_content_cache()


if __name__ == "__main__":
    main(sys.argv[1:])
