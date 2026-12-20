"""HTTP middleware: browser caching for content responses and logging of slow requests."""
import hashlib
import logging
import time

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import Response

logger = logging.getLogger("uvicorn.error")

# Content is the same for every teacher and rarely changes, so browsers may keep it a while.
CACHEABLE_PATHS = ("/api/v1/books", "/api/v1/exercises", "/api/v1/videos", "/api/v1/courses")
CONTENT_MAX_AGE_SECONDS = 300
SLOW_REQUEST_SECONDS = 1.0


class ContentCacheMiddleware(BaseHTTPMiddleware):
    """Add ETag + Cache-Control to content GET responses; answer 304 when the ETag matches."""

    async def dispatch(self, request: Request, call_next) -> Response:
        response = await call_next(request)
        cacheable = (request.method == "GET" and response.status_code == 200
                     and request.url.path.startswith(CACHEABLE_PATHS))
        if not cacheable:
            return response
        body = b"".join([chunk async for chunk in response.body_iterator])
        etag = f'"{hashlib.md5(body).hexdigest()}"'
        cache_headers = {"ETag": etag, "Cache-Control": f"private, max-age={CONTENT_MAX_AGE_SECONDS}"}
        if request.headers.get("if-none-match") == etag:
            return Response(status_code=304, headers=cache_headers)
        return Response(content=body, status_code=200, media_type=response.media_type, headers=cache_headers)


class SlowRequestLogMiddleware(BaseHTTPMiddleware):
    """Write a warning to the log for every request slower than SLOW_REQUEST_SECONDS."""

    async def dispatch(self, request: Request, call_next) -> Response:
        started = time.perf_counter()
        response = await call_next(request)
        seconds = time.perf_counter() - started
        if seconds > SLOW_REQUEST_SECONDS:
            logger.warning("Slow request: %s %s took %.1f s", request.method, request.url.path, seconds)
        return response
