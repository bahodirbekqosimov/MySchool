"""Health check endpoint for monitoring."""
from fastapi import APIRouter

router = APIRouter(tags=["health"])


@router.get("/health")
def health() -> dict:
    """Return ok when the API process is running."""
    return {"status": "ok"}
