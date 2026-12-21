"""Find which pages of a Workbook's Answer key (printed at the back of the book) hold
the answers of each unit. Used by importers/workbook_answers.py.

The key is scanned, and OCR of its small answer text is too unreliable to show to
teachers, so the key pages themselves are shown. Only the big "Unit N" headings are read:
a unit's answers run from the page of its heading to the page of the next unit's heading.
A key page has three columns; lines are rebuilt from the OCR word positions.
"""
import csv
import io
import re
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

from PIL import Image

from importers.ocr_pages import run_tesseract

# PDF page numbers (from 1) of the Answer key in each Workbook.
KEY_PAGES = {
    "beginner-wb": (97, 104), "elementary-wb": (85, 95), "pre-intermediate-wb": (82, 91),
    "intermediate-wb": (83, 91), "upper-intermediate-wb": (85, 94), "advanced-wb": (82, 91),
}
RENDER_DPI = 300  # the scans are 200 dpi or less; bigger letters read better
INK = 140  # darker than this is print; the lighter text showing through from the back page goes
# "Unit 5" as OCR reads it, anywhere in a line (a heading can share a line with an
# answer of the next column); "Units 1-4" (a review heading) does not match.
UNIT_HEADING = re.compile(r"\bU[nm][il1|!]t\s*(\d{1,2})(?!\d)")


@dataclass
class Row:
    """One text line of a column: where it starts and its words in reading order."""

    x0: int
    words: list[str]


def render_page(pdf_path: Path, page_number: int) -> Image.Image:
    """Render one PDF page in grey at RENDER_DPI, with the see-through text removed."""
    with tempfile.TemporaryDirectory() as folder:
        prefix = Path(folder) / "page"
        subprocess.run(["pdftoppm", "-f", str(page_number), "-l", str(page_number), "-r", str(RENDER_DPI),
                        "-gray", "-png", "-singlefile", str(pdf_path), str(prefix)], check=True)
        return Image.open(f"{prefix}.png").convert("L").point(lambda value: 0 if value < INK else 255)


def column_edges(page: Image.Image) -> list[int]:
    """x positions that split the page into its text columns (empty vertical strips)."""
    width, height = page.size
    band = page.crop((0, int(height * 0.04), width, int(height * 0.95)))
    ink = band.point(lambda value: 255 if value == 0 else 0).resize((width, 1), Image.Resampling.BOX).tobytes()
    edges, start = [0], None
    for x, value in enumerate(ink):
        if value < 1 and start is None:
            start = x
        elif value >= 1 and start is not None:
            if x - start >= 30 and 0.2 * width < (start + x) / 2 < 0.8 * width:
                edges.append((start + x) // 2)
            start = None
    return edges + [width]


def column_rows(column: Image.Image) -> list[Row]:
    """OCR one column and rebuild its lines from word positions (Tesseract sometimes puts a
    row of item numbers in a block of its own)."""
    tsv = run_tesseract(column, "--psm", "4", "tsv")
    words = [(int(row["left"]), int(row["top"]), int(row["height"]), row["text"].strip())
             for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE)
             if row["level"] == "5" and row["text"].strip()]
    rows: list[list[tuple[int, int, int, str]]] = []
    for word in sorted(words, key=lambda item: item[1] + item[2] / 2):
        middle = word[1] + word[2] / 2
        if rows and abs(middle - (rows[-1][0][1] + rows[-1][0][2] / 2)) < max(10, rows[-1][0][2] * 0.5):
            rows[-1].append(word)
        else:
            rows.append([word])
    return [Row(min(word[0] for word in row), [word[3] for word in sorted(row)]) for row in rows]


def page_rows(page: Image.Image) -> list[list[Row]]:
    """The rows of every column of a key page, left to right."""
    edges = column_edges(page)
    return [column_rows(page.crop((left, 0, right, page.height))) for left, right in zip(edges, edges[1:])]


def page_headings(pdf_path: Path, page_number: int) -> list[int]:
    """Unit numbers of the "Unit N" headings on one key page, in reading order (run in a
    worker process)."""
    return [int(match.group(1)) for rows in page_rows(render_page(pdf_path, page_number))
            for row in rows for match in UNIT_HEADING.finditer(" ".join(row.words))]


def answer_ranges(headings: list[tuple[int, list[int]]], units_count: int) -> dict[int, tuple[int, int]]:
    """{unit: (first, last page number)} of the key pages that hold each unit's answers.

    headings: [(page number, unit headings on it)] for the key pages in order. A unit runs
    from the page of its heading to the page of the next found heading (the next unit
    often starts in the middle of a page). Headings that break the order are misreads. A
    unit whose heading OCR missed gets the pages between its neighbours' headings."""
    starts: dict[int, int] = {}
    current = 0
    for page_number, units in headings:
        for unit in units:
            if current < unit <= units_count:
                starts[unit], current = page_number, unit
    first_page, last_page = headings[0][0], headings[-1][0]
    ranges = {}
    for unit in range(1, units_count + 1):
        earlier = [found for found in starts if found <= unit]
        later = [found for found in starts if found > unit]
        start = starts[max(earlier)] if earlier else first_page
        ranges[unit] = (start, starts[min(later)] if later else last_page)
    return ranges
