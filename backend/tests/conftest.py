"""Test setup: use the test database, clean tables and Redis before each test."""
import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://myschool@localhost:5433/myschool_test")
os.environ.setdefault("REDIS_URL", "redis://localhost:6379/15")

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

import app.models  # noqa: E402,F401
from app.db import Base, engine  # noqa: E402
from app.main import app  # noqa: E402
from app.redis_client import get_redis  # noqa: E402


@pytest.fixture(autouse=True)
def clean_state():
    """Recreate all tables and empty the test Redis DB for every test."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    get_redis().flushdb()
    yield


@pytest.fixture
def client() -> TestClient:
    """HTTP client for the app."""
    return TestClient(app)
