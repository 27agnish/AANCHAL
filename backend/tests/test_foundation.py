"""Phase 3 backend foundation tests (config, security, geo utils, ORM schema)."""

from __future__ import annotations

import pytest

from app.core.config import Settings
from app.core.security import create_access_token, decode_access_token, hash_password, verify_password
from app.database.base import Base
import app.models  # noqa: F401
from app.utils.geo import haversine_km, validate_coordinates
from app.utils.logging import mask_identifier, mask_phone


def test_production_rejects_default_jwt_secret():
    with pytest.raises(ValueError, match="JWT_SECRET"):
        Settings(ENVIRONMENT="production")


def test_production_rejects_wildcard_cors():
    cfg = Settings(
        ENVIRONMENT="production",
        JWT_SECRET="a-very-strong-production-secret-32-chars-minimum",
        DATABASE_URL="postgresql+psycopg://postgres:postgres@localhost:5432/aanchal_db",
        CORS_ORIGINS="*",
    )
    with pytest.raises(ValueError, match="Wildcard"):
        _ = cfg.cors_origins


def test_production_rejects_sqlite_database():
    with pytest.raises(ValueError, match="SQLite"):
        Settings(
            ENVIRONMENT="production",
            JWT_SECRET="a-very-strong-production-secret-32-chars-minimum",
            DATABASE_URL="sqlite:///./aanchal_dev.db",
        )


def test_scrypt_password_and_jwt_roundtrip():
    hashed = hash_password("StrongPass1")
    assert verify_password("StrongPass1", hashed) is True
    assert verify_password("WrongPass1", hashed) is False

    token, expires_at = create_access_token(user_id="usr-1", role="ASHA", token_version=2)
    assert expires_at.endswith("Z")
    claims = decode_access_token(token)
    assert claims is not None
    assert claims["sub"] == "usr-1"
    assert claims["role"] == "ASHA"
    assert claims["ver"] == 2


def test_haversine_and_coordinate_validation():
    dist = haversine_km(26.8467, 80.9462, 26.8612, 80.9714)
    assert 2.5 <= dist <= 4.0

    with pytest.raises(ValueError):
        validate_coordinates(95.0, 80.0)
    with pytest.raises(ValueError):
        validate_coordinates(26.0, 190.0)


def test_pii_masking_helpers():
    assert mask_phone("9876543210") == "******3210"
    assert mask_identifier("priya@example.com") == "pr***@example.com"


def test_all_14_core_tables_registered_in_metadata():
    expected = {
        "users",
        "mothers",
        "pregnancy_records",
        "anc_checkups",
        "newborns",
        "vaccination_records",
        "referrals",
        "doctor_care_instructions",
        "hospitals",
        "healthcare_facilities",
        "hospital_beds",
        "appointment_bookings",
        "sos_requests",
        "notifications",
        "sync_idempotency_logs",
    }
    assert expected.issubset(set(Base.metadata.tables.keys()))


def test_database_url_normalization_for_postgres_and_relative_sqlite():
    from app.database.session import normalize_database_url

    assert normalize_database_url("postgres://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    assert normalize_database_url("postgresql://u:p@host:5432/db") == "postgresql+psycopg://u:p@host:5432/db"
    norm_sqlite = normalize_database_url("sqlite:///./aanchal_dev.db")
    assert norm_sqlite.startswith("sqlite:///") and norm_sqlite.endswith("/backend/aanchal_dev.db")


def test_ai_languages_returns_200_fallback_when_ai_engine_offline(client):
    res = client.get("/api/ai/languages")
    assert res.status_code == 200
    body = res.json()
    assert body["success"] is True
    assert len(body["data"]["languages"]) >= 22
