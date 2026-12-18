"""FastAPI application: creates the app and mounts all routers under /api/v1."""
from fastapi import FastAPI

from app.errors import register_error_handlers
from app.routers import admin, auth, content, health, lessons

API_PREFIX = "/api/v1"


def create_app() -> FastAPI:
    """Build the FastAPI app with routers and error handlers."""
    app = FastAPI(title="MySchool Headway API", version="1.0.0")
    register_error_handlers(app)
    for router in (health.router, auth.router, admin.router, content.router, lessons.router):
        app.include_router(router, prefix=API_PREFIX)
    return app


app = create_app()
