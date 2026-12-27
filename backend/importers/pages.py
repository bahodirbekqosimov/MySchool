"""Import book pages: every PDF page of the Student's Books and Workbooks becomes a WebP
image in MEDIA_ROOT/pages/<book>/<index>.webp, with the page number printed on it.

Usage: python -m importers.pages <source folder with the PDFs> [book id ...]
Safe to run again: images that exist are kept, the page rows are replaced.
"""
import subprocess
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from sqlalchemy import delete

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Book, Page
from importers.catalog import PAGE_PDFS, READING_BOOKS
from importers.common import clear_content_cache, ensure_books
from importers.kids_catalog import KIDS_PDFS
from importers.page_images import assign_page_numbers, render_page_image

PARALLEL_PAGES = 6
# MySchool's reading books print no page numbers; OCR would only find stray digits.
UNNUMBERED_BOOKS = {book_id for book_id, _, _ in READING_BOOKS}


def pdf_page_count(pdf_path: Path) -> int:
    """Number of pages in a PDF (from pdfinfo)."""
    info = subprocess.run(["pdfinfo", str(pdf_path)], capture_output=True, text=True, check=True).stdout
    return int(next(line.split()[1] for line in info.splitlines() if line.startswith("Pages:")))


def import_book_pages(book_id: str, pdf_path: Path, media_root: Path) -> None:
    """Render all pages of one book, find their numbers and store the page rows."""
    count = pdf_page_count(pdf_path)
    relative_paths = [f"pages/{book_id}/{index:04d}.webp" for index in range(1, count + 1)]
    with ProcessPoolExecutor(max_workers=PARALLEL_PAGES) as pool:
        results = list(pool.map(render_page_image, [pdf_path] * count, range(1, count + 1),
                                [media_root / path for path in relative_paths]))
    if book_id in UNNUMBERED_BOOKS:
        numbers = [None] * count
    elif book_id in KIDS_PDFS:  # these PDFs have only the cover before page 1
        numbers = [None, *range(1, count)]
    else:
        numbers = assign_page_numbers([number for _, _, number in results])
    with SessionLocal() as db:
        db.execute(delete(Page).where(Page.book_id == book_id))
        for index, ((width, height, _), page, path) in enumerate(zip(results, numbers, relative_paths), start=1):
            db.add(Page(book_id=book_id, index=index, page=page, width=width, height=height, file_path=path))
        db.get(Book, book_id).pages_available = True
        db.commit()
    readable = sum(1 for _, _, number in results if number is not None)
    print(f"{book_id}: {count} pages, page number read on {readable}, numbered {sum(1 for n in numbers if n)}")


def main(source: Path, only_books: list[str]) -> None:
    media_root = Path(get_settings().media_root).resolve()
    with SessionLocal() as db:
        ensure_books(db)
    for book_id, pattern in PAGE_PDFS.items():
        if only_books and book_id not in only_books:
            continue
        matches = sorted(source.glob(pattern))
        if not matches:
            print(f"{book_id}: PDF not found ({pattern})")
            continue
        import_book_pages(book_id, matches[0], media_root)
    clear_content_cache()


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser(), sys.argv[2:])
