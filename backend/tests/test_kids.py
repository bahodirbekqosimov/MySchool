"""Tests for the Kids (Family and Friends) importers: units, track files, video titles, resources."""
from importers.kids_catalog import KIDS_BOOKS, KIDS_FIRST_TRACKS, KIDS_TRACK_COUNTS
from importers.kids_media import track_file_name, track_unit
from importers.kids_resources import read_resources
from importers.kids_units import kids_units
from importers.kids_videos import FILM_TITLES, VIDEO_FILES


def test_track_file_names_count_the_earlier_levels():
    """A repeated file name gets the number of earlier levels that have the same track."""
    assert track_file_name("kids-starter", 5) == "Track005.mp3"
    assert track_file_name("kids-1", 5) == "Track005 (1).mp3"
    assert track_file_name("kids-1", 126) == "Track126.mp3"  # Starter has only 125 tracks
    assert track_file_name("kids-6", 118) == "Track118 (5).mp3"  # level 5 has only 117


def test_every_track_has_its_own_file():
    """No two of the 977 tracks are read from the same file."""
    names = [track_file_name(level, number) for level, count in KIDS_TRACK_COUNTS.items()
             for number in range(1, count + 1)]
    assert len(names) == len(set(names)) == 977


def test_track_unit():
    """Tracks are numbered in page order, so the number alone tells the unit."""
    assert track_unit("kids-1", 9) == 0
    assert track_unit("kids-1", 10) == 1
    assert track_unit("kids-1", 164) == 16  # Culture


def test_units_follow_each_other_without_gaps():
    """Units are numbered 0, 1, 2 ... and each one starts on the page after the one before it."""
    for book_id, _, part, _ in KIDS_BOOKS:
        units = kids_units(book_id)
        assert [unit[0] for unit in units] == list(range(len(units)))
        assert all(first <= last for _, _, first, last in units)
        ends_before = [(left[3], right[2]) for left, right in zip(units, units[1:])]
        assert all(end + 1 == start for end, start in ends_before)
        if part == "cb":
            assert len(units) == len(KIDS_FIRST_TRACKS[book_id.removesuffix("-cb")])


def test_every_film_has_a_title():
    """There are exactly as many titles as Skills Time! and Fluency Time! films."""
    for level, kind, _, count in VIDEO_FILES:
        assert len(FILM_TITLES[level, kind][1]) == count


def test_resource_list_is_complete():
    """The CSV lists all 349 PDFs once, each with a title and with units that its book has."""
    resources = read_resources()
    assert len(resources) == 349
    assert len({item["source_file"] for item in resources}) == len({item["file_path"] for item in resources}) == 349
    last_units = {book_id: kids_units(book_id)[-1][0] for book_id in {item["book_id"] for item in resources}}
    for item in resources:
        assert item["title"] and len(item["kind"]) <= 20
        if item["first_unit"] is not None:
            assert 0 <= item["first_unit"] <= item["last_unit"] < last_units[item["book_id"]]
