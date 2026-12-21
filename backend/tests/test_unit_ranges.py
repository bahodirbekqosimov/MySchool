"""Tests for finding unit page ranges from page footers (importers/unit_ranges.py)."""
from importers.unit_ranges import footer_unit, has_phrase, keep_in_order, unit_ranges


def test_footer_unit_reads_number_and_title():
    assert footer_unit(["14 Unit 1 • Hello!"], 12) == (1, "hello")
    assert footer_unit(["Unit 2 - Work and family life 13"], 12) == (2, "work and family life")
    assert footer_unit(["some text", "Umit 3 + Where's Maria? 25"], 12) == (3, "wheres maria")
    assert footer_unit(["Writing 101"], 12) is None
    assert footer_unit(["Unit 15 • Too far 99"], 12) is None


def test_keep_in_order_drops_misread_units():
    assert keep_in_order({1: 1, 2: 1, 3: 7, 4: 1, 5: 2}) == {1: 1, 2: 1, 4: 1, 5: 2}


def test_has_phrase_needs_the_words_together():
    assert has_phrase("nice to meet you", "Unit 1 Nice to meet yon! 11")
    assert not has_phrase("your world", "Look at your photos of the world")


def test_unit_ranges_fills_openers_banners_and_last_page():
    footers = {
        1: ["Contents 3"], 2: ["4 Videos"],
        3: ["Unit 1 • Hello! 5"], 4: ["6 Unit 1 • Hello!"],
        5: ["Watch the video Use your Workbook 7"],  # end-of-unit banner: last page of unit 1
        6: ["8"],  # opening page of unit 2: only the page number
        7: ["Unit 2 • Your world 9"], 8: ["10 Unit 2 • Your world"],
        9: ["11"], 10: ["Writing 12"],
    }
    tops = {2: "Hello! Videos", 5: "Hello again", 6: "Your world 2 STARTER"}
    ranges = unit_ranges(footers, 12, lambda index: tops.get(index, ""))
    # Unit 1 does not take the videos page; unit 2 takes its opening page and ends on an
    # even page count (6-9).
    assert ranges == {1: (3, 5), 2: (6, 9)}
