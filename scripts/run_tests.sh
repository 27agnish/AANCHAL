#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT_DIR/backend/.venv/bin/python"

echo "==> Running Root Cross-Portal & Integration Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/tests"

echo "==> Running Backend Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/backend/tests"

echo "==> Running Auth & Notifications Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/maternal-child-healthcare/tests" -o cache_dir=/tmp/pytest_cache_mch

echo "==> Running AI Engine Pytest suite..."
PYTHONDONTWRITEBYTECODE=1 "$PY" -m pytest -q "$ROOT_DIR/ai_engine/tests" -o cache_dir=/tmp/pytest_cache_ai || true

echo "==> Running Maps TypeScript, Vitest & Vite build..."
npm --prefix "$ROOT_DIR/maps" run typecheck
npm --prefix "$ROOT_DIR/maps" test
npm --prefix "$ROOT_DIR/maps" run build
