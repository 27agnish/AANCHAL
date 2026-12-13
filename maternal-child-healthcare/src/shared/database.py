"""SQLite database singleton and migration initializer for Auth & Notifications."""

from __future__ import annotations

import sqlite3
import threading
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterator

from .config import get_settings

SCHEMA_FILE = Path(__file__).resolve().parent / "schema.sql"
_INIT_LOCK = threading.Lock()
_INITIALIZED_PATHS: set[str] = set()


def utc_now_iso() -> str:
    """Return current UTC timestamp in ISO-8601 format with milliseconds and Z suffix."""
    return datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def _ensure_parent_dir(db_path: str) -> None:
    if db_path != ":memory:":
        Path(db_path).parent.mkdir(parents=True, exist_ok=True)


def init_db(db_path: str | None = None) -> str:
    """Initialize SQLite schema idempotently for the given database path."""
    resolved = db_path or get_settings().DATABASE_PATH
    _ensure_parent_dir(resolved)
    schema_sql = SCHEMA_FILE.read_text(encoding="utf-8")
    with _INIT_LOCK:
        conn = sqlite3.connect(resolved, check_same_thread=False)
        try:
            conn.executescript(schema_sql)
            conn.commit()
            _INITIALIZED_PATHS.add(resolved)
        finally:
            conn.close()
    return resolved


def reset_db_cache(db_path: str | None = None) -> None:
    """Clear initialization cache (useful for isolated pytest temporary databases)."""
    with _INIT_LOCK:
        if db_path is None:
            _INITIALIZED_PATHS.clear()
        else:
            _INITIALIZED_PATHS.discard(db_path)


@contextmanager
def get_db(db_path: str | None = None) -> Iterator[sqlite3.Connection]:
    """Yield a configured SQLite connection with Row factory and foreign keys enabled."""
    resolved = db_path or get_settings().DATABASE_PATH
    if resolved not in _INITIALIZED_PATHS:
        init_db(resolved)
    conn = sqlite3.connect(resolved, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    try:
        yield conn
        conn.commit()
    except Exception:
        conn.rollback()
        raise
    finally:
        conn.close()
