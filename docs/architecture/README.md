# Aanchal Architecture Overview

```
frontend/ (:5174 React + TypeScript + Vite)
  ├── imports Maps UI & services from maps/src/
  ├── preserves legacy static HTML mockups in frontend/prototypes/
  └── calls Core Backend (:8020) over HTTP/JSON

backend/ (:8020 FastAPI + SQLAlchemy 2.0 + Pydantic v2)
  ├── ORM models in backend/app/models/ & Alembic migrations in database/migrations/
  ├── delegates clinical risk/assistant/handoff calls to AI_engine/ (:8000)
  └── integrates auth & delivery forwarding with maternal-child-healthcare/ (:8010)
```
