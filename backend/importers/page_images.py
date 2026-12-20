"""Make one book page image: render a PDF page to WebP and read the page number printed
in its footer. Also turns the (sometimes missing or misread) numbers of a whole book into
a clean printed page number for every PDF page."""
import re
import subprocess
import tempfile
from collections import Counter
from pathlib import Path

from PIL import Image, ImageOps

from importers.ocr_pages import run_tesseract

PAGE_WIDTH = 1600  # px; the scans are about 1536 px wide, so more would not be sharper
WEBP_QUALITY = 75
FOOTER_SHARE = 0.16  # the footer with the page number is in the bottom 16% of the page
PAGE_NUMBER = re.compile(r"\d{1,3}")
NEIGHBOURS = 6  # pages on each side that vote on the offset
# PDF index - printed number stays in this range: extra covers make it positive, a scan
# that starts after the first printed pages makes it negative.
MIN_OFFSET, MAX_OFFSET = -10, 40


def render_page_image(pdf_path: Path, index: int, target: Path) -> tuple[int, int, int | None]:
    """Render PDF page `index` (from 1) to `target` as WebP unless it is already there.

    Returns (width, height, page number read from the footer or None).
    """
    with tempfile.TemporaryDirectory() as folder:
        prefix = Path(folder) / "page"
        subprocess.run(["pdftoppm", "-f", str(index), "-l", str(index), "-scale-to-x", str(PAGE_WIDTH),
                        "-scale-to-y", "-1", "-png", "-singlefile", str(pdf_path), str(prefix)], check=True)
        image = Image.open(f"{prefix}.png").convert("RGB")
    if not target.exists():
        target.parent.mkdir(parents=True, exist_ok=True)
        image.save(target, "WEBP", quality=WEBP_QUALITY, method=4)
    return image.width, image.height, read_page_number(image)


def read_page_number(image: Image.Image) -> int | None:
    """Return the page number printed in the footer, or None.

    The footer is the lowest text line of the page and looks like "14 Unit 1 • Hello" or
    "Unit 1 • Hello 15", so the number is its first or last word. Scans have different
    bottom margins, so the bottom part of the page is searched line by line from below.
    The strip is read as it is and with stronger contrast (coloured corners).
    """
    strip = image.crop((0, int(image.height * (1 - FOOTER_SHARE)), image.width, image.height)).convert("L")
    contrast = ImageOps.autocontrast(strip).point(lambda value: 255 if value > 150 else 0)
    for version in (strip, contrast):
        for line in reversed(run_tesseract(version, "--psm", "6").splitlines()):
            words = line.split()
            if len(words) < 2:
                continue
            if PAGE_NUMBER.fullmatch(words[0]):
                return int(words[0])
            if PAGE_NUMBER.fullmatch(words[-1]):
                return int(words[-1])
    return None


def assign_page_numbers(detected: list[int | None]) -> list[int | None]:
    """Turn the numbers read from each PDF page (index 1..n) into clean page numbers.

    OCR misses or misreads some footers, so every page takes the offset (index - number)
    that most readable pages around it agree on. Pages before page 1 (covers) get None.
    """
    offsets = {index: index - number for index, number in enumerate(detected, start=1)
               if number is not None and MIN_OFFSET <= index - number <= MAX_OFFSET}
    pages: list[int | None] = []
    for index in range(1, len(detected) + 1):
        votes = [offsets[near] for near in range(index - NEIGHBOURS, index + NEIGHBOURS + 1) if near in offsets]
        if not votes:
            pages.append(None)
            continue
        page = index - Counter(votes).most_common(1)[0][0]
        pages.append(page if page >= 1 else None)
    return pages
