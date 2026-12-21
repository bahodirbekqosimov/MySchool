"""Find the track labels on a book page image (a coloured or dark box with a speaker icon
and a code such as "1.4") and read the possible codes. Used by importers/hotspots.py.

Colour labels are found by importers/ocr_pages.find_label_boxes; the black-and-white
Workbook scans have dark grey labels, found here as filled dark areas.
"""
import re
from pathlib import Path

from PIL import Image, ImageFilter, ImageOps

from importers.ocr_pages import connected_boxes, find_label_boxes, label_to_black_on_white, run_tesseract

# Overlapping matches, so "4.1.7" (speaker icon read as "4.") gives "4.1" and "1.7".
CODE = re.compile(r"(?=(\d+)[.,](\d{1,2}))")
SCALE_UP = 3  # label digits are ~15 px high in the page images; Tesseract wants bigger
GRID = 4  # dark areas are joined on a 4x smaller grid (fast enough in pure Python)
ICON_SHARE = 0.35  # the speaker icon fills about the left third of a label

Box = tuple[int, int, int, int]


def find_dark_boxes(page: Image.Image) -> list[Box]:
    """Boxes of filled dark areas with the size of a track label. An opening (erode, then
    dilate) removes thin dark strokes such as letters, so mostly filled boxes stay."""
    dark = page.convert("L").point(lambda value: 255 if value < 110 else 0)
    solid = dark.filter(ImageFilter.MinFilter(5)).filter(ImageFilter.MaxFilter(5))
    small = solid.resize((page.width // GRID, page.height // GRID), Image.Resampling.BOX)
    boxes = []
    for x0, y0, x1, y1 in connected_boxes(small.point(lambda value: 1 if value > 100 else 0)):
        box = (x0 * GRID, y0 * GRID, x1 * GRID, y1 * GRID)
        width, height = box[2] - box[0], box[3] - box[1]
        if 16 <= height <= 56 and 32 <= width <= 160:
            boxes.append(box)
    return boxes


def read_codes(gray: Image.Image, box: Box, valid: set[str]) -> list[str]:
    """The codes from `valid` that the label box can mean, best first.

    The part right of the speaker icon is read first: the icon is often read as a digit
    ("41.5" for "1.5"). The whole box is read when that part gives no valid code, e.g.
    when it cut off the first digit of "10.1"."""
    x0, y0, x1, y1 = box
    for left in (x0 + int((x1 - x0) * ICON_SHARE), x0):
        crop = gray.crop((max(left - 4, 0), max(y0 - 4, 0), x1 + 4, y1 + 4))
        crop = crop.resize((crop.width * SCALE_UP, crop.height * SCALE_UP), Image.Resampling.LANCZOS)
        image = ImageOps.expand(label_to_black_on_white(crop), 20, fill=255)
        text = run_tesseract(image, "--psm", "7", "-c", "tessedit_char_whitelist=0123456789.")
        codes = [code for code in codes_from_text(text) if code in valid]
        if codes:
            return codes
    return []


def codes_from_text(text: str) -> list[str]:
    """Every track code OCR text can mean: "41.5" -> ["41.5", "1.5"], "4.1.7" -> also "1.7"."""
    codes = []
    for unit, track in CODE.findall(text):
        codes += [f"{int(unit[start:])}.{int(track)}" for start in range(len(unit))]
    return list(dict.fromkeys(codes))  # without repeats, in order


def looks_like_label(gray: Image.Image, box: Box) -> bool:
    """Cheap check before OCR: label size, and some white (the code) inside a filled box."""
    width, height = box[2] - box[0], box[3] - box[1]
    if not (16 <= height <= 48 and 36 <= width <= 140):
        return False
    histogram = gray.crop(box).histogram()
    white_share = sum(histogram[200:]) / max(sum(histogram), 1)
    return 0.04 <= white_share <= 0.6


def overlaps(first: Box, second: Box) -> bool:
    """True when two boxes share any area."""
    return first[0] < second[2] and second[0] < first[2] and first[1] < second[3] and second[1] < first[3]


def page_labels(image_path: Path, valid: set[str]) -> tuple[tuple[int, int], list[tuple[Box, list[str]]]]:
    """Return (page size, [(label box, codes from `valid` it can mean)]) for one page image."""
    page = Image.open(image_path).convert("RGB")
    gray = page.convert("L")
    boxes = find_label_boxes(page)
    boxes += [box for box in find_dark_boxes(page) if not any(overlaps(box, other) for other in boxes)]
    labels = []
    for box in boxes:
        if not looks_like_label(gray, box):
            continue
        codes = read_codes(gray, box, valid)
        if codes:
            labels.append((box, codes))
    return page.size, labels
