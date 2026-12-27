"""Import the Kids worksheets and teacher's notes (PDF) listed in data/kids_resources.csv.
Usage: python -m importers.kids_resources <Kids folder> (it has files/)
Safe to run again: the resources are replaced, files already copied are skipped."""
import csv
import shutil
import sys
from collections import Counter
from pathlib import Path

from sqlalchemy import delete

from app.config import get_settings
from app.db import SessionLocal
from app.models.content import Resource
from importers.common import clear_content_cache, ensure_books
from importers.pages import pdf_page_count

# One row per PDF (level, kind, title, units, file name), made from the text of the PDFs.
CSV_PATH = Path(__file__).resolve().parent.parent / "data" / "kids_resources.csv"


def read_resources(path: Path = CSV_PATH) -> list[dict]:
    """Read the CSV into dicts with the book id, units (None = whole book) and target path."""
    resources = []
    numbers = Counter()  # files of the same kind in a book are numbered 01, 02, ...
    with open(path, newline="", encoding="utf-8") as file:
        for position, row in enumerate(csv.DictReader(file)):
            book_id = f"{row['level']}-cb"  # the worksheets go with the Class Books
            numbers[book_id, row["kind"]] += 1
            name = f"{row['kind']}-{numbers[book_id, row['kind']]:02d}.pdf"
            resources.append({
                "book_id": book_id, "kind": row["kind"], "title": row["title"], "position": position,
                "first_unit": int(row["first_unit"]) if row["first_unit"] else None,
                "last_unit": int(row["last_unit"]) if row["last_unit"] else None,
                "source_file": row["file"], "file_path": f"resources/{book_id}/{name}",
            })
    return resources


def main(source: Path) -> None:
    """Copy the PDFs to MEDIA_ROOT and replace all rows of the resources table."""
    media_root = Path(get_settings().media_root).resolve()
    resources = read_resources()
    for item in resources:
        original, target = source / "files" / item.pop("source_file"), media_root / item["file_path"]
        if not (target.exists() and target.stat().st_size == original.stat().st_size):
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(original, target)
        item["pages_count"] = pdf_page_count(target)
    with SessionLocal() as db:
        ensure_books(db)
        db.execute(delete(Resource))
        db.add_all(Resource(**item) for item in resources)
        db.commit()
    clear_content_cache()
    print(f"{len(resources)} resources")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(Path(sys.argv[1]).expanduser())
