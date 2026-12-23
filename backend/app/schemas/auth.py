"""Request/response models for auth, the user's own profile and account management."""
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=200)


class RefreshRequest(BaseModel):
    refresh_token: str


class TokenResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str
    expires_in: int


class MeResponse(BaseModel):
    """The logged-in user (GET /auth/me). role: 'superadmin', 'admin' or 'teacher'."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str
    role: str
    created_at: datetime


class ProfileUpdate(BaseModel):
    """PATCH /auth/me: what users may change about themselves."""

    full_name: str = Field(max_length=120)


class PasswordChange(BaseModel):
    """POST /auth/me/password."""

    current_password: str = Field(min_length=1, max_length=200)
    new_password: str = Field(min_length=8, max_length=200)


class UserResponse(MeResponse):
    """An account as the superadmin or an admin sees it."""

    is_active: bool
    created_by_id: int | None  # who created the account (None: command line or deleted creator)
    created_by_username: str | None


class UserCreate(BaseModel):
    # Usernames: letters, digits, dot, dash, underscore.
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=200)
    role: Literal["teacher", "admin"] = "teacher"  # only the superadmin may create admins


class UserUpdate(BaseModel):
    """Every field is optional; only given fields change. role: superadmin only."""

    full_name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=8, max_length=200)
    is_active: bool | None = None
    role: Literal["teacher", "admin"] | None = None
