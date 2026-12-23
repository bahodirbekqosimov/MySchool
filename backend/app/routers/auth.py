"""Auth endpoints: login, refresh, logout, and the user's own profile (me)."""
from fastapi import APIRouter, Depends, Response
from sqlalchemy.orm import Session

from app.db import get_db
from app.deps import get_current_user
from app.models.user import User
from app.schemas.auth import (LoginRequest, MeResponse, PasswordChange, ProfileUpdate, RefreshRequest,
                              TokenResponse)
from app.services import auth as auth_service

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/login", response_model=TokenResponse)
def login(body: LoginRequest, db: Session = Depends(get_db)):
    """Check username/password and return an access + refresh token."""
    return auth_service.login(db, body.username, body.password)


@router.post("/refresh", response_model=TokenResponse)
def refresh(body: RefreshRequest, db: Session = Depends(get_db)):
    """Swap a refresh token for a new token pair."""
    return auth_service.refresh(db, body.refresh_token)


@router.post("/logout", status_code=204)
def logout(body: RefreshRequest):
    """Revoke the given refresh token."""
    auth_service.logout(body.refresh_token)
    return Response(status_code=204)


@router.get("/me", response_model=MeResponse)
def me(user: User = Depends(get_current_user)):
    """Return the logged-in user."""
    return user


@router.patch("/me", response_model=MeResponse)
def update_me(body: ProfileUpdate, user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    """Change your own name (profile page)."""
    user.full_name = body.full_name
    db.commit()
    return user


@router.post("/me/password", response_model=TokenResponse)
def change_my_password(body: PasswordChange, user: User = Depends(get_current_user),
                       db: Session = Depends(get_db)):
    """Change your own password. Other sessions end; use the returned tokens from now on."""
    return auth_service.change_password(db, user, body.current_password, body.new_password)
