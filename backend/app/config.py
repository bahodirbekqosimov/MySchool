"""App settings, read from environment variables or the .env file."""
from functools import lru_cache

from pydantic_settings import BaseSettings, SettingsConfigDict

DEFAULT_SECRETS = {"change-me", "change-me-too", ""}
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    """All configuration values. Names match the variables in .env.example."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    # "production" turns on the safety checks in check_production().
    environment: str = "development"

    database_url: str = "postgresql+psycopg://myschool@localhost:5433/myschool"
    redis_url: str = "redis://localhost:6379/0"

    jwt_secret: str = "change-me"
    access_token_minutes: int = 60
    refresh_token_days: int = 7
    # A used refresh token still returns the same new pair for this many seconds
    # (a page reload during a refresh would otherwise log the teacher out).
    refresh_grace_seconds: int = 30

    # Login rate limit: this many failures in the window blocks the username.
    login_max_failures: int = 5
    login_window_minutes: int = 15

    # Signed media links (checked by nginx secure_link).
    media_secret: str = "change-me-too"
    media_link_hours: int = 2
    media_url_prefix: str = "/media"
    # Put in front of media links, e.g. "https://api.example.uz", when the frontend runs
    # on another domain. Empty = links start with "/media/...".
    media_base_url: str = ""
    media_root: str = "media"

    # Frontend sites allowed to call the API from the browser, comma separated.
    cors_origins: str = ""
    # Interactive API docs at /api/v1/docs (useful for the frontend developer).
    docs_enabled: bool = True

    # How long content responses stay in the Redis cache (content is static).
    content_cache_seconds: int = 86400

    def cors_origin_list(self) -> list[str]:
        """CORS_ORIGINS as a list, without empty items or trailing slashes."""
        return [origin.strip().rstrip("/") for origin in self.cors_origins.split(",") if origin.strip()]

    def check_production(self) -> None:
        """In production, refuse to start with default or short secrets."""
        if self.environment != "production":
            return
        for name in ("jwt_secret", "media_secret"):
            value = getattr(self, name)
            if value in DEFAULT_SECRETS or len(value) < MIN_SECRET_LENGTH:
                raise RuntimeError(f"{name.upper()} must be set to a random value of at least "
                                   f"{MIN_SECRET_LENGTH} characters in production")


@lru_cache
def get_settings() -> Settings:
    """Return the settings object (created once)."""
    return Settings()
