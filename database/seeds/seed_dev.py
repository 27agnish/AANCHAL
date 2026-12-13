"""Standalone database seed runner invoking backend/app/database/seed.py without duplicating data."""

from __future__ import annotations

from pathlib import Path
import os
import sys

ROOT = Path(__file__).resolve().parents[2]
BACKEND_DIR = ROOT / "backend"
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

os.chdir(BACKEND_DIR)

from app.database.seed import seed_development_data  # noqa: E402
from app.database.session import check_db_connectivity, get_session_factory  # noqa: E402


def main() -> None:
    if not check_db_connectivity():
        raise SystemExit("Database connectivity check failed. Verify DATABASE_URL in backend/.env.")
    db = get_session_factory()()
    try:
        counts = seed_development_data(db)
        db.commit()
        print(f"Seed complete: {counts}")
    finally:
        db.close()


if __name__ == "__main__":
    main()
