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


from app.db import SessionLocal  # noqa: E402
from app.models.user import ROLE_ADMIN, ROLE_SUPERADMIN, ROLE_TEACHER, User  # noqa: E402
from app.security import hash_password  # noqa: E402

TEST_PASSWORD = "password123"


def make_user(username: str, role: str = ROLE_TEACHER, is_active: bool = True,
              created_by_id: int | None = None) -> User:
    """Insert a user with TEST_PASSWORD and return it."""
    with SessionLocal() as db:
        user = User(username=username, full_name=username.title(), role=role, is_active=is_active,
                    created_by_id=created_by_id, password_hash=hash_password(TEST_PASSWORD))
        db.add(user)
        db.commit()
        return user


def login_headers(client, username: str) -> dict:
    """Log in and return the Authorization header."""
    response = client.post("/api/v1/auth/login", json={"username": username, "password": TEST_PASSWORD})
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.fixture
def teacher_headers(client) -> dict:
    make_user("teacher")
    return login_headers(client, "teacher")


@pytest.fixture
def admin_headers(client) -> dict:
    make_user("boss", role=ROLE_ADMIN)
    return login_headers(client, "boss")


@pytest.fixture
def superadmin_headers(client) -> dict:
    make_user("myschool", role=ROLE_SUPERADMIN)
    return login_headers(client, "myschool")
