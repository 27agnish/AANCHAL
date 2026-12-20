"""Environment-based configuration for Aanchal Backend."""

from __future__ import annotations

from functools import lru_cache
import os
from pathlib import Path
from typing import Any
from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_BACKEND_DIR = Path(__file__).resolve().parents[2]
_DEV_DEFAULT_JWT_SECRET = "change-me-dev-only-aanchal-secret-key-min-32-chars"
_DEV_DEFAULT_JWT_SECRETS = {
    _DEV_DEFAULT_JWT_SECRET,
    "kiit-hackathon-2027-mch-dev-secret-change-in-production",
}


class Settings(BaseSettings):
    """Runtime settings loaded from environment variables or .env."""

    environment: str = Field(default="development", alias="ENVIRONMENT")
    app_name: str = Field(
        default="Aanchal Maternal & Child Healthcare API",
        alias="APP_NAME",
    )
    host: str = Field(default="127.0.0.1", alias="HOST")
    port: int = Field(default=8020, alias="PORT")

    database_url: str = Field(
        default="postgresql+psycopg://postgres:postgres@localhost:5432/aanchal_db",
        alias="DATABASE_URL",
    )
    sql_echo: bool = Field(default=False, alias="SQL_ECHO")

    cors_origins_raw: str = Field(
        default="http://localhost:5173,http://127.0.0.1:5173,http://localhost:5174,http://127.0.0.1:5174",
        alias="CORS_ORIGINS",
    )

    jwt_secret: str = Field(default=_DEV_DEFAULT_JWT_SECRET, alias="JWT_SECRET")
    jwt_algorithm: str = Field(default="HS256", alias="JWT_ALGORITHM")
    session_ttl_hours: int = Field(default=24, alias="SESSION_TTL_HOURS")
    auth_cookie_name: str = Field(default="mch_access_token", alias="AUTH_COOKIE_NAME")

    auth_service_url: str = Field(default="", alias="AUTH_SERVICE_URL")
    ai_engine_url: str = Field(default="http://127.0.0.1:8000", alias="AI_ENGINE_URL")
    service_timeout_seconds: float = Field(default=8.0, alias="SERVICE_TIMEOUT_SECONDS")

    rate_limit_max_attempts: int = Field(default=60, alias="RATE_LIMIT_MAX_ATTEMPTS")
    rate_limit_window_seconds: int = Field(default=60, alias="RATE_LIMIT_WINDOW_SECONDS")
    trusted_proxies_raw: str = Field(default="", alias="TRUSTED_PROXIES")

    model_config = SettingsConfigDict(
        env_file=(str(_BACKEND_DIR / ".env"), ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
        populate_by_name=True,
    )

    @model_validator(mode="before")
    @classmethod
    def fallback_vercel_postgres_env(cls, data: Any) -> Any:
        if not isinstance(data, dict):
            return data
        has_db_key = any(k in data and str(data[k]).strip() for k in ("database_url", "DATABASE_URL"))
        if not has_db_key and not (os.getenv("DATABASE_URL") or "").strip():
            for env_key in ("POSTGRES_URL_NON_POOLING", "POSTGRES_URL", "POSTGRES_PRISMA_URL"):
                val = (os.getenv(env_key) or "").strip()
                if val:
                    data = dict(data)
                    data["DATABASE_URL"] = val
                    break
        return data

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production"

    @property
    def cors_origins(self) -> list[str]:
        origins = [o.strip() for o in self.cors_origins_raw.split(",") if o.strip()]
        if self.is_production and "*" in origins:
            raise ValueError("Wildcard '*' CORS origin is forbidden in production.")
        for env_host_key in ("VERCEL_URL", "VERCEL_PROJECT_PRODUCTION_URL"):
            host = (os.getenv(env_host_key) or "").strip().removeprefix("https://").removeprefix("http://").strip("/")
            if host:
                origin = f"https://{host}"
                if origin not in origins:
                    origins.append(origin)
        return origins or ["http://localhost:5173"]

    @property
    def trusted_proxies(self) -> set[str]:
        return {p.strip() for p in self.trusted_proxies_raw.split(",") if p.strip()}

    @model_validator(mode="after")
    def validate_production_security(self) -> "Settings":
        if self.jwt_algorithm.upper() != "HS256":
            raise ValueError("Only HS256 JWT signing is supported.")
        if self.is_production:
            if (
                not self.jwt_secret
                or self.jwt_secret in _DEV_DEFAULT_JWT_SECRETS
                or len(self.jwt_secret) < 32
            ):
                raise ValueError(
                    "Production startup blocked: JWT_SECRET must be set to a strong >=32-char secret."
                )
            if self.database_url.strip().lower().startswith("sqlite"):
                raise ValueError(
                    "Production startup blocked: SQLite is not supported in production. Configure PostgreSQL DATABASE_URL."
                )
        return self


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    """Return cached application settings."""
    return Settings()
