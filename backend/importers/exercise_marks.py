"""Find exercise numbers on Student's Book page images and link them to exercises.

Exercise numbers are bold coloured digits at the start of an exercise ("2 ◀1.4 Listen
and ..."); item numbers inside an exercise are black, so colour tells them apart. The
digits of a page are then matched to the unit's exercises (see place_page). Used by
importers/hotspots.py.
"""
from pathlib import Path
from typing import Callable

from PIL import Image, ImageOps

from app.models.content import Book, Exercise, Page
from importers.ocr_pages import connected_boxes, run_tesseract

GRID = 2  # coloured areas are joined on a 2x smaller grid (pure Python, so not full size)
NEAR_LABEL = 90  # px: a digit this close left of a track label is that exercise's number

Box = tuple[int, int, int, int]


def coloured_mask(page: Image.Image) -> Image.Image:
    """255 where the page is clearly coloured (not white, grey or black), else 0."""
    hsv = page.convert("HSV")
    saturated = hsv.getchannel("S").point(lambda value: 255 if value > 90 else 0)
    not_white = hsv.getchannel("V").point(lambda value: 255 if 60 < value < 235 else 0)
    return Image.composite(saturated, Image.new("L", page.size, 0), not_white)


def read_digit(mask: Image.Image, box: Box) -> int | None:
    """OCR a coloured digit (or two) from the mask; None unless it reads as a number 1-20."""
    x0, y0, x1, y1 = box
    crop = ImageOps.invert(mask.crop((x0 - 6, y0 - 6, x1 + 6, y1 + 6)))
    crop = ImageOps.expand(crop.resize((crop.width * 3, crop.height * 3)), 20, fill=255)
    text = run_tesseract(crop, "--psm", "8").strip()
    return int(text) if text.isdigit() and 1 <= int(text) <= 20 else None


def page_digits(image_path: Path, label_boxes: list[Box]) -> list[tuple[Box, int]]:
    """Coloured digits of exercise-number size that start a line, with their number."""
    page = Image.open(image_path).convert("RGB")
    mask = coloured_mask(page)
    gray = page.convert("L")
    small = mask.resize((page.width // GRID, page.height // GRID), Image.Resampling.BOX)
    digits = []
    for x0, y0, x1, y1 in connected_boxes(small.point(lambda value: 1 if value > 100 else 0)):
        box = (x0 * GRID, y0 * GRID, x1 * GRID, y1 * GRID)
        width, height = box[2] - box[0], box[3] - box[1]
        if not (16 <= height <= 38 and 3 <= width <= 44) or box[0] < 12:  # a thin "1" is ~4 px wide
            continue
        if box[1] > page.height * 0.93 or box[3] < page.height * 0.04:
            continue  # the page number in the footer corner, or the page top
        if any(box[0] < label[2] and label[0] < box[2] and box[1] < label[3] and label[1] < box[3]
               for label in label_boxes):
            continue  # part of a track label
        # A number starts a line: nothing coloured or dark just left of it.
        left = (max(box[0] - 26, 0), box[1], box[0] - 3, box[3])
        if mask.crop(left).getbbox() or gray.crop(left).point(lambda v: 255 if v < 110 else 0).getbbox():
            continue
        number = read_digit(mask, box)
        if number is not None:
            digits.append((box, number))
    return digits


def next_to_label(box: Box, number: int, page: Page, size: tuple[int, int],
                  exercises_of_track: dict[str, list[Exercise]], placed: set[int]) -> Exercise | None:
    """The exercise whose track label is just right of the digit (a listening exercise)."""
    width, height = size
    for mark in page.track_marks or []:
        label_left = mark["x"] * width / 100
        label_middle = (mark["y"] + mark["h"] / 2) * height / 100
        if 0 <= label_left - box[2] <= NEAR_LABEL and abs(label_middle - (box[1] + box[3]) / 2) <= 15:
            return next((exercise for exercise in exercises_of_track.get(mark["id"], [])
                         if exercise.number == number and exercise.id not in placed), None)
    return None


def in_book_order(ordered: list[Exercise], pointer: int, number: int, printed: int,
                  placed: set[int]) -> Exercise | None:
    """The next free exercise with this number whose section starts on this page or up to
    3 pages before; searched forward from the pointer, then backward (boxes such as
    Grammar Spot are printed out of the Teacher's Book order)."""
    def fits(exercise: Exercise) -> bool:
        return exercise.number == number and exercise.id not in placed \
            and exercise.page is not None and printed - 3 <= exercise.page <= printed
    forward = next((exercise for exercise in ordered[pointer:] if fits(exercise)), None)
    return forward or next((exercise for exercise in reversed(ordered[:pointer]) if fits(exercise)), None)


def exercise_marks(book: Book, pages: list[Page], scans: list[tuple],
                   page_unit: Callable[[int | None, list], int | None]) -> int:
    """Link the digits found on each unit page to the book's exercises and store them in
    page.exercise_marks ([{"id", "x", "y"}] in % of the page). Returns how many were placed.

    scans holds (page size, track labels, digits) per page. Digits are taken in reading
    order (left column, then right column, each from the top)."""
    ordered_by_unit = {unit.number: [exercise for section in unit.sections for exercise in section.exercises]
                       for unit in book.units}
    exercises_of_track: dict[str, list[Exercise]] = {}
    for exercises in ordered_by_unit.values():
        for exercise in exercises:
            for track in exercise.tracks:
                exercises_of_track.setdefault(track.code, []).append(exercise)
    placed: set[int] = set()
    pointers = {unit: 0 for unit in ordered_by_unit}
    for page, (size, _, digits) in zip(pages, scans):
        unit = page_unit(page.page, book.units)
        marks: list[dict] = []
        page.exercise_marks = marks
        if unit is None:
            continue
        ordered, width, height = ordered_by_unit[unit], size[0], size[1]
        for box, number in sorted(digits, key=lambda item: (item[0][0] >= width / 2, item[0][1])):
            exercise = next_to_label(box, number, page, size, exercises_of_track, placed) \
                or in_book_order(ordered, pointers[unit], number, page.page, placed)
            if exercise is None:
                continue
            placed.add(exercise.id)
            pointers[unit] = max(pointers[unit], ordered.index(exercise) + 1)
            marks.append({"id": exercise.id, "x": round(100 * (box[0] + box[2]) / 2 / width, 1),
                                        "y": round(100 * (box[1] + box[3]) / 2 / height, 1)})
    return len(placed)
