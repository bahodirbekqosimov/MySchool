"""Tests for turning OCR'd footer numbers into clean page numbers."""
from importers.page_images import assign_page_numbers


def test_missing_and_misread_numbers_are_fixed_by_neighbours():
    # PDF pages 1-2 are covers, page 3 is printed page 1. OCR missed some and misread one.
    detected = [None, None, 1, None, 3, 4, 7, 6, None, 8, 9, None]
    assert assign_page_numbers(detected) == [None, None, 1, 2, 3, 4, 5, 6, 7, 8, 9, 10]


def test_scan_that_starts_later_than_page_one():
    # The PDF lost its first two printed pages: PDF page 1 shows printed page 3.
    detected = [3, None, 5, 6, None, 8]
    assert assign_page_numbers(detected) == [3, 4, 5, 6, 7, 8]


def test_no_numbers_at_all():
    assert assign_page_numbers([None, None]) == [None, None]
