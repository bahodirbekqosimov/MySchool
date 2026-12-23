"""FastAPI application: creates the app and mounts all routers under /api/v1."""
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.errors import register_error_handlers
from app.middleware import ContentCacheMiddleware, SlowRequestLogMiddleware
from app.routers import admin, auth, content, health, lessons

API_PREFIX = "/api/v1"
DOCS_URL = "/docs"


def create_app(settings: Settings | None = None) -> FastAPI:
    """Build the FastAPI app with routers, error handlers and CORS."""
    settings = settings or get_settings()
    settings.check_production()
    # Swagger UI at /docs (nginx passes /docs to the API); the schema stays under /api/v1.
    docs = settings.docs_enabled
    app = FastAPI(title="MySchool Headway API", version="1.0.0", redoc_url=None,
                  docs_url=DOCS_URL if docs else None,
                  openapi_url=f"{API_PREFIX}/openapi.json" if docs else None)
    register_error_handlers(app)
    # Added first = innermost, so CORS (added below) also covers 304 answers.
    app.add_middleware(ContentCacheMiddleware)
    app.add_middleware(SlowRequestLogMiddleware)
    origins = settings.cors_origin_list()
    if origins:
        # Tokens travel in the Authorization header, not cookies, so no credentials mode.
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["*"],
                           allow_headers=["Authorization", "Content-Type"])
    for router in (health.router, auth.router, content.router, lessons.router):
        app.include_router(router, prefix=API_PREFIX)
    app.include_router(admin.router, prefix=f"{API_PREFIX}/admin/users")
    # The old path of the same endpoints; the frontend still uses it.
    app.include_router(admin.router, prefix=f"{API_PREFIX}/admin/teachers", deprecated=True)
    return app


app = create_app()
