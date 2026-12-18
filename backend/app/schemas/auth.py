"""Request/response models for auth and teacher accounts."""
from datetime import datetime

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
    """The logged-in user (GET /auth/me)."""

    model_config = ConfigDict(from_attributes=True)
    id: int
    username: str
    full_name: str
    role: str


class TeacherResponse(MeResponse):
    """A user as admins see it."""

    is_active: bool
    created_at: datetime


class TeacherCreate(BaseModel):
    # Usernames: letters, digits, dot, dash, underscore.
    username: str = Field(min_length=3, max_length=50, pattern=r"^[A-Za-z0-9._-]+$")
    full_name: str = Field(default="", max_length=120)
    password: str = Field(min_length=8, max_length=200)


class TeacherUpdate(BaseModel):
    """Every field is optional; only given fields change."""

    full_name: str | None = Field(default=None, max_length=120)
    password: str | None = Field(default=None, min_length=8, max_length=200)
    is_active: bool | None = None
