"""Environment-based configuration. No secrets live in the code base."""

from __future__ import annotations

import logging
import secrets
from functools import lru_cache

from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

log = logging.getLogger("quantlab.config")


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_prefix="QL_", extra="ignore")

    env: str = "development"  # development | test | production
    database_url: str = "sqlite:///./quantlab.db"
    secret_key: str = ""
    access_token_minutes: int = 60 * 12
    cookie_name: str = "ql_session"
    cookie_secure: bool = False  # MUST be true behind HTTPS in production
    cookie_samesite: str = "lax"
    cors_origins: str = "http://localhost:3000"
    max_upload_mb: int = 5
    bcrypt_rounds: int = 12
    rate_limit_enabled: bool = True
    seed_sample_data: bool = True
    seed_academy: bool = True
    admin_emails: str = ""  # comma-separated emails allowed to manage Academy content
    # Password-reset e-mail. Without SMTP settings the reset link is written to the API log (development only).
    frontend_url: str = "http://localhost:3000"
    reset_token_minutes: int = 30
    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    smtp_from: str = ""
    # Optional external provider (disabled unless a URL template is configured).
    provider_url_template: str = ""  # e.g. https://example.com/csv?symbol={symbol}&from={start}&to={end}&key={api_key}
    provider_api_key: str = ""
    provider_freshness: str = "delayed"

    @field_validator("env")
    @classmethod
    def _env(cls, v: str) -> str:
        if v not in {"development", "test", "production"}:
            raise ValueError("env must be development, test or production")
        return v

    @property
    def admin_email_set(self) -> set[str]:
        return {e.strip().lower() for e in self.admin_emails.split(",") if e.strip()}

    @property
    def cors_origin_list(self) -> list[str]:
        return [o.strip() for o in self.cors_origins.split(",") if o.strip()]

    def resolved_secret(self) -> str:
        if self.secret_key:
            if len(self.secret_key) < 32:
                raise RuntimeError("QL_SECRET_KEY must be at least 32 characters.")
            return self.secret_key
        if self.env == "production":
            raise RuntimeError("QL_SECRET_KEY is required in production.")
        # Development/test: ephemeral key (sessions reset on restart). Never reused in production.
        if not getattr(self, "_ephemeral", None):
            object.__setattr__(self, "_ephemeral", secrets.token_urlsafe(48))
            log.warning("QL_SECRET_KEY not set: using an ephemeral development key.")
        return self._ephemeral  # type: ignore[attr-defined]


@lru_cache
def get_settings() -> Settings:
    return Settings()
