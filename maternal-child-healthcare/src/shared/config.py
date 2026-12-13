"""Environment configuration for the isolated Auth & Notifications modules."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path

MODULE_ROOT = Path(__file__).resolve().parent.parent.parent


def _get_env_name() -> str:
    return (
        os.getenv("NODE_ENV")
        or os.getenv("ENVIRONMENT")
        or os.getenv("APP_ENV")
        or "development"
    ).strip().lower()


@dataclass(frozen=True)
class Settings:
    APP_NAME: str = "Maternal & Child Healthcare — Auth & Notifications"
    ENVIRONMENT: str = _get_env_name()
    IS_PRODUCTION: bool = _get_env_name() == "production"

    # Server
    HOST: str = os.getenv("HOST", "127.0.0.1")
    PORT: int = int(os.getenv("PORT", "8010"))

    # Database
    DATABASE_PATH: str = os.getenv(
        "MCH_DATABASE_PATH",
        str(MODULE_ROOT / "data" / "mch_auth_notifications.db"),
    )

    # JWT / Session
    JWT_SECRET: str = os.getenv(
        "JWT_SECRET",
        "kiit-hackathon-2027-mch-dev-secret-change-in-production",
    )
    AUTH_COOKIE_NAME: str = os.getenv("AUTH_COOKIE_NAME", "mch_access_token")
    SESSION_TTL_HOURS: int = int(os.getenv("SESSION_TTL_HOURS", "24"))
    REMEMBER_ME_DAYS: int = int(os.getenv("REMEMBER_ME_DAYS", "30"))

    # Role Registration Codes
    ADMIN_SETUP_CODE: str = os.getenv("ADMIN_SETUP_CODE", "")
    HACKATHON_ADMIN_FALLBACK_CODE: str = "KIIT-MCH-ADMIN-2027"
    DOCTOR_INVITE_CODE: str = os.getenv("DOCTOR_INVITE_CODE", "")

    # OTP & Rate Limiting
    OTP_EXPIRY_MINUTES: int = int(os.getenv("OTP_EXPIRY_MINUTES", "10"))
    OTP_MAX_ATTEMPTS: int = int(os.getenv("OTP_MAX_ATTEMPTS", "5"))
    RATE_LIMIT_MAX_ATTEMPTS: int = int(os.getenv("RATE_LIMIT_MAX_ATTEMPTS", "10"))
    RATE_LIMIT_WINDOW_SECONDS: int = int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "900"))

    # External Delivery Providers (optional; falls back to MockChannelProvider when unset)
    TWILIO_ACCOUNT_SID: str = os.getenv("TWILIO_ACCOUNT_SID", "")
    TWILIO_AUTH_TOKEN: str = os.getenv("TWILIO_AUTH_TOKEN", "")
    TWILIO_FROM_NUMBER: str = os.getenv("TWILIO_FROM_NUMBER", "")

    SMTP_HOST: str = os.getenv("SMTP_HOST", "")
    SMTP_PORT: int = int(os.getenv("SMTP_PORT", "587"))
    SMTP_USER: str = os.getenv("SMTP_USER", "")
    SMTP_PASSWORD: str = os.getenv("SMTP_PASSWORD", "")
    SMTP_FROM_EMAIL: str = os.getenv("SMTP_FROM_EMAIL", "")

    FCM_SERVER_KEY: str = os.getenv("FCM_SERVER_KEY", "")
    FCM_PROJECT_ID: str = os.getenv("FCM_PROJECT_ID", "")


def get_settings() -> Settings:
    """Return a fresh Settings snapshot reflecting current environment variables."""
    env_name = _get_env_name()
    return Settings(
        ENVIRONMENT=env_name,
        IS_PRODUCTION=(env_name == "production"),
        HOST=os.getenv("HOST", "127.0.0.1"),
        PORT=int(os.getenv("PORT", "8010")),
        DATABASE_PATH=os.getenv(
            "MCH_DATABASE_PATH",
            str(MODULE_ROOT / "data" / "mch_auth_notifications.db"),
        ),
        JWT_SECRET=os.getenv(
            "JWT_SECRET",
            "kiit-hackathon-2027-mch-dev-secret-change-in-production",
        ),
        AUTH_COOKIE_NAME=os.getenv("AUTH_COOKIE_NAME", "mch_access_token"),
        SESSION_TTL_HOURS=int(os.getenv("SESSION_TTL_HOURS", "24")),
        REMEMBER_ME_DAYS=int(os.getenv("REMEMBER_ME_DAYS", "30")),
        ADMIN_SETUP_CODE=os.getenv("ADMIN_SETUP_CODE", ""),
        DOCTOR_INVITE_CODE=os.getenv("DOCTOR_INVITE_CODE", ""),
        OTP_EXPIRY_MINUTES=int(os.getenv("OTP_EXPIRY_MINUTES", "10")),
        OTP_MAX_ATTEMPTS=int(os.getenv("OTP_MAX_ATTEMPTS", "5")),
        RATE_LIMIT_MAX_ATTEMPTS=int(os.getenv("RATE_LIMIT_MAX_ATTEMPTS", "10")),
        RATE_LIMIT_WINDOW_SECONDS=int(os.getenv("RATE_LIMIT_WINDOW_SECONDS", "900")),
        TWILIO_ACCOUNT_SID=os.getenv("TWILIO_ACCOUNT_SID", ""),
        TWILIO_AUTH_TOKEN=os.getenv("TWILIO_AUTH_TOKEN", ""),
        TWILIO_FROM_NUMBER=os.getenv("TWILIO_FROM_NUMBER", ""),
        SMTP_HOST=os.getenv("SMTP_HOST", ""),
        SMTP_PORT=int(os.getenv("SMTP_PORT", "587")),
        SMTP_USER=os.getenv("SMTP_USER", ""),
        SMTP_PASSWORD=os.getenv("SMTP_PASSWORD", ""),
        SMTP_FROM_EMAIL=os.getenv("SMTP_FROM_EMAIL", ""),
        FCM_SERVER_KEY=os.getenv("FCM_SERVER_KEY", ""),
        FCM_PROJECT_ID=os.getenv("FCM_PROJECT_ID", ""),
    )
