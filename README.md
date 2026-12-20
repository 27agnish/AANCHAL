# Aanchal

**Every Mother Matters. Every Child Deserves a Healthy Beginning.**

Offline-first maternal & child healthcare platform connecting **Pregnant Mothers**, **ASHA Frontline Workers**, **PHC Doctors**, and **Hospital Administrators** across clinical triage, antenatal care, newborn immunization tracking, hospital bed capacity, OpenStreetMap/OSRM facility navigation, and emergency SOS.

---

## Project Directory Structure

```text
AANCHAL-main/
├── frontend/                         # Original Aanchal HTML/Tailwind Portals (:5173)
│   ├── aanchal_landing_role_portal/  # Landing & Role Selector + images/image_1.png
│   ├── asha_worker/                  # ASHA Field Worker Portal
│   ├── booking/                      # Nearby Facilities & Doctor Appointment Booking
│   ├── hospital_operation_portal/    # Hospital Beds & 108 Intake Operations
│   ├── mother/                       # Mother Care Journey, AI Helper, Vitals & SOS
│   ├── phc_doctor/                   # PHC Doctor Referral Queue & Care Plan Portal
│   ├── shared/aanchal-bridge.js      # Shared FastAPI integration & offline fallback bridge
│   └── favicon.ico / favicon.svg
├── backend/                          # Core FastAPI + SQLAlchemy 2.0 + Pydantic v2 (:8020)
│   ├── app/                          # main.py, core/, database/, models/, schemas/, routers/, services/, utils/
│   ├── tests/                        # Backend API, RBAC, adapter, and sync tests
│   ├── alembic.ini                   # Points script_location -> ../database/migrations
│   └── .env.example
├── database/                         # Centralized migrations, PostgreSQL DDL, seeds & Compose
│   ├── migrations/                   # Alembic env.py & revisions (0001_initial_schema.py)
│   ├── schemas/                      # Compiled PostgreSQL DDL (postgresql_schema.sql)
│   ├── seeds/                        # Idempotent development seed runner (seed_dev.py)
│   ├── docker-compose.yml            # Optional PostgreSQL 16 service
│   └── README.md
├── ai_engine/                        # Clinical AI Engine microservice (:8000)
│   ├── app/                          # Risk scoring, multilingual assistant, referral brief services
│   ├── tests/                        # Clinical & API contract tests
│   └── .env.example
├── maps/                             # Standalone React-Leaflet + OpenStreetMap + OSRM (:5174)
│   ├── src/                          # HealthcareMapPage, Leaflet map, OSRM routing, ward drawer
│   ├── tests/                        # Vitest component, geolocation, OSRM & caching tests
│   ├── package.json
│   └── .env.example
├── maternal-child-healthcare/        # Isolated Auth & Notifications microservice (:8010)
├── api/                              # Vercel Python Serverless ASGI entrypoints (index.py, ai_engine.py)
├── docs/                             # Architecture, API, and setup documentation
├── scripts/                          # Local startup (start_local.sh) & test runner (run_tests.sh)
├── tests/                            # Root cross-portal & end-to-end integration tests
├── requirements.txt                  # Consolidated runtime Python dependencies
├── .env.example                      # Root environment variable template
├── .gitignore
├── vercel.json                       # Vercel static routing + /api/* serverless rewrites
└── README.md
```

---

## Prerequisites

* **Python:** `3.11+`
* **Node.js & npm:** `Node 18+` & `npm 9+` *(required only for standalone `maps/` React-Leaflet explorer & Vitest)*
* **Database:**
  * **Default local dev (`backend/.env`):** Built-in SQLite (`backend/aanchal_dev.db`).
  * **Optional / Production PostgreSQL (`15+`):** Configured via `database/docker-compose.yml` or managed PostgreSQL (`DATABASE_URL`).

---

## Installation & Environment Configuration

### 1. Python Environment (`backend/`, `ai_engine/`, `maternal-child-healthcare/`, `tests/`)
```bash
python3.11 -m venv backend/.venv
source backend/.venv/bin/activate
pip install -r requirements.txt
pip install pytest
```

### 2. Maps Module Dependencies (`maps/`)
```bash
cd maps
npm install
```

### 3. Environment Files
```bash
cp backend/.env.example backend/.env
cp maps/.env.example maps/.env
```
* **`backend/.env`:** Listens on `127.0.0.1:8020`, allows CORS for `:5173` and `:5174`, connects to `:8010` (`AUTH_SERVICE_URL`) and `:8000` (`AI_ENGINE_URL`), and uses `DATABASE_URL=sqlite:///./aanchal_dev.db` by default (switch to `postgresql+psycopg://...` in production).
* **`maps/.env`:** Points `VITE_API_BASE_URL` to `http://127.0.0.1:8020` and configures OSM/CARTO tile & OSRM endpoints.
* **`ai_engine/.env` (optional):** Copy `ai_engine/.env.example` to `ai_engine/.env` and set `LLM_API_KEY` for live Gemini/OpenAI replies (otherwise operates in deterministic `offline-rules` mode).

### 4. Database Initialization & Seed Data
```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python ../database/seeds/seed_dev.py
```

---

## Running the Project Locally (macOS Terminal)

Start every service in one command via [`scripts/start_local.sh`](scripts/start_local.sh):
```bash
./scripts/start_local.sh
```

Or launch each module independently:

1. **AI Engine (`:8000`):**
   ```bash
   cd ai_engine && ../backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
   ```
2. **Auth & Notifications (`:8010`):**
   ```bash
   cd maternal-child-healthcare && ../backend/.venv/bin/python run_modules.py
   ```
3. **Core Backend (`:8020`):**
   ```bash
   cd backend && .venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8020
   ```
4. **Original Aanchal Frontend Portals (`:5173`):**
   ```bash
   cd frontend && ../backend/.venv/bin/python -m http.server 5173 --bind 127.0.0.1
   ```
5. **Standalone Maps Explorer (`:5174`):**
   ```bash
   cd maps && npm run dev
   ```

---

## Accessing Frontend Portals & APIs

| Portal / Service | Local URL |
| :--- | :--- |
| **Landing & Role Selection Portal** | http://127.0.0.1:5173/aanchal_landing_role_portal/code.html |
| **Mother Portal** | http://127.0.0.1:5173/mother/code.html |
| **ASHA Worker Portal** | http://127.0.0.1:5173/asha_worker/code.html |
| **PHC Doctor Portal** | http://127.0.0.1:5173/phc_doctor/code.html |
| **Booking Portal** | http://127.0.0.1:5173/booking/code.html |
| **Hospital Operation Portal** | http://127.0.0.1:5173/hospital_operation_portal/code.html |
| **Interactive Leaflet/OSRM Maps** | http://127.0.0.1:5174 |
| **Core Backend API & Swagger Docs** | http://127.0.0.1:8020/docs (`/api/health`) |
| **AI Engine API & Docs** | http://127.0.0.1:8000/docs (`/api/v1/ai/health`) |
| **Auth & Notifications Health** | http://127.0.0.1:8010/api/health |

---

## Running Tests

```bash
./scripts/run_tests.sh
```
Or individually:
```bash
backend/.venv/bin/pytest -v tests
backend/.venv/bin/pytest -v backend/tests
backend/.venv/bin/pytest -v maternal-child-healthcare/tests
backend/.venv/bin/pytest -v ai_engine/tests
npm --prefix maps run typecheck && npm --prefix maps test && npm --prefix maps run build
```

See [`DEPLOYMENT.md`](DEPLOYMENT.md) for Vercel & managed PostgreSQL deployment instructions.
