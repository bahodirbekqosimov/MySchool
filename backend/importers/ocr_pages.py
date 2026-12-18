"""OCR helpers for scanned audioscript pages: render a PDF page, find the coloured track
labels (e.g. a purple box with white "3.10"), read them, and read the normal text lines.

Tesseract does not see the labels in the normal pass (white text on a coloured box), so
they are found by colour, cut out, turned into black-on-white and read one by one.
"""
import csv
import io
import os
import re
import subprocess
import tempfile
from collections import deque
from dataclasses import dataclass
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter, ImageOps

RENDER_DPI = 200  # the scans are low resolution; 200 dpi gives Tesseract big enough letters
LABEL_CODE = re.compile(r"(?<![\d.])(\d{1,2})[.,](\d{1,2})(?![\d])")
# One Tesseract thread per process, because we OCR several pages in parallel.
TESSERACT_ENV = {**os.environ, "OMP_THREAD_LIMIT": "1"}


@dataclass
class Line:
    """One OCR text line with its box in page pixels."""

    x0: int
    y0: int
    x1: int
    y1: int
    text: str


@dataclass
class Label:
    """A track label found on the page, e.g. code '3.10'."""

    x0: int
    y0: int
    x1: int
    y1: int
    code: str


def render_page(pdf_path: Path, page_number: int) -> Image.Image:
    """Render one PDF page (1-based) to an RGB image."""
    with tempfile.TemporaryDirectory() as folder:
        prefix = Path(folder) / "page"
        subprocess.run(["pdftoppm", "-f", str(page_number), "-l", str(page_number), "-r", str(RENDER_DPI),
                        "-png", "-singlefile", str(pdf_path), str(prefix)], check=True)
        return Image.open(f"{prefix}.png").convert("RGB")


def find_label_boxes(page: Image.Image) -> list[tuple[int, int, int, int]]:
    """Return boxes of filled coloured areas that have the size of a track label."""
    hsv = page.convert("HSV")
    coloured = hsv.getchannel("S").point(lambda v: 255 if v > 90 else 0)
    not_white = hsv.getchannel("V").point(lambda v: 255 if v < 200 else 0)
    mask = Image.composite(coloured, Image.new("L", page.size, 0), not_white)
    # Labels are filled boxes, so the share of coloured pixels around them is high;
    # coloured headings ("Unit 3") are thin letters and fall below the threshold.
    dense = mask.filter(ImageFilter.BoxBlur(6)).point(lambda v: 255 if v > 120 else 0)
    scale = 4
    small = dense.resize((page.width // scale, page.height // scale), Image.Resampling.BOX)
    boxes = []
    for x0, y0, x1, y1 in connected_boxes(small.point(lambda v: 1 if v > 100 else 0)):
        box = (x0 * scale, y0 * scale, x1 * scale, y1 * scale)
        width, height = box[2] - box[0], box[3] - box[1]
        if 15 <= height <= 90 and 30 <= width <= 400:
            boxes.append(box)
    return boxes


def connected_boxes(grid: Image.Image) -> list[tuple[int, int, int, int]]:
    """Bounding boxes (x0, y0, x1, y1) of connected non-zero areas in a small 0/1 image."""
    width, height = grid.size
    pixels = grid.load()
    seen: set[tuple[int, int]] = set()
    boxes = []
    for start_y in range(height):
        for start_x in range(width):
            if not pixels[start_x, start_y] or (start_x, start_y) in seen:
                continue
            queue = deque([(start_x, start_y)])
            seen.add((start_x, start_y))
            x0 = x1 = start_x
            y0 = y1 = start_y
            while queue:
                x, y = queue.popleft()
                x0, x1, y0, y1 = min(x0, x), max(x1, x), min(y0, y), max(y1, y)
                for nx, ny in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                    if 0 <= nx < width and 0 <= ny < height and pixels[nx, ny] and (nx, ny) not in seen:
                        seen.add((nx, ny))
                        queue.append((nx, ny))
            boxes.append((x0, y0, x1 + 1, y1 + 1))
    return boxes


def run_tesseract(image: Image.Image, *args: str) -> str:
    """Run Tesseract on an image and return its stdout."""
    buffer = io.BytesIO()
    image.save(buffer, format="PNG")
    result = subprocess.run(["tesseract", "stdin", "stdout", *args], input=buffer.getvalue(),
                            capture_output=True, env=TESSERACT_ENV, check=True)
    return result.stdout.decode("utf-8", errors="replace")


def label_to_black_on_white(crop: Image.Image) -> Image.Image:
    """Turn a label crop (white digits on a coloured box) into black digits on white.

    Bright pixels become black, except the white page around the box: those touch the
    crop's edge, so they are flood-filled back to white. Without this, a few pixels of
    page margin in the crop become a black frame and Tesseract reads nothing.
    """
    image = crop.point(lambda v: 0 if v > 170 else 255)
    width, height = image.size
    edge = [(x, y) for x in range(width) for y in (0, height - 1)]
    edge += [(x, y) for y in range(height) for x in (0, width - 1)]
    for point in edge:
        if image.getpixel(point) == 0:
            ImageDraw.floodfill(image, point, 255)
    return image


def read_label(gray: Image.Image, box: tuple[int, int, int, int]) -> str | None:
    """OCR one label box and return its track code ('3.10'), or None."""
    # A few extra pixels make sure the box is not cut through a digit.
    x0, y0, x1, y1 = box
    crop = gray.crop((max(x0 - 6, 0), max(y0 - 6, 0), x1 + 6, y1 + 6))
    # Try the cleaned crop first; fall back to a plain black/white version.
    for image in (label_to_black_on_white(crop), crop.point(lambda v: 0 if v > 170 else 255)):
        text = run_tesseract(ImageOps.expand(image, 12, fill=255), "--psm", "7")
        matches = LABEL_CODE.findall(text)
        if matches:
            unit, track = matches[-1]
            return f"{int(unit)}.{int(track)}"
    return None


def find_columns(gray: Image.Image) -> list[tuple[int, int]]:
    """Return the x ranges of the three text columns of an audioscript page.

    The gutters are found as empty vertical strips near the place where the book's
    3-column template puts them (about 36% and 65% of the width). Looking only near
    those places avoids mistaking the gap after item numbers ("5  A ...") for a gutter.
    """
    width, height = gray.size
    band = gray.crop((0, int(height * 0.08), width, int(height * 0.94)))
    ink = band.point(lambda v: 255 if v < 140 else 0).resize((width, 1), Image.Resampling.BOX).tobytes()
    empty_runs = []  # (start, end) of x ranges with (almost) no ink
    run_start = None
    for x, value in enumerate(ink):
        if value < 2 and run_start is None:
            run_start = x
        elif value >= 2 and run_start is not None:
            if x - run_start >= 15:
                empty_runs.append((run_start, x))
            run_start = None
    gutters = []
    for expected in (0.36 * width, 0.655 * width):
        near = [run for run in empty_runs if abs((run[0] + run[1]) / 2 - expected) < 0.06 * width]
        best = min(near, key=lambda run: abs((run[0] + run[1]) / 2 - expected), default=None)
        gutters.append(int((best[0] + best[1]) / 2) if best else int(expected))
    return [(0, gutters[0]), (gutters[0], gutters[1]), (gutters[1], width)]


def read_column_lines(gray: Image.Image, column: tuple[int, int]) -> list[Line]:
    """OCR one column (as a single column of text) and return its lines in page pixels."""
    x_offset = column[0]
    tsv = run_tesseract(gray.crop((column[0], 0, column[1], gray.height)), "--psm", "4", "tsv")
    lines: dict[tuple[str, str, str], list[dict]] = {}
    for row in csv.DictReader(io.StringIO(tsv), delimiter="\t", quoting=csv.QUOTE_NONE):
        if row["level"] == "5" and row["text"].strip():
            lines.setdefault((row["block_num"], row["par_num"], row["line_num"]), []).append(row)
    result = []
    for words in lines.values():
        x0 = min(int(w["left"]) for w in words) + x_offset
        y0 = min(int(w["top"]) for w in words)
        x1 = max(int(w["left"]) + int(w["width"]) for w in words) + x_offset
        y1 = max(int(w["top"]) + int(w["height"]) for w in words)
        result.append(Line(x0, y0, x1, y1, " ".join(w["text"] for w in words)))
    return sorted(result, key=lambda line: line.y0)


def ocr_page(pdf_path: Path, page_number: int) -> tuple[int, list[list[Label]], list[list[Line]]]:
    """OCR one audioscript page.

    Returns (page_number, labels per column, lines per column). Label boxes are painted
    white before the text pass so their white-on-colour digits do not become junk text.
    """
    page = render_page(pdf_path, page_number)
    gray = page.convert("L")
    labels = []
    for box in find_label_boxes(page):
        code = read_label(gray, box)
        if code:
            labels.append(Label(*box, code=code))
        gray.paste(255, (box[0] - 4, box[1] - 4, box[2] + 4, box[3] + 4))
    columns = find_columns(gray)
    labels_by_column: list[list[Label]] = [[] for _ in columns]
    for label in labels:
        center = (label.x0 + label.x1) / 2
        index = next(i for i, (x0, x1) in enumerate(columns) if x0 <= center < x1 or i == len(columns) - 1)
        labels_by_column[index].append(label)
    lines_by_column = [read_column_lines(gray, column) for column in columns]
    return page_number, labels_by_column, lines_by_column
