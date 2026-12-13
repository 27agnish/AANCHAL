# Aanchal Local Setup Guide

1. **Python environment:** `backend/.venv` provides all packages required by `backend/`, `AI_engine/`, `database/seeds/`, and `maternal-child-healthcare/`.
2. **Frontend & Maps dependencies:** Located in `frontend/node_modules/` (`cd frontend && npm install`).
3. **Environment variables:** Copy `backend/.env.example` → `backend/.env` and `frontend/.env.example` → `frontend/.env`.
4. **Database initialization:** Run `cd backend && .venv/bin/alembic upgrade head && .venv/bin/python ../database/seeds/seed_dev.py`.
5. **Startup:** See root `README.md` or run `./scripts/start_local.sh`.
