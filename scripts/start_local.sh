#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PY="$ROOT_DIR/backend/.venv/bin/python"

cleanup() {
  echo ""
  echo "Stopping local Aanchal development services..."
  for pid in ${PIDS:-}; do
    kill "$pid" 2>/dev/null || true
  done
}
trap cleanup EXIT INT TERM

echo "Starting AI Engine on http://127.0.0.1:8000 ..."
(cd "$ROOT_DIR/AI_engine" && "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8000) &
PIDS="$!"

echo "Starting Auth & Notifications on http://127.0.0.1:8010 ..."
(cd "$ROOT_DIR/maternal-child-healthcare" && "$PY" run_modules.py) &
PIDS="$PIDS $!"

echo "Starting Core Backend on http://127.0.0.1:8020 ..."
(cd "$ROOT_DIR/backend" && "$PY" -m uvicorn app.main:app --host 127.0.0.1 --port 8020) &
PIDS="$PIDS $!"

echo "Starting Unified React Frontend + Maps on http://127.0.0.1:5174 ..."
npm --prefix "$ROOT_DIR/frontend" run dev &
PIDS="$PIDS $!"

wait
