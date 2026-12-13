# Aanchal

**Every Mother Matters. Every Child Deserves a Healthy Beginning.**

Offline-first maternal & child healthcare platform connecting **Pregnant Mothers**, **ASHA Frontline Workers**, **PHC Doctors**, and **Hospital Administrators** across clinical triage, antenatal care, newborn immunization tracking, hospital bed capacity, OpenStreetMap/OSRM facility navigation, and emergency SOS.

---

## Project Directory Structure

```text
AANCHAL-main/
├── frontend/                   # Unified React 18 + TypeScript + Vite web app (:5174)
│   ├── src/                    # App shell, role dashboards (Landing, Mother, ASHA, Doctor, Booking/Maps, Hospital)
│   ├── prototypes/             # Legacy static HTML UI mockups preserved for reference
│   ├── public/                 # Static frontend public assets
│   ├── tests/                  # Frontend portal & network resilience tests
│   ├── package.json            # Frontend + Maps shared npm dependencies & scripts
│   ├── tsconfig.json           # TypeScript config (includes frontend/ + maps/)
│   ├── vite.config.ts          # Vite + Vitest config with @maps alias
│   └── .env.example
├── maps/                       # Dedicated Healthcare Maps & OSRM Routing module
│   ├── src/                    # HealthcareMap, FacilityMarker, FacilityList, FacilityDetailsDrawer,
│   │                           # BookingModal, SosModal, useFacilities, useGeolocation, useOsrmRoute, osrmService
│   ├── tests/                  # Maps unit, geolocation, OSRM, offline cache, & booking drawer tests
│   └── README.md
├── backend/                    # Core FastAPI + SQLAlchemy 2.0 + Pydantic v2 backend (:8020)
│   ├── app/                    # main.py, core/, database/, models/, schemas/, routers/, services/, utils/
│   ├── tests/                  # Pytest API, RBAC, adapter, and extended sync tests
│   ├── alembic.ini             # Points script_location -> ../database/migrations
│   ├── requirements.txt
│   └── .env.example
├── database/                   # Centralized database migrations, schemas, seeds & Postgres compose
│   ├── migrations/             # Alembic env.py & revisions (0001_initial_schema.py)
│   ├── schemas/                # Compiled PostgreSQL 16 DDL (postgresql_schema.sql)
│   ├── seeds/                  # Idempotent development seed runner (seed_dev.py)
│   ├── docker-compose.yml      # Local PostgreSQL 16 service
│   └── README.md
├── AI_engine/                  # Dedicated AI Clinical Engine microservice (:8000)
│   ├── app/                    # Risk scoring, multilingual assistant, referral brief services
│   ├── frontend_reference/     # Offline-parity reference client
│   ├── tests/                  # Pytest clinical/API suites
│   ├── pyproject.toml
│   ├── requirements.txt
│   └── .env.example
├── maternal-child-healthcare/  # Isolated Auth & Notifications microservice (:8010)
├── docs/                       # Architecture, API, and local setup documentation
├── scripts/                    # Helper scripts (start_local.sh, run_tests.sh)
├── .gitignore
└── README.md
```

---

## Prerequisites

* **Python:** `3.11+` (verified on `Python 3.11.15`)
* **Node.js & npm:** `Node 18+` & `npm 9+` (verified on `Node v26.10.0`, `npm 11.19.1`)
* **Database:**
  * **Zero-setup local dev (default in `backend/.env`):** Built-in SQLite (`backend/aanchal_dev.db`).
  * **Optional PostgreSQL (`15+`):** Configured via `database/docker-compose.yml` or local Homebrew PostgreSQL (`brew install postgresql@16`).
* **Internet access (optional):** Required for live OpenStreetMap tiles, public OSRM routing, or external Gemini LLM responses (`offline-rules`, tile failure banners, and cached facility directories operate cleanly offline).

---

## Installation & Environment Configuration

### 1. Backend & Python Environment (`backend/`, `AI_engine/`, `maternal-child-healthcare/`)
```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
```

### 2. Frontend & Maps Dependencies (`frontend/` + `maps/`)
```bash
cd frontend
npm install
```

### 3. Environment Files
```bash
cp backend/.env.example backend/.env
cp frontend/.env.example frontend/.env
```
* **`backend/.env`:** Listens on `127.0.0.1:8020`, allows CORS for `:5173` and `:5174`, connects to `:8010` (`AUTH_SERVICE_URL`) and `:8000` (`AI_ENGINE_URL`), and uses `DATABASE_URL=sqlite:///./aanchal_dev.db` by default (uncomment the `postgresql+psycopg://` line when PostgreSQL is running).
* **`frontend/.env`:** Points `VITE_API_BASE_URL` to `http://127.0.0.1:8020` and configures OSM tiles & OSRM routing endpoints.
* **`AI_engine/` (optional):** Copy `AI_engine/.env.example` to `AI_engine/.env` and set `LLM_API_KEY` for live Gemini/OpenAI responses (otherwise runs deterministically in `offline-rules` mode).

### 4. Database Initialization & Seed Data
```bash
cd backend
.venv/bin/alembic upgrade head
.venv/bin/python ../database/seeds/seed_dev.py
```

---

## Running the Project Locally (macOS Terminal)

Run all services in one terminal via `./scripts/start_local.sh`, or launch each service independently:

### 1. Database (if using PostgreSQL)
```bash
docker compose -f database/docker-compose.yml up -d
# Skip if using default local SQLite backend/aanchal_dev.db
```

### 2. AI Engine (`:8000`)
```bash
cd AI_engine
../backend/.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### 3. Auth & Notifications (`:8010`)
```bash
cd maternal-child-healthcare
../backend/.venv/bin/python run_modules.py
```

### 4. Core Backend (`:8020`)
```bash
cd backend
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8020
```

### 5. Unified React Frontend & Maps (`:5174`)
```bash
cd frontend
npm run dev
```

*(Optional legacy static HTML mockups: `cd frontend/prototypes && python3.11 -m http.server 5173 --bind 127.0.0.1`)*

---

## Local URLs

| Service | URL |
| :--- | :--- |
| **Unified React Frontend & Maps UI** | http://127.0.0.1:5174 (`#/`, `#/mother`, `#/asha`, `#/doctor`, `#/maps`, `#/hospital`) |
| **Core Backend API** | http://127.0.0.1:8020 |
| **Core Backend Swagger Docs** | http://127.0.0.1:8020/docs |
| **Core Backend Health Check** | http://127.0.0.1:8020/api/health |
| **Auth & Notifications Health** | http://127.0.0.1:8010/api/health |
| **AI Engine API & Health** | http://127.0.0.1:8000/api/v1/ai/health (`docs`: http://127.0.0.1:8000/docs) |

---

## Running Tests

```bash
./scripts/run_tests.sh
```
Or individually:
```bash
backend/.venv/bin/pytest -v backend/tests
backend/.venv/bin/pytest -v maternal-child-healthcare/tests
backend/.venv/bin/pytest -v AI_engine/tests
npm --prefix frontend run typecheck && npm --prefix frontend test && npm --prefix frontend run build
```
