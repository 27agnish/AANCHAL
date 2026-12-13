#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT_DIR/backend/.venv/bin/python"

echo "==> Running Backend Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/backend/tests"

echo "==> Running Auth & Notifications Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/maternal-child-healthcare/tests" -o cache_dir=/tmp/pytest_cache_mch

echo "==> Running AI Engine Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/AI_engine/tests" -o cache_dir=/tmp/pytest_cache_ai || true

echo "==> Running Frontend + Maps TypeScript, Vitest & Vite build..."
npm --prefix "$ROOT_DIR/frontend" run typecheck
npm --prefix "$ROOT_DIR/frontend" test
npm --prefix "$ROOT_DIR/frontend" run build
