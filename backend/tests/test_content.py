"""Tests for the content endpoints using a tiny sample book."""
import pytest

from app.db import SessionLocal
from app.models.content import Answer, Book, Exercise, Resource, Section, Track, Unit, Video

API = "/api/v1"


@pytest.fixture
def sample_book():
    """One book, one unit, one section with an exercise, a track and a video."""
    with SessionLocal() as db:
        book = Book(id="elementary-sb", level="elementary", part="sb", title="Headway Elementary SB",
                    answers_available=True, transcripts_available=True)
        unit = Unit(number=1, title="Nice to meet you!", first_page=10, last_page=19)
        book.units.append(unit)
        db.add(book)
        db.flush()
        track = Track(book_id=book.id, unit_id=unit.id, code="1.13", number=13, title="Where's Maria?",
                      duration_sec=121, file_path="audio/elementary-sb/1.13.mp3", transcript="1 A Hi Maria!")
        video = Video(book_id=book.id, unit_id=unit.id, kind="main", title="London", duration_sec=300,
                      file_path="video/elementary-sb/unit-01-main.mp4")
        exercise = Exercise(number=6, page=15, instruction="Listen to five conversations.")
        exercise.answers = [Answer(item="1", text="In Notting Hill", position=0)]
        exercise.tracks.append(track)
        unit.sections.append(Section(title="Listening", position=0, exercises=[exercise]))
        db.add_all([track, video])
        db.commit()
        return {"exercise_id": exercise.id, "video_id": video.id}


def test_content_needs_login(client, sample_book):
    assert client.get(f"{API}/books").status_code == 401


def test_books_and_units(client, teacher_headers, sample_book):
    books = client.get(f"{API}/books", headers=teacher_headers).json()
    assert books[0]["id"] == "elementary-sb" and books[0]["units_count"] == 1
    units = client.get(f"{API}/books/elementary-sb/units", headers=teacher_headers).json()
    assert units == [{"number": 1, "title": "Nice to meet you!", "pages": [10, 19], "answer_pages": None,
                      "tracks_count": 1, "videos_count": 1}]


def test_unit_detail_has_no_answers_or_paths(client, teacher_headers, sample_book):
    unit = client.get(f"{API}/books/elementary-sb/units/1", headers=teacher_headers).json()
    exercise = unit["sections"][0]["exercises"][0]
    assert exercise == {"id": sample_book["exercise_id"], "number": 6, "page": 15,
                        "track_ids": ["1.13"], "has_answers": True, "has_note": False}
    assert unit["tracks"][0]["id"] == "1.13" and unit["pages"] == [10, 19]
    assert "file_path" not in unit["videos"][0]


def test_note_only_exercise_has_note(client, teacher_headers, sample_book):
    """An exercise whose answers are in an audioscript has a note but no answer lines."""
    with SessionLocal() as db:
        exercise = db.get(Exercise, sample_book["exercise_id"])
        exercise.note = "The answers are in the audioscript of track 1.13."
        exercise.answers = []
        db.commit()
    unit = client.get(f"{API}/books/elementary-sb/units/1", headers=teacher_headers).json()
    exercise = unit["sections"][0]["exercises"][0]
    assert exercise["has_answers"] is False and exercise["has_note"] is True


def test_tracks_of_an_exercise_are_in_book_order(client, teacher_headers, sample_book):
    """An exercise lists its tracks by number (1.2 before 1.13), whatever order they were saved in."""
    from app.models.lesson import Lesson
    with SessionLocal() as db:
        exercise = db.get(Exercise, sample_book["exercise_id"])  # it already has track 1.13
        exercise.tracks.append(Track(book_id="elementary-sb", unit_id=exercise.section.unit_id, code="1.2",
                                     number=2, file_path="audio/elementary-sb/1.2.mp3"))
        db.add(Lesson(level="elementary", number=1, unit_number=1, sb_pages="14-16"))
        db.commit()
    unit = client.get(f"{API}/books/elementary-sb/units/1", headers=teacher_headers).json()
    assert unit["sections"][0]["exercises"][0]["track_ids"] == ["1.2", "1.13"]
    exercise = client.get(f"{API}/exercises/{sample_book['exercise_id']}", headers=teacher_headers).json()
    assert exercise["track_ids"] == ["1.2", "1.13"]
    lesson = client.get(f"{API}/courses/elementary/lessons/1", headers=teacher_headers).json()
    assert lesson["track_ids"] == ["1.2", "1.13"]


def test_exercise_answers(client, teacher_headers, sample_book):
    exercise = client.get(f"{API}/exercises/{sample_book['exercise_id']}", headers=teacher_headers).json()
    assert exercise["answers"] == [{"item": "1", "text": "In Notting Hill"}]
    assert exercise["section"] == "Listening" and exercise["unit"] == 1
    all_answers = client.get(f"{API}/books/elementary-sb/units/1/answers", headers=teacher_headers).json()
    assert all_answers[0]["id"] == sample_book["exercise_id"]


def test_track_has_transcript_and_signed_url(client, teacher_headers, sample_book):
    first = client.get(f"{API}/books/elementary-sb/tracks/1.13", headers=teacher_headers).json()
    assert first["transcript"] == "1 A Hi Maria!"
    assert first["exercise_ids"] == [sample_book["exercise_id"]]
    assert first["stream_url"].startswith("/media/audio/elementary-sb/1.13.mp3?md5=")
    assert "file_path" not in first
    # The second call comes from the cache but must still have a stream_url.
    second = client.get(f"{API}/books/elementary-sb/tracks/1.13", headers=teacher_headers).json()
    assert "stream_url" in second


def test_book_tracks_with_and_without_units(client, teacher_headers, sample_book):
    """The list has every track of a book in book order; reading books have tracks but no units."""
    with SessionLocal() as db:
        db.add(Book(id="beginner-rb", level="beginner", part="rb", title="My Reading Book Beginner", edition=1,
                    position=1))
        db.flush()
        db.add_all(Track(book_id="beginner-rb", code=str(number), number=number, title=f"Story {number}",
                         duration_sec=9, file_path=f"audio/beginner-rb/{number}.mp3") for number in (10, 2))
        db.commit()
    stories = client.get(f"{API}/books/beginner-rb/tracks", headers=teacher_headers).json()
    assert stories == [{"id": "2", "title": "Story 2", "duration_sec": 9, "unit": None},
                       {"id": "10", "title": "Story 10", "duration_sec": 9, "unit": None}]
    story = client.get(f"{API}/books/beginner-rb/tracks/2", headers=teacher_headers).json()
    assert story["unit"] is None and story["stream_url"].startswith("/media/audio/beginner-rb/2.mp3?md5=")
    assert client.get(f"{API}/books/elementary-sb/tracks", headers=teacher_headers).json() == [
        {"id": "1.13", "title": "Where's Maria?", "duration_sec": 121, "unit": 1}]
    books = client.get(f"{API}/books", headers=teacher_headers).json()
    assert {book["id"]: (book["units_count"], book["tracks_count"]) for book in books} == {
        "elementary-sb": (1, 1), "beginner-rb": (0, 2)}
    assert client.get(f"{API}/books/beginner-rb/tracks").status_code == 401
    assert client.get(f"{API}/books/no-such-book/tracks", headers=teacher_headers).status_code == 404


def test_videos(client, teacher_headers, sample_book):
    videos = client.get(f"{API}/books/elementary-sb/units/1/videos", headers=teacher_headers).json()
    assert videos[0]["kind"] == "main" and "stream_url" in videos[0]
    one = client.get(f"{API}/videos/{sample_book['video_id']}", headers=teacher_headers).json()
    assert one["title"] == "London"


def test_not_found_errors(client, teacher_headers, sample_book):
    for path in ("/books/nope", "/books/elementary-sb/units/99", "/exercises/999999",
                 "/books/elementary-sb/tracks/9.9", "/videos/999999"):
        response = client.get(API + path, headers=teacher_headers)
        assert response.status_code == 404, path
        assert response.json()["error"]["code"] == "not_found"


def test_lessons(client, teacher_headers, sample_book):
    from app.models.lesson import Lesson
    with SessionLocal() as db:
        db.add(Lesson(level="elementary", number=1, unit_number=1, title="Nice to meet you!",
                      sb_pages="14-16", tb_pages="17-25", wb_homework_pages="6-8", extra=["London"]))
        db.commit()
    listed = client.get(f"{API}/courses/elementary/lessons", headers=teacher_headers).json()
    assert listed == [{"number": 1, "unit": 1, "title": "Nice to meet you!", "sb_pages": "14-16"}]
    lesson = client.get(f"{API}/courses/elementary/lessons/1", headers=teacher_headers).json()
    assert lesson["exercise_ids"] == [sample_book["exercise_id"]]  # exercise is on page 15
    assert lesson["track_ids"] == ["1.13"] and lesson["video_ids"] == [sample_book["video_id"]]
    assert client.get(f"{API}/courses/advanced/lessons", headers=teacher_headers).status_code == 404


def test_content_has_etag_and_304(client, teacher_headers, sample_book):
    first = client.get(f"{API}/books", headers=teacher_headers)
    assert first.headers["cache-control"] == "private, max-age=300"
    etag = first.headers["etag"]
    second = client.get(f"{API}/books", headers={**teacher_headers, "If-None-Match": etag})
    assert second.status_code == 304
    # Personal and admin answers are never cached.
    assert "etag" not in client.get(f"{API}/auth/me", headers=teacher_headers).headers


def test_unit_page_uses_few_queries(client, teacher_headers, sample_book):
    from sqlalchemy import event
    from app.db import engine
    from app.services import content
    queries = []
    listener = lambda *args: queries.append(1)  # noqa: E731
    event.listen(engine, "before_cursor_execute", listener)
    try:
        with SessionLocal() as db:
            content.unit_detail(db, "elementary-sb", 1)
    finally:
        event.remove(engine, "before_cursor_execute", listener)
    assert len(queries) <= 10


def test_book_pages(client, teacher_headers, sample_book):
    from app.models.content import Page
    with SessionLocal() as db:
        db.add_all([Page(book_id="elementary-sb", index=1, page=None, width=1600, height=2017,
                         file_path="pages/elementary-sb/0001.webp"),
                    Page(book_id="elementary-sb", index=16, page=15, width=1600, height=2017,
                         file_path="pages/elementary-sb/0016.webp",
                         track_marks=[{"id": "1.13", "x": 9.0, "y": 53.3, "w": 3.8, "h": 1.4}],
                         exercise_marks=[{"id": sample_book["exercise_id"], "x": 7.4, "y": 54.0}])])
        db.get(Book, "elementary-sb").pages_available = True
        db.commit()
    data = client.get(f"{API}/books/elementary-sb/pages", headers=teacher_headers).json()
    assert [(p["index"], p["page"]) for p in data["pages"]] == [(1, None), (16, 15)]
    assert data["pages"][0]["tracks"] == [] and data["pages"][0]["exercises"] == []
    assert data["pages"][1]["tracks"] == [{"id": "1.13", "x": 9.0, "y": 53.3, "w": 3.8, "h": 1.4}]
    assert data["pages"][1]["exercises"] == [{"id": sample_book["exercise_id"], "x": 7.4, "y": 54.0}]
    assert data["pages"][1]["image_url"].startswith("/media/pages/elementary-sb/0016.webp?md5=")
    assert "file_path" not in data["pages"][0]
    books = client.get(f"{API}/books", headers=teacher_headers).json()
    assert books[0]["pages_available"] is True
    assert client.get(f"{API}/books/nope/pages", headers=teacher_headers).status_code == 404


def test_resources_are_filtered_by_unit(client, teacher_headers, sample_book):
    """?unit=N gives only the resources of that unit; the links are signed and need a login."""
    with SessionLocal() as db:
        for position, (title, first, last) in enumerate([("Notes", None, None), ("A", 1, 3), ("B", 4, 4)]):
            db.add(Resource(book_id="elementary-sb", kind="values", title=title, first_unit=first, last_unit=last,
                            pages_count=1, position=position, file_path=f"resources/elementary-sb/{title}.pdf"))
        db.commit()
    url = f"{API}/books/elementary-sb/resources"
    everything = client.get(url, headers=teacher_headers).json()
    assert [(item["title"], item["units"]) for item in everything] == [("Notes", None), ("A", [1, 3]), ("B", [4, 4])]
    assert "md5=" in everything[0]["file_url"] and "file_path" not in everything[0]
    assert [item["title"] for item in client.get(url, headers=teacher_headers, params={"unit": 2}).json()] == ["A"]
    assert client.get(f"{API}/books/elementary-sb", headers=teacher_headers).json()["resources_count"] == 3
    assert client.get(url).status_code == 401
