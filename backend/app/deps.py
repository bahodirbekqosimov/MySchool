"""FastAPI dependencies: current user from the Bearer token, admin-level check."""
from fastapi import Depends
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from sqlalchemy.orm import Session

from app.db import get_db
from app.errors import AppError
from app.models.user import STAFF_ROLES, User
from app.security import decode_token

bearer_scheme = HTTPBearer(auto_error=False)


def get_current_user(
    credentials: HTTPAuthorizationCredentials | None = Depends(bearer_scheme),
    db: Session = Depends(get_db),
) -> User:
    """Return the logged-in user. Raises 401 for a bad token, 403 for a blocked user."""
    if credentials is None:
        raise AppError(401, "Missing access token")
    payload = decode_token(credentials.credentials, "access")
    if payload is None:
        raise AppError(401, "Invalid or expired access token")
    user = db.get(User, int(payload["sub"]))
    if user is None:
        raise AppError(401, "User no longer exists")
    if not user.is_active:
        raise AppError(403, "This account is blocked")
    return user


def require_admin(user: User = Depends(get_current_user)) -> User:
    """Allow admins and the superadmin (what each may change is checked in the router).
    Raises 403 for teachers."""
    if user.role not in STAFF_ROLES:
        raise AppError(403, "Admin access required")
    return user
