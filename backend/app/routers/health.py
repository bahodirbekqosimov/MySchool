"""Health check endpoint for monitoring and the Docker health check."""
from fastapi import APIRouter
from fastapi.responses import JSONResponse
from sqlalchemy import text

from app.db import engine
from app.redis_client import get_redis

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> JSONResponse:
    """Check the database and Redis. Returns 200 when both answer, 503 otherwise."""
    checks = {}
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
        checks["database"] = "ok"
    except Exception:  # any DB error means "not healthy"; details go to the server log
        checks["database"] = "error"
    try:
        get_redis().ping()
        checks["redis"] = "ok"
    except Exception:
        checks["redis"] = "error"
    healthy = all(value == "ok" for value in checks.values())
    return JSONResponse(status_code=200 if healthy else 503,
                        content={"status": "ok" if healthy else "error", **checks})
