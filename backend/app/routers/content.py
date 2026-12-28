"""Content endpoints: books, units, exercises (answers), tracks and videos. Teachers only."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.schemas.content import (BookOut, BookPagesOut, BookTrackOut, ExerciseOut, ResourceOut, TrackOut, UnitOut,
                                 UnitSummaryOut, VideoOut)
from app.services import content
from app.services.cache import cached

router = APIRouter(tags=["content"], dependencies=[Depends(get_current_user)])


@router.get("/books", response_model=list[BookOut])
def list_books(db: Session = Depends(get_db)):
    """All books."""
    return cached("books", lambda: content.list_books(db))


@router.get("/books/{book_id}", response_model=BookOut)
def get_book(book_id: str, db: Session = Depends(get_db)):
    return cached(f"book:{book_id}", lambda: content.book_detail(db, book_id))


@router.get("/books/{book_id}/units", response_model=list[UnitSummaryOut])
def list_units(book_id: str, db: Session = Depends(get_db)):
    return cached(f"units:{book_id}", lambda: content.list_units(db, book_id))


@router.get("/books/{book_id}/units/{unit}", response_model=UnitOut)
def get_unit(book_id: str, unit: int, db: Session = Depends(get_db)):
    """Everything in one unit, without answers."""
    data = cached(f"unit:{book_id}:{unit}", lambda: content.unit_detail(db, book_id, unit))
    return content.strip_file_paths(data)


@router.get("/books/{book_id}/units/{unit}/answers", response_model=list[ExerciseOut])
def get_unit_answers(book_id: str, unit: int, db: Session = Depends(get_db)):
    return cached(f"answers:{book_id}:{unit}", lambda: content.unit_answers(db, book_id, unit))


@router.get("/exercises/{exercise_id}", response_model=ExerciseOut)
def get_exercise(exercise_id: int, db: Session = Depends(get_db)):
    return cached(f"exercise:{exercise_id}", lambda: content.exercise_detail(db, exercise_id))


@router.get("/books/{book_id}/tracks", response_model=list[BookTrackOut])
def get_book_tracks(book_id: str, db: Session = Depends(get_db)):
    """Every listening of a book in book order, e.g. the stories of a reading book."""
    return cached(f"tracks:{book_id}", lambda: content.book_tracks(db, book_id))


@router.get("/books/{book_id}/tracks/{track_id}", response_model=TrackOut)
def get_track(book_id: str, track_id: str, db: Session = Depends(get_db)):
    """One listening with transcript and a signed stream_url."""
    data = cached(f"track:{book_id}:{track_id}", lambda: content.track_detail(db, book_id, track_id))
    return content.with_stream_url(data)


@router.get("/books/{book_id}/units/{unit}/videos", response_model=list[VideoOut])
def get_unit_videos(book_id: str, unit: int, db: Session = Depends(get_db)):
    data = cached(f"videos:{book_id}:{unit}", lambda: content.unit_videos(db, book_id, unit))
    return [content.with_stream_url(video) for video in data]


@router.get("/videos/{video_id}", response_model=VideoOut)
def get_video(video_id: int, db: Session = Depends(get_db)):
    data = cached(f"video:{video_id}", lambda: content.video_detail(db, video_id))
    return content.with_stream_url(data)


@router.get("/books/{book_id}/pages", response_model=BookPagesOut)
def get_book_pages(book_id: str, db: Session = Depends(get_db)):
    """Every page of a book as an image, with signed links (valid at least 2 hours)."""
    data = cached(f"pages:{book_id}", lambda: content.book_pages(db, book_id))
    return content.with_image_urls(data)


@router.get("/books/{book_id}/resources", response_model=list[ResourceOut])
def get_book_resources(book_id: str, unit: int | None = None, db: Session = Depends(get_db)):
    """PDF worksheets and teacher's notes of a book; ?unit=3 gives only those for unit 3."""
    data = cached(f"resources:{book_id}", lambda: content.book_resources(db, book_id))
    return [content.with_file_url(item) for item in content.resources_of_unit(data, unit)]
