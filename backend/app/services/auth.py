"""Login, refresh-token storage in Redis and login rate limiting."""
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.config import get_settings
from app.errors import AppError
from app.models.user import User
from app.redis_client import get_redis
from app.security import (create_access_token, create_refresh_token, decode_token, hash_password,
                          verify_password)


def _failures_key(username: str) -> str:
    return f"login_fail:{username.lower()}"


def _refresh_key(token_id: str) -> str:
    return f"refresh:{token_id}"


def _user_tokens_key(user_id: int) -> str:
    return f"user_refresh:{user_id}"


def _grace_key(token_id: str) -> str:
    return f"refresh_grace:{token_id}"


def issue_tokens(user_id: int) -> dict:
    """Create an access + refresh token pair and remember the refresh token in Redis."""
    settings = get_settings()
    redis = get_redis()
    refresh_token, token_id = create_refresh_token(user_id)
    ttl = settings.refresh_token_days * 86400
    redis.set(_refresh_key(token_id), user_id, ex=ttl)
    # Keep a set of the user's tokens so all of them can be revoked when the user is blocked.
    redis.sadd(_user_tokens_key(user_id), token_id)
    redis.expire(_user_tokens_key(user_id), ttl)
    return {
        "access_token": create_access_token(user_id),
        "refresh_token": refresh_token,
        "token_type": "bearer",
        "expires_in": settings.access_token_minutes * 60,
    }


def login(db: Session, username: str, password: str) -> dict:
    """Check the password and return tokens. Raises 401, 403 or 429."""
    settings = get_settings()
    redis = get_redis()
    failures_key = _failures_key(username)
    if int(redis.get(failures_key) or 0) >= settings.login_max_failures:
        raise AppError(429, "Too many failed logins. Try again later.")

    user = db.scalar(select(User).where(User.username == username))
    if user is None or not verify_password(password, user.password_hash):
        # Count the failure; the counter expires after the window.
        if redis.incr(failures_key) == 1:
            redis.expire(failures_key, settings.login_window_minutes * 60)
        raise AppError(401, "Wrong username or password")
    if not user.is_active:
        raise AppError(403, "This account is blocked")

    redis.delete(failures_key)
    return issue_tokens(user.id)


def _take_refresh_token(token: str) -> int:
    """Validate a refresh token, delete it from Redis and return its user id."""
    payload = decode_token(token, "refresh")
    if payload is None:
        raise AppError(401, "Invalid or expired refresh token")
    token_id = payload["jti"]
    user_id = get_redis().getdel(_refresh_key(token_id))
    if user_id is None:
        raise AppError(401, "Refresh token was already used or revoked")
    get_redis().srem(_user_tokens_key(int(user_id)), token_id)
    return int(user_id)


def _grace_pair(token: str) -> dict | None:
    """The pair a refresh token was exchanged for in the last few seconds, if still usable.

    Why: if the page reloads while a refresh answer is on its way, the browser never gets
    the new pair and sends the old token again. Within REFRESH_GRACE_SECONDS it gets the
    same new pair back instead of being logged out. The pair is only given out while its
    refresh token is still active (not used again, not revoked by logout or blocking).
    """
    payload = decode_token(token, "refresh")
    stored = payload and get_redis().get(_grace_key(payload["jti"]))
    if not stored:
        return None
    pair = json.loads(stored)
    new_payload = decode_token(pair["refresh_token"], "refresh")
    if new_payload is None or not get_redis().exists(_refresh_key(new_payload["jti"])):
        return None
    return pair


def refresh(db: Session, token: str) -> dict:
    """Exchange a refresh token for a new pair (the old one stops working)."""
    try:
        user_id = _take_refresh_token(token)
    except AppError:
        pair = _grace_pair(token)
        if pair is None:
            raise
        user_id = int(decode_token(token, "refresh")["sub"])
        user = db.get(User, user_id)
        if user is None or not user.is_active:
            raise AppError(403, "This account is blocked")
        return pair
    user = db.get(User, user_id)
    if user is None or not user.is_active:
        raise AppError(403, "This account is blocked")
    pair = issue_tokens(user_id)
    old_token_id = decode_token(token, "refresh")["jti"]
    get_redis().set(_grace_key(old_token_id), json.dumps(pair), ex=get_settings().refresh_grace_seconds)
    return pair


def logout(token: str) -> None:
    """Revoke a refresh token."""
    _take_refresh_token(token)


def revoke_all_tokens(user_id: int) -> None:
    """Revoke every refresh token of a user (used when blocking or deleting)."""
    redis = get_redis()
    for token_id in redis.smembers(_user_tokens_key(user_id)):
        redis.delete(_refresh_key(token_id))
    redis.delete(_user_tokens_key(user_id))


def change_password(db: Session, user: User, current_password: str, new_password: str) -> dict:
    """Change a user's own password and return a new token pair (all other sessions end).

    A wrong current password counts like a failed login, so it cannot be guessed. Raises
    400 for a wrong password and 429 after too many failures."""
    settings = get_settings()
    redis = get_redis()
    failures_key = _failures_key(user.username)
    if int(redis.get(failures_key) or 0) >= settings.login_max_failures:
        raise AppError(429, "Too many failed attempts. Try again later.")
    if not verify_password(current_password, user.password_hash):
        if redis.incr(failures_key) == 1:
            redis.expire(failures_key, settings.login_window_minutes * 60)
        raise AppError(400, "The current password is wrong")
    user.password_hash = hash_password(new_password)
    db.commit()
    redis.delete(failures_key)
    revoke_all_tokens(user.id)
    return issue_tokens(user.id)
