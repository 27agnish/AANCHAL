"""Pytest fixtures for isolated temporary SQLite databases and FastAPI TestClient."""

from __future__ import annotations

import os
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from src.app import create_app
from src.modules.auth.rate_limiter import rate_limiter
from src.shared.database import init_db, reset_db_cache


@pytest.fixture()
def client(tmp_path: Path, monkeypatch: pytest.MonkeyPatch):
    db_file = tmp_path / "test_mch.db"
    monkeypatch.setenv("MCH_DATABASE_PATH", str(db_file))
    monkeypatch.setenv("ENVIRONMENT", "development")
    monkeypatch.delenv("NODE_ENV", raising=False)
    monkeypatch.delenv("DOCTOR_INVITE_CODE", raising=False)
    monkeypatch.delenv("ADMIN_SETUP_CODE", raising=False)

    reset_db_cache()
    rate_limiter.reset_all()
    init_db(str(db_file))

    app = create_app()
    with TestClient(app) as test_client:
        yield test_client

    reset_db_cache()
    rate_limiter.reset_all()
