"""Tests for the health endpoint, the shared error format and app settings."""
import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def test_health_ok(client):
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "database": "ok", "redis": "ok"}


def test_health_reports_redis_down(client, monkeypatch):
    class BrokenRedis:
        def ping(self):
            raise ConnectionError("redis is down")

    monkeypatch.setattr("app.routers.health.get_redis", lambda: BrokenRedis())
    response = client.get("/api/v1/health")
    assert response.status_code == 503
    assert response.json()["redis"] == "error"


def test_unknown_route_uses_error_format(client):
    response = client.get("/api/v1/nope")
    assert response.status_code == 404
    assert response.json()["error"]["code"] == "not_found"


def test_production_refuses_default_secrets():
    with pytest.raises(RuntimeError):
        Settings(environment="production").check_production()
    strong = "x" * 40
    Settings(environment="production", jwt_secret=strong, media_secret=strong).check_production()


def test_cors_allows_configured_frontend():
    app = create_app(Settings(cors_origins="https://front.example.uz/, https://other.example.uz"))
    response = TestClient(app).options("/api/v1/health", headers={
        "Origin": "https://front.example.uz", "Access-Control-Request-Method": "GET"})
    assert response.headers["access-control-allow-origin"] == "https://front.example.uz"


def test_docs_page_and_schema(client):
    assert client.get("/docs").status_code == 200
    assert client.get("/api/v1/openapi.json").status_code == 200


def test_swagger_shows_content_schemas(client):
    schema = client.get("/api/v1/openapi.json").json()
    unit_response = schema["paths"]["/api/v1/books/{book_id}/units/{unit}"]["get"]["responses"]["200"]
    assert unit_response["content"]["application/json"]["schema"] == {"$ref": "#/components/schemas/UnitOut"}
    assert {"BookOut", "ExerciseOut", "TrackOut", "LessonOut"} <= set(schema["components"]["schemas"])
