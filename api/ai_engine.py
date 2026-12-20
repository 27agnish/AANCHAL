"""Vercel Python Serverless ASGI entrypoint for the MaaSathi Clinical AI Engine."""

from __future__ import annotations

from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
AI_ENGINE_DIR = next(
    (ROOT_DIR / name for name in ("ai_engine", "AI_engine") if (ROOT_DIR / name).is_dir()),
    ROOT_DIR / "ai_engine",
)
if str(AI_ENGINE_DIR) not in sys.path:
    sys.path.insert(0, str(AI_ENGINE_DIR))

from app.main import app  # noqa: E402, F401
