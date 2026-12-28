"""Application settings loaded from environment variables or .env file."""
from functools import lru_cache
from pydantic import model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    # ── app ──────────────────────────────────────────────────────────────
    app_name: str = "Rental Platform API"
    environment: str = "development"
    debug: bool = False

    # ── database ─────────────────────────────────────────────────────────
    database_url: str = "sqlite:///./rental_platform.db"

    # ── auth ─────────────────────────────────────────────────────────────
    secret_key: str = "change-me-in-production"
    access_token_expire_minutes: int = 30
    refresh_token_expire_days: int = 7
    auth_hash_algorithm: str = "bcrypt"
    deployment_mode: str = "hosted"
    local_credential_path: str = ""
    # No-login local mode: skips the credential file/header check. Local mode only.
    local_auth_disabled: bool = False

    # ── imports ──────────────────────────────────────────────────────────
    # Raw CRM import files are preserved here (relative paths resolve against the cwd, like the database).
    imports_dir: str = "./imports"

    # ── providers ────────────────────────────────────────────────────────
    # Local property-data provider key and consent files; empty means ~/.rental-platform/ (local mode only).
    provider_config_dir: str = ""

    # ── attachments ──────────────────────────────────────────────────────
    # Deal photos and PDFs stay on local disk; empty means ~/.rental-platform/attachments (never the repo tree).
    attachments_dir: str = ""

    # ── cors ─────────────────────────────────────────────────────────────
    # Comma-separated list of allowed origins.
    allowed_origins: str = "http://localhost:3000,http://localhost:5173"

    @model_validator(mode="after")
    def _no_login_requires_local_mode(self) -> "Settings":
        if self.local_auth_disabled and self.deployment_mode.lower() != "local":
            raise ValueError("local_auth_disabled requires deployment_mode='local'")
        return self

    @property
    def allowed_origins_list(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    """Return a cached Settings singleton."""
    return Settings()
