"""Tests for the audio of MySchool's reading books: the CSV with the stories and the import."""
from app.db import SessionLocal
from app.models.content import Book, Page, Track
from importers import reading_audio

STORIES_PER_BOOK = {"beginner-rb": 72, "beginner-plus-rb": 39, "elementary-rb": 40}
WITHOUT_AUDIO = {("beginner-plus-rb", 19)}  # Sammy Seal: the file reads another story


def test_csv_lists_every_story_once():
    """Every story of the three books is there once, in order, with its own audio file."""
    stories = reading_audio.read_stories()
    assert set(stories) == set(STORIES_PER_BOOK) == set(reading_audio.AUDIO_FOLDERS)
    for book_id, items in stories.items():
        assert [story["number"] for story in items] == [
            number for number in range(1, STORIES_PER_BOOK[book_id] + 1) if (book_id, number) not in WITHOUT_AUDIO]
        assert len({story["file"] for story in items}) == len(items)


def test_marks_are_on_story_pages():
    """Stories start on the even pages (the odd ones are worksheets) and marks stay on the page."""
    for items in reading_audio.read_stories().values():
        assert all(story["page_index"] % 2 == 0 for story in items)
        for mark in (story["mark"] for story in items):
            assert mark["x"] >= 0 and mark["y"] >= 0 and mark["w"] > 0 and mark["h"] > 0
            assert mark["x"] + mark["w"] <= 100 and mark["y"] + mark["h"] <= 100


def test_import_makes_tracks_without_units_and_places_marks(tmp_path, monkeypatch):
    """Importing twice gives the same tracks (no unit) and the marks on the right pages."""
    monkeypatch.setattr(reading_audio, "copy_audio", lambda source, target, seconds: 9)
    stories = [{"number": number, "title": title, "file": f"{number}.mp3", "page_index": 2,
                "mark": {"id": str(number), "x": 10.0, "y": 30.0, "w": 20.0, "h": 2.0}}
               for number, title in ((1, "My Friend Ben"), (2, "Mika and My Bag"))]
    with SessionLocal() as db:
        db.add(Book(id="beginner-rb", level="beginner", part="rb", title="My Reading Book Beginner", edition=1))
        db.add_all(Page(book_id="beginner-rb", index=index, width=1600, height=2263, file_path=f"{index}.webp")
                   for index in (1, 2, 3))
        db.commit()
        for _ in range(2):
            reading_audio.import_tracks(db, "beginner-rb", stories, tmp_path, tmp_path)
            assert reading_audio.place_marks(db, "beginner-rb", stories) == 2
            db.commit()
        tracks = db.query(Track).order_by(Track.number).all()
        assert [(track.code, track.title, track.unit_id) for track in tracks] == [
            ("1", "My Friend Ben", None), ("2", "Mika and My Bag", None)]
        assert tracks[0].file_path == "audio/beginner-rb/1.mp3" and tracks[0].duration_sec == 9
        marks = {page.index: page.track_marks for page in db.query(Page)}
        assert marks == {1: [], 2: [story["mark"] for story in stories], 3: []}
        reading_audio.import_tracks(db, "beginner-rb", stories[:1], tmp_path, tmp_path)
        db.commit()
        assert [track.code for track in db.query(Track)] == ["1"]  # the story left the CSV
