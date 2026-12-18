"""App settings, read from environment variables or the .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """All configuration values. Names match the variables in .env.example."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str = "postgresql+psycopg://myschool@localhost:5433/myschool"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me"
    access_token_minutes: int = 60
    refresh_token_days: int = 7

    # Login rate limit: this many failures in the window blocks the username.
    login_max_failures: int = 5
    login_window_minutes: int = 15

    # Signed media links (checked by nginx secure_link).
    media_secret: str = "change-me-too"
    media_link_hours: int = 2
    media_url_prefix: str = "/media"
    media_root: str = "media"

    # How long content responses stay in the Redis cache (content is static).
    content_cache_seconds: int = 86400


@lru_cache
def get_settings() -> Settings:
    """Return the settings object (created once)."""
    return Settings()
