"""Signed media links that nginx checks with its secure_link module.

nginx config uses: secure_link_md5 "$secure_link_expires$uri <MEDIA_SECRET>";
so the hash here must be built from exactly the same string.
"""
import base64
import hashlib
import time

from app.config import get_settings


LINK_WINDOW_SECONDS = 3600


def link_expiry(now: float, link_hours: int) -> int:
    """Expiry for a link made at `now`: the end of the current hour plus link_hours.

    Every link made within the same hour gets the same expiry, and so exactly the same
    URL, which lets browsers cache the file instead of downloading it again. Each link
    stays valid for at least link_hours (between link_hours and link_hours + 1).
    """
    window_start = int(now) - int(now) % LINK_WINDOW_SECONDS
    return window_start + LINK_WINDOW_SECONDS + link_hours * 3600


def sign_media_path(file_path: str, now: float | None = None) -> str:
    """Return a signed URL like /media/audio/x.mp3?md5=...&expires=... for a file under MEDIA_ROOT."""
    settings = get_settings()
    uri = f"{settings.media_url_prefix}/{file_path.lstrip('/')}"
    expires = link_expiry(now or time.time(), settings.media_link_hours)
    raw = f"{expires}{uri} {settings.media_secret}".encode()
    # nginx expects base64url of the binary md5, without '=' padding.
    signature = base64.urlsafe_b64encode(hashlib.md5(raw).digest()).decode().rstrip("=")
    # The base URL is not part of the signature: nginx signs only the path ($uri).
    return f"{settings.media_base_url.rstrip('/')}{uri}?md5={signature}&expires={expires}"
