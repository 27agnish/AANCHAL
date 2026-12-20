# Aanchal Local Setup Guide

1. **Python environment:** `backend/.venv` provides all packages required by `backend/`, `ai_engine/`, `database/seeds/`, and `maternal-child-healthcare/`.
2. **Maps dependencies:** Located in `maps/node_modules/` (`cd maps && npm install`).
3. **Environment variables:** Copy `backend/.env.example` → `backend/.env` and `maps/.env.example` → `maps/.env`.
4. **Database initialization:** Run `cd backend && .venv/bin/alembic upgrade head && .venv/bin/python ../database/seeds/seed_dev.py`.
5. **Startup:** See root `README.md` or run `./scripts/start_local.sh`.
