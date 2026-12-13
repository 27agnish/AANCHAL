"""Pytest fixtures providing isolated test DB sessions and FastAPI TestClient."""

from __future__ import annotations

from pathlib import Path

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.core.config import Settings
from app.core.rate_limiter import rate_limiter
from app.database.base import Base
from app.database.seed import seed_development_data
from app.database.session import get_db
from app.main import create_app
import app.models  # noqa: F401


@pytest.fixture()
def db_session(tmp_path: Path):
    db_file = tmp_path / "test_aanchal.db"
    engine = create_engine(
        f"sqlite:///{db_file}",
        connect_args={"check_same_thread": False},
    )
    Base.metadata.create_all(bind=engine)
    TestingSession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    session = TestingSession()
    seed_development_data(session)
    session.close()

    yield TestingSession

    Base.metadata.drop_all(bind=engine)
    engine.dispose()


@pytest.fixture()
def client(db_session):
    rate_limiter.reset_all()
    app = create_app(Settings(ENVIRONMENT="development"))

    def _override_get_db():
        session = db_session()
        try:
            yield session
            session.commit()
        except Exception:
            session.rollback()
            raise
        finally:
            session.close()

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as tc:
        yield tc
    app.dependency_overrides.clear()
    rate_limiter.reset_all()
