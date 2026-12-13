# Aanchal Database Resources (`database/`)

Centralized database migrations, PostgreSQL DDL snapshots, Docker Compose definition, and development seed runner.

> Note: SQLAlchemy ORM models remain inside `backend/app/models/` and `backend/app/database/` where FastAPI services import them directly.

---

## Contents

* `migrations/` — Alembic environment & revisions (`0001_initial_schema.py`), referenced from `backend/alembic.ini` (`script_location = ../database/migrations`).
* `schemas/postgresql_schema.sql` — Compiled PostgreSQL 16 DDL across all 15 tables, constraints, and indexes.
* `seeds/seed_dev.py` — Idempotent seed entrypoint invoking `backend/app/database/seed.py`.
* `docker-compose.yml` — Optional local PostgreSQL 16 container (`aanchal_db` on port `5432`).

---

## Commands (run from `backend/`)

```bash
# Run migrations against configured DATABASE_URL (SQLite dev fallback or PostgreSQL)
cd backend
.venv/bin/alembic upgrade head

# Populate sample users, facilities, hospitals, beds, and clinical records
.venv/bin/python ../database/seeds/seed_dev.py
```

### Using PostgreSQL via Docker Compose

```bash
docker compose -f database/docker-compose.yml up -d
# Then enable the postgresql+psycopg:// DATABASE_URL line in backend/.env and run alembic upgrade head
```
