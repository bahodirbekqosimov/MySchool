"""Database engine, session factory and the base class for models."""
from collections.abc import Iterator

from sqlalchemy import create_engine
from sqlalchemy.orm import DeclarativeBase, Session, sessionmaker

from app.config import get_settings

engine = create_engine(get_settings().database_url, pool_pre_ping=True)
SessionLocal = sessionmaker(bind=engine, autoflush=False, expire_on_commit=False)


class Base(DeclarativeBase):
    """Base class for all SQLAlchemy models."""


def get_db() -> Iterator[Session]:
    """FastAPI dependency: give a DB session and close it after the request."""
    session = SessionLocal()
    try:
        yield session
    finally:
        session.close()
