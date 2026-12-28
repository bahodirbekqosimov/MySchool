"""Read book content from the database and shape it like docs/API.md.

Functions return plain dicts/lists so they can be cached in Redis. Media items keep
their 'file_path'; routers swap it for a fresh signed 'stream_url' (links expire, so
they must never be cached).
"""
from sqlalchemy import func, select
from sqlalchemy.orm import Session, contains_eager, selectinload

from app.errors import AppError
from app.media_links import sign_media_path
from app.models.content import Book, Exercise, Page, Section, Track, Unit, Video


def book_dict(book: Book, tracks_count: int) -> dict:
    """A book as the API returns it, with the number of its units, tracks and resources."""
    return {"id": book.id, "level": book.level, "part": book.part, "title": book.title,
            "edition": book.edition, "units_count": len(book.units),
            "answers_available": book.answers_available, "transcripts_available": book.transcripts_available,
            "pages_available": book.pages_available, "resources_count": len(book.resources),
            "tracks_count": tracks_count}


def track_summary(track: Track) -> dict:
    return {"id": track.code, "title": track.title, "duration_sec": track.duration_sec}


def video_dict(video: Video) -> dict:
    return {"id": video.id, "unit": video.unit.number, "kind": video.kind, "title": video.title,
            "duration_sec": video.duration_sec, "file_path": video.file_path}


def exercise_dict(exercise: Exercise, with_answers: bool) -> dict:
    """An exercise as a dict. Without answers (unit page) it has the has_answers/has_note
    flags; with answers it has the answers, the instruction and the Teacher's Book note."""
    data = {"id": exercise.id, "number": exercise.number, "page": exercise.page,
            "track_ids": [track.code for track in exercise.tracks]}
    if not with_answers:
        # Many exercises have no answer lines, only a note such as "The answers are in the
        # audioscript of track 1.3"; has_note lets the frontend still show an answer button.
        data.update({"has_answers": bool(exercise.answers), "has_note": bool(exercise.note)})
        return data
    unit = exercise.section.unit
    data.update({
        "book_id": unit.book_id, "unit": unit.number, "section": exercise.section.title,
        "instruction": exercise.instruction,
        "answers": [{"item": answer.item, "text": answer.text} for answer in exercise.answers],
        "note": exercise.note,
    })
    return data


def get_book(db: Session, book_id: str) -> Book:
    book = db.get(Book, book_id)
    if book is None:
        raise AppError(404, f"Book '{book_id}' does not exist")
    return book


# Load a unit with everything its page shows in a few queries instead of one per row.
UNIT_PAGE_OPTIONS = (
    selectinload(Unit.sections).selectinload(Section.exercises).selectinload(Exercise.tracks),
    selectinload(Unit.sections).selectinload(Section.exercises).selectinload(Exercise.answers),
    selectinload(Unit.tracks),
    selectinload(Unit.videos),
)


def get_unit(db: Session, book_id: str, number: int, full: bool = False) -> Unit:
    """Return the unit (404 if missing). full=True also loads sections, exercises, tracks, videos."""
    get_book(db, book_id)
    query = select(Unit).where(Unit.book_id == book_id, Unit.number == number)
    if full:
        query = query.options(*UNIT_PAGE_OPTIONS)
    unit = db.scalar(query)
    if unit is None:
        raise AppError(404, f"Unit {number} does not exist in book {book_id}")
    return unit


def track_counts(db: Session) -> dict[str, int]:
    """Number of tracks of every book that has audio."""
    return dict(db.execute(select(Track.book_id, func.count()).group_by(Track.book_id)).all())


def list_books(db: Session) -> list[dict]:
    """All books in display order."""
    counts = track_counts(db)
    books = db.scalars(select(Book).options(selectinload(Book.units), selectinload(Book.resources)).order_by(Book.position))
    return [book_dict(book, counts.get(book.id, 0)) for book in books]


def book_detail(db: Session, book_id: str) -> dict:
    """One book as the API returns it."""
    return book_dict(get_book(db, book_id), track_counts(db).get(book_id, 0))


def unit_pages(unit: Unit) -> list[int] | None:
    """[first, last] printed page of a unit, or None when it is not known."""
    if unit.first_page is None or unit.last_page is None:
        return None
    return [unit.first_page, unit.last_page]


def answer_pages(unit: Unit) -> list[int] | None:
    """[first, last] printed page of the Workbook Answer key with the unit's answers, or None."""
    if unit.answer_first_page is None or unit.answer_last_page is None:
        return None
    return [unit.answer_first_page, unit.answer_last_page]


def list_units(db: Session, book_id: str) -> list[dict]:
    """Units of a book with their printed page range and track and video counts."""
    book = get_book(db, book_id)
    track_counts = dict(db.execute(select(Track.unit_id, func.count()).where(Track.book_id == book_id)
                                   .group_by(Track.unit_id)).all())
    video_counts = dict(db.execute(select(Video.unit_id, func.count()).where(Video.book_id == book_id)
                                   .group_by(Video.unit_id)).all())
    return [{"number": unit.number, "title": unit.title, "pages": unit_pages(unit),
             "answer_pages": answer_pages(unit), "tracks_count": track_counts.get(unit.id, 0), "videos_count": video_counts.get(unit.id, 0)}
            for unit in book.units]


def unit_detail(db: Session, book_id: str, number: int) -> dict:
    """One unit: sections with exercises (no answers), tracks and videos."""
    unit = get_unit(db, book_id, number, full=True)
    return {
        "book_id": book_id, "number": unit.number, "title": unit.title, "pages": unit_pages(unit),
        "answer_pages": answer_pages(unit),
        "sections": [{"title": section.title,
                      "exercises": [exercise_dict(exercise, False) for exercise in section.exercises]}
                     for section in unit.sections],
        "tracks": [track_summary(track) for track in unit.tracks],
        "videos": [video_dict(video) for video in unit.videos],
    }


def unit_answers(db: Session, book_id: str, number: int) -> list[dict]:
    """Every exercise of a unit with its answers."""
    unit = get_unit(db, book_id, number, full=True)
    return [exercise_dict(exercise, True) for section in unit.sections for exercise in section.exercises]


def exercise_detail(db: Session, exercise_id: int) -> dict:
    exercise = db.get(Exercise, exercise_id)
    if exercise is None:
        raise AppError(404, f"Exercise {exercise_id} does not exist")
    return exercise_dict(exercise, True)


def unit_number(track: Track) -> int | None:
    """The unit of a track, or None in the reading books, which have no units."""
    return track.unit.number if track.unit else None


def book_tracks(db: Session, book_id: str) -> list[dict]:
    """Every track of a book in book order: by unit, then by number."""
    get_book(db, book_id)
    tracks = db.scalars(select(Track).outerjoin(Track.unit).options(contains_eager(Track.unit))
                        .where(Track.book_id == book_id).order_by(Unit.number, Track.number))
    return [{**track_summary(track), "unit": unit_number(track)} for track in tracks]


def track_detail(db: Session, book_id: str, code: str) -> dict:
    """One track with its transcript and the exercises that use it."""
    get_book(db, book_id)
    track = db.scalar(select(Track).where(Track.book_id == book_id, Track.code == code))
    if track is None:
        raise AppError(404, f"Track {code} does not exist in book {book_id}")
    return {**track_summary(track), "book_id": book_id, "unit": unit_number(track),
            "exercise_ids": [exercise.id for exercise in track.exercises],
            "transcript": track.transcript, "file_path": track.file_path}


def unit_videos(db: Session, book_id: str, number: int) -> list[dict]:
    return [video_dict(video) for video in get_unit(db, book_id, number).videos]


def video_detail(db: Session, video_id: int) -> dict:
    video = db.get(Video, video_id)
    if video is None:
        raise AppError(404, f"Video {video_id} does not exist")
    return video_dict(video)


def with_stream_url(item: dict) -> dict:
    """Replace the private file_path with a freshly signed stream_url."""
    result = {key: value for key, value in item.items() if key != "file_path"}
    result["stream_url"] = sign_media_path(item["file_path"])
    return result


def strip_file_paths(unit: dict) -> dict:
    """Unit lists do not need media links; drop the private paths."""
    unit["videos"] = [{key: value for key, value in video.items() if key != "file_path"}
                      for video in unit["videos"]]
    return unit


def book_pages(db: Session, book_id: str) -> dict:
    """Every page of a book in PDF order. Image paths are signed later (links expire)."""
    get_book(db, book_id)
    pages = db.scalars(select(Page).where(Page.book_id == book_id).order_by(Page.index))
    return {"book_id": book_id,
            "pages": [{"index": page.index, "page": page.page, "width": page.width, "height": page.height,
                       "file_path": page.file_path, "tracks": page.track_marks or [],
                       "exercises": page.exercise_marks or []} for page in pages]}


def with_image_urls(data: dict) -> dict:
    """Replace each page's private file_path with a freshly signed image_url."""
    pages = [{**{key: value for key, value in page.items() if key != "file_path"},
              "image_url": sign_media_path(page["file_path"])} for page in data["pages"]]
    return {"book_id": data["book_id"], "pages": pages}


def book_resources(db: Session, book_id: str) -> list[dict]:
    """The PDF worksheets and teacher's notes of a book, in unit order."""
    return [{"id": resource.id, "kind": resource.kind, "title": resource.title,
             "units": None if resource.first_unit is None else [resource.first_unit, resource.last_unit],
             "pages_count": resource.pages_count, "file_path": resource.file_path}
            for resource in get_book(db, book_id).resources]


def resources_of_unit(resources: list[dict], unit: int | None) -> list[dict]:
    """Only the resources for one unit; all of them when unit is None."""
    if unit is None:
        return resources
    return [item for item in resources if item["units"] and item["units"][0] <= unit <= item["units"][1]]


def with_file_url(resource: dict) -> dict:
    """Replace the private file_path with a freshly signed file_url."""
    return {**{key: value for key, value in resource.items() if key != "file_path"},
            "file_url": sign_media_path(resource["file_path"])}
