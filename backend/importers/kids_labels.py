"""Find the track labels on a Kids Class Book page image: a red CD icon with a small red
track number to its right ("Listen and chant. (CD) 15"). Used by importers/hotspots.py."""
import re
from pathlib import Path

from PIL import Image, ImageChops, ImageOps

from importers.ocr_pages import connected_boxes, run_tesseract

GRID = 3  # red dots are joined on a 3x smaller grid, so the thin lines of the icon stay together
# (scale, Tesseract page mode) of each reading try; the digits are only ~16 px high
OCR_TRIES = ((5, "7"), (3, "8"), (5, "13"))
NUMBER_WIDTH = 75  # the number (up to 3 digits) ends within this many pixels after the icon

Box = tuple[int, int, int, int]


def red_mask(page: Image.Image) -> Image.Image:
    """White where the page has the red of the CD labels, black elsewhere."""
    red, green, blue = page.split()
    strong = red.point(lambda value: 255 if value > 140 else 0)
    # The limits are low because WebP makes thin red lines paler than the red they had.
    over_green = ImageChops.subtract(red, green).point(lambda value: 255 if value > 40 else 0)
    over_blue = ImageChops.subtract(red, blue).point(lambda value: 255 if value > 35 else 0)
    return ImageChops.multiply(ImageChops.multiply(strong, over_green), over_blue)


def find_icons(mask: Image.Image) -> list[Box]:
    """Boxes of the CD icons: round, 26-48 px, partly filled red shapes."""
    small = mask.resize((mask.width // GRID, mask.height // GRID), Image.Resampling.BOX)
    icons = []
    for x0, y0, x1, y1 in connected_boxes(small.point(lambda value: 1 if value > 40 else 0)):
        box = (x0 * GRID, y0 * GRID, x1 * GRID, y1 * GRID)
        width, height = box[2] - box[0], box[3] - box[1]
        if not (24 <= width <= 51 and 24 <= height <= 51 and abs(width - height) <= 8):
            continue
        red_share = mask.crop(box).histogram()[255] / (width * height)
        if 0.12 <= red_share <= 0.75:
            icons.append(box)
    return icons


def read_numbers(gray: Image.Image, mask: Image.Image, icon: Box) -> tuple[list[str], Box] | None:
    """The numbers the label right of the icon can mean (longest first) and the box of the
    whole label, or None when nothing number-like stands there."""
    x0, y0, x1, y1 = icon
    area = (x1 + 2, y0, min(x1 + NUMBER_WIDTH, mask.width), y1)
    if area[2] - area[0] < 10:  # at the page edge: no room for a number
        return None
    found = mask.crop(area).getbbox()
    # In a real label the digits start just right of the icon, at the middle of its height.
    if found is None or not (2 <= found[0] <= 16 and 8 <= found[1] <= 24 and 10 <= found[3] - found[1] <= 24):
        return None
    digits = gray.crop((area[0] + found[0] - 2, y0 + found[1] - 2, area[0] + found[2] + 2, y0 + found[3] + 2))
    texts = set()
    for scale, mode in OCR_TRIES:  # Tesseract drops a digit now and then, but not in every try
        big = digits.resize((digits.width * scale, digits.height * scale), Image.Resampling.LANCZOS)
        image = ImageOps.expand(ImageOps.autocontrast(big), 30, fill=255)
        texts.add(run_tesseract(image, "--psm", mode, "-c", "tessedit_char_whitelist=0123456789").strip())
    numbers = {str(int(text)) for text in texts if re.fullmatch(r"\d{1,3}", text)}
    if numbers & {"1", "11"}:
        numbers.add("111")  # Tesseract always loses a 1 here; the caller knows if 111 fits the page
    return sorted(numbers, key=len, reverse=True), (x0, y0, area[0] + found[2], y1)


def kids_page_labels(image_path: Path, valid: set[str]) -> tuple[tuple[int, int], list[tuple[Box, list[str]]]]:
    """Return (page size, [(label box, track numbers from `valid` it can mean, best first)])
    for one page image, like page_labels.page_labels does for the Headway books."""
    page = Image.open(image_path).convert("RGB")
    gray, mask = page.convert("L"), red_mask(page)
    labels = []
    for icon in find_icons(mask):
        found = read_numbers(gray, mask, icon)
        numbers = [number for number in found[0] if number in valid] if found else []
        if numbers:
            labels.append((found[1], numbers))
    return page.size, labels
