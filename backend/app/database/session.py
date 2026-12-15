"""PostgreSQL SQLAlchemy engine, session factory, and FastAPI DB dependency."""

from __future__ import annotations

from collections.abc import Iterator
from functools import lru_cache
import os
from pathlib import Path

from sqlalchemy import Engine, create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker
from sqlalchemy.pool import NullPool

from app.core.config import get_settings

_BACKEND_DIR = Path(__file__).resolve().parents[2]


def normalize_database_url(raw_url: str) -> str:
    """Normalize PostgreSQL driver prefixes and relative SQLite paths cleanly."""
    url = raw_url.strip()
    if url.startswith("postgres://"):
        return "postgresql+psycopg://" + url[len("postgres://") :]
    if url.startswith("postgresql://"):
        return "postgresql+psycopg://" + url[len("postgresql://") :]
    if url.startswith("sqlite:///./"):
        rel_path = url[len("sqlite:///./") :]
        return f"sqlite:///{(_BACKEND_DIR / rel_path).resolve()}"
    return url


@lru_cache(maxsize=4)
def get_engine(database_url: str | None = None) -> Engine:
    """Create and cache a SQLAlchemy engine for PostgreSQL (or test URL)."""
    settings = get_settings()
    url = normalize_database_url(database_url or settings.database_url)
    connect_args: dict[str, object] = {}
    kwargs: dict[str, object] = {"echo": settings.sql_echo, "pool_pre_ping": True}
    if url.startswith("sqlite"):
        connect_args["check_same_thread"] = False
    elif os.getenv("VERCEL") or os.getenv("SERVERLESS") == "1":
        # Serverless functions must not hold persistent QueuePool connections across invocations.
        kwargs["poolclass"] = NullPool
    return create_engine(
        url,
        connect_args=connect_args,
        **kwargs,
    )


def get_session_factory(database_url: str | None = None) -> sessionmaker[Session]:
    return sessionmaker(
        bind=get_engine(database_url),
        autoflush=False,
        autocommit=False,
        expire_on_commit=False,
    )


def get_db() -> Iterator[Session]:
    """Yield a transactional SQLAlchemy session per request."""
    session = get_session_factory()()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def check_db_connectivity() -> bool:
    """Verify database connectivity via lightweight SELECT 1."""
    try:
        with get_engine().connect() as conn:
            conn.execute(text("SELECT 1"))
        return True
    except Exception:
        return False


def check_schema_ready() -> bool:
    """Check whether core application tables exist in the connected database."""
    try:
        engine = get_engine()
        return bool(inspect(engine).has_table("healthcare_facilities"))
    except Exception:
        return False
