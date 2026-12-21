"""Tests for the page hotspot helpers (importers/page_labels.py, exercise_marks.py, hotspots.py)."""
from types import SimpleNamespace

from importers.exercise_marks import in_book_order, next_to_label
from importers.hotspots import page_unit, track_marks
from importers.page_labels import codes_from_text


def make_exercise(exercise_id: int, number: int, page: int, codes: tuple[str, ...] = ()) -> SimpleNamespace:
    """A stand-in for an Exercise row with only the fields the helpers use."""
    return SimpleNamespace(id=exercise_id, number=number, page=page,
                           tracks=[SimpleNamespace(code=code) for code in codes])


def test_codes_from_text_drops_the_speaker_icon():
    assert codes_from_text("41.5") == ["41.5", "1.5"]
    assert "1.7" in codes_from_text("4.1.7")
    assert codes_from_text("no code") == []


def test_track_marks_keeps_known_codes_in_percent():
    labels = [((160, 1080, 224, 1108), ["41.4", "1.4"]), ((10, 10, 70, 38), ["9.9"])]
    assert track_marks((1600, 2000), labels, {"1.4"}) == [{"id": "1.4", "x": 10.0, "y": 54.0, "w": 4.0, "h": 1.4}]


def test_page_unit_uses_printed_ranges():
    units = [SimpleNamespace(number=1, first_page=10, last_page=19),
             SimpleNamespace(number=2, first_page=20, last_page=29)]
    assert page_unit(20, units) == 2
    assert page_unit(5, units) is None and page_unit(None, units) is None


def test_in_book_order_goes_forward_then_back():
    ordered = [make_exercise(1, 1, 10), make_exercise(2, 2, 10), make_exercise(3, 1, 11), make_exercise(4, 2, 11)]
    assert in_book_order(ordered, 0, 2, 11, set()).id == 2  # forward from the pointer
    assert in_book_order(ordered, 3, 1, 10, {3}).id == 1  # backward, same page, when the one ahead is used
    assert in_book_order(ordered, 3, 1, 11, {3}) is None  # never one left over from an earlier page
    assert in_book_order(ordered, 0, 2, 20, set()) is None  # its section starts too far back


def test_next_to_label_links_the_listening_exercise():
    page = SimpleNamespace(track_marks=[{"id": "1.5", "x": 53.5, "y": 53.4, "w": 4.0, "h": 1.4}])
    listening = make_exercise(7, 3, 11, ("1.5",))
    found = next_to_label((824, 1078, 840, 1102), 3, page, (1600, 2017), {"1.5": [listening]}, set())
    assert found is listening


def test_answer_ranges_fill_a_missed_heading():
    from importers.workbook_key import answer_ranges
    # Page 85 has units 1 and 2, the heading of unit 4 was not read, 99 is a misread.
    headings = [(85, [1, 2]), (86, [3]), (87, []), (88, [99, 5]), (89, [])]
    assert answer_ranges(headings, 5) == {1: (85, 85), 2: (85, 86), 3: (86, 88), 4: (86, 88), 5: (88, 89)}
