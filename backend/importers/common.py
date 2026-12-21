"""Helpers shared by the import scripts: create books/units, clear the content cache."""
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.content import Book, Unit
from app.redis_client import get_redis
from importers.catalog import all_books


def ensure_books(db: Session) -> None:
    """Create every book and its units if they are missing (safe to run many times)."""
    for info in all_books():
        book = db.get(Book, info["id"])
        if book is None:
            book = Book(id=info["id"], level=info["level"], part=info["part"], title=info["title"],
                        edition=info["edition"], position=info["position"])
            db.add(book)
            db.flush()
        existing = set(db.scalars(select(Unit.number).where(Unit.book_id == book.id)))
        for number in range(1, info["units"] + 1):
            if number not in existing:
                db.add(Unit(book_id=book.id, number=number))
    db.commit()


def get_unit(db: Session, book_id: str, number: int) -> Unit | None:
    """Return the unit, or None if the book has no such unit."""
    return db.scalar(select(Unit).where(Unit.book_id == book_id, Unit.number == number))


def clear_content_cache() -> None:
    """Delete cached content responses so the API shows freshly imported data."""
    redis = get_redis()
    for key in redis.scan_iter("content:*"):
        redis.delete(key)
