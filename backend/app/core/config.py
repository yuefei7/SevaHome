from functools import lru_cache
from pathlib import Path

from pydantic import AliasChoices, Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Settings read from environment variables or backend/.env."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    database_url: str
    jwt_secret: str = Field(min_length=32)
    access_token_minutes: int = 15
    refresh_token_days: int = 7
    cors_origins: list[str] = ["http://localhost:5173"]
    cookie_secure: bool = False
    # Header that the host's proxy always overwrites with the visitor's address.
    # Leave unset if there is no such proxy, because visitors could then fake it.
    client_ip_header: str | None = None
    # Where visitors open the website, for links in emails. Render sets its own variable.
    site_url: str = Field(
        "http://localhost:5173", validation_alias=AliasChoices("SITE_URL", "RENDER_EXTERNAL_URL")
    )
    password_reset_minutes: int = 30
    # Emails go out through Brevo's web API, because Render's free plan blocks SMTP.
    brevo_api_key: str | None = None
    email_from: str | None = None
    # Print emails in the log instead of sending them. For development only, since
    # anyone who can read the log could then use the links in them.
    log_emails: bool = False
    # Offer eSewa's sandbox and a pretend payment, for demos. Both confirm bookings without
    # any money, so turn them off before real customers use the site.
    test_payments: bool = True
    # Folder with the built frontend. Unset in development, where Vite serves it.
    frontend_dir: Path | None = None

    @field_validator("database_url")
    @classmethod
    def use_psycopg_driver(cls, value: str) -> str:
        """Hosts give postgres:// or postgresql:// URLs, which SQLAlchemy would
        open with psycopg2. This app installs psycopg 3."""
        scheme, separator, rest = value.partition("://")
        if scheme in ("postgres", "postgresql"):
            return f"postgresql+psycopg{separator}{rest}"
        return value


@lru_cache
def get_settings() -> Settings:
    return Settings()
