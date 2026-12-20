# Aanchal — Production & Vercel Deployment Guide

This guide documents how to deploy **Anchal** from GitHub to **Vercel** cleanly and safely without sacrificing authentication security, PostgreSQL persistence, Maps routing, or clinical AI risk scoring.

---

## 1. Deployment Architecture Overview

```mermaid
flowchart LR
    Browser["Browser / Mobile PWA<br/>(Original Portals + Maps)"]
    VercelStatic["Vercel CDN<br/>(frontend/ 6 Portals + bridge.js)"]
    VercelBackend["Vercel Serverless Python<br/>api/index.py -> backend/"]
    VercelAI["Vercel Serverless Python (or Render)<br/>api/ai_engine.py -> ai_engine/"]
    Postgres[("Managed PostgreSQL<br/>(Neon / Supabase / Railway)")]
    MCH["External Persistent Host<br/>maternal-child-healthcare/ (Optional)<br/>Render / Railway + Disk"]
    ExternalGeo["OpenStreetMap Tiles & OSRM<br/>(HTTPS Public / Self-Hosted)"]

    Browser --> VercelStatic
    Browser -->|"/api/*"| VercelBackend
    Browser -->|"Tiles & Driving Routes"| ExternalGeo
    VercelBackend -->|"DATABASE_URL (NullPool)"| Postgres
    VercelBackend -->|"AI_ENGINE_URL (HTTPS)"| VercelAI
    VercelBackend -.->|"AUTH_SERVICE_URL (Optional)"| MCH
```

---

## 2. Service Hosting Classification

### A. Deployable Directly on Vercel
| Module | Vercel Entrypoint / Build | Notes |
| :--- | :--- | :--- |
| **Original Frontend Portals** (`frontend/`) | Static HTML + Tailwind + `shared/aanchal-bridge.js` | Serves all 6 original portals (`aanchal_landing_role_portal`, `mother`, `asha_worker`, `phc_doctor`, `booking`, `hospital_operation_portal`) via [`vercel.json`](vercel.json) rewrites (`/`, `/mother`, `/asha`, `/doctor`, `/booking`, `/hospital`) and relative `/api/*` calls. |
| **Standalone Maps Explorer** (`maps/`) | React + Vite (`npm --prefix maps run build`) | Optional standalone React-Leaflet/OSRM app (`maps/dist`); set `VITE_API_BASE_URL` to your deployed backend URL if hosted separately. |
| **Core Backend** (`backend/`) | Serverless Python (`api/index.py`) | Handles all `/api/*` healthcare, RBAC, facilities, beds, bookings, SOS, notifications, and offline sync routes. **Requires external PostgreSQL (`DATABASE_URL`)**; uses SQLAlchemy `NullPool` automatically when `VERCEL` is set. |
| **AI Clinical Engine** (`ai_engine/`) | Serverless Python (`api/ai_engine.py`) | Lightweight FastAPI + deterministic clinical rules + `httpx` Gemini/OpenAI client (zero heavy ML frameworks/weights). Routed via `/api/v1/ai/*`. |

### B. Services Requiring External Persistent Hosting
| Module | Why Not Vercel Serverless | Recommended Host |
| :--- | :--- | :--- |
| **Isolated Auth & Notifications** (`maternal-child-healthcare/`) | Persists users, OTPs, and delivery logs in a local SQLite file (`MCH_DATABASE_PATH=./data/mch_auth_notifications.db`). Vercel serverless filesystems are read-only/ephemeral across invocations. | **Optional:** Only needed if you explicitly configure `AUTH_SERVICE_URL` for Twilio/SMTP/FCM delivery. Host on **Render**, **Railway**, or **Fly.io** with a persistent volume (or leave `AUTH_SERVICE_URL` empty to use Core Backend's PostgreSQL auth & in-app notifications). |
| **Dedicated AI Engine Hosting** *(Optional)* | If using slower LLM providers or exceeding Vercel Hobby 10s–30s function duration limits. | Deploy `AI_engine/` on **Render** or **Railway** (`uvicorn app.main:app --host 0.0.0.0 --port $PORT`) and set `AI_ENGINE_URL`. |

### C. Persistent Infrastructure Required
1. **Managed PostgreSQL (`15+`):** Required for `backend/` (e.g., **Neon**, **Supabase**, **Railway PostgreSQL**, or AWS RDS). SQLite is blocked when `ENVIRONMENT=production`.
2. **External Worker / Cron (Future Scheduled Push/SMS Dispatch):** Currently, notifications are persisted and sorted by `scheduledFor` synchronously on HTTP requests (no background Celery/APScheduler daemon exists in the codebase). If proactive background SMS/Push triggers are added later, run a **Vercel Cron Job** hitting an authenticated backend endpoint or host an external worker (Redis + Celery/RQ).

---

## 3. Vercel Project Configuration

Root configuration files already added to the repository:
* [`vercel.json`](vercel.json) — Rewrites `/`, `/mother`, `/asha`, `/doctor`, `/booking`, `/hospital`, `/images/*`, `/shared/*`, and `/favicon.ico` to `frontend/`, sets Python serverless `maxDuration: 30`, routes `/api/v1/ai/(.*)` → `/api/ai_engine` and `/api/(.*)` → `/api/index`, and sets HTTP security headers.
* [`.vercelignore`](.vercelignore) — Excludes `backend/.venv/`, `maps/node_modules/`, `backend/aanchal_dev.db`, `maternal-child-healthcare/`, tests, docs, and dev scripts from serverless uploads.
* [`requirements.txt`](requirements.txt) — Shared runtime Python dependencies installed by Vercel for `api/index.py` and `api/ai_engine.py`.

### Vercel Dashboard Settings
When importing the GitHub repository into Vercel:
* **Framework Preset:** `Other` *(static `frontend/` portals + `/api/*.py` serverless functions)*
* **Root Directory:** `.` *(repository root — required so `frontend/`, `api/`, `backend/`, and `ai_engine/` are all accessible)*
* **Build Command / Output Directory:** Leave empty / default (`vercel.json` handles routing directly to `frontend/`)

---

## 4. Required Environment Variables

Configure these in **Vercel → Project Settings → Environment Variables** (see [`.env.example`](.env.example)):

### Core Backend (`api/index.py`) — Mandatory
| Variable | Value / Example | Notes |
| :--- | :--- | :--- |
| `ENVIRONMENT` | `production` | Enables strict production security checks |
| `DATABASE_URL` | `postgresql+psycopg://USER:PASS@HOST:5432/aanchal_db?sslmode=require` | **Mandatory.** SQLite is rejected in production |
| `JWT_SECRET` | `32+ random characters` (`openssl rand -hex 32`) | **Mandatory.** Startup fails if left at dev default or `<32` chars |
| `CORS_ORIGINS` | `https://your-app.vercel.app` | Comma-separated exact origins (`*` is rejected in production) |
| `AI_ENGINE_URL` | `https://your-app.vercel.app` *(or external AI URL)* | Point to Vercel URL (with Deployment Protection disabled for API routes) or external AI Engine host |
| `AUTH_SERVICE_URL` | *(leave empty)* | Leave empty unless hosting `maternal-child-healthcare/` externally |

### Frontend & Maps (Build-Time `VITE_*`)
| Variable | Value / Example | Notes |
| :--- | :--- | :--- |
| `VITE_API_BASE_URL` | *(leave empty for single-project Vercel)* | Empty string resolves same-origin `/api/*`; set full HTTPS URL only for split hosting |
| `VITE_OSRM_BASE_URL` | `https://router.project-osrm.org` | Public demo OSRM router (swap for self-hosted OSRM for heavy production traffic) |
| `VITE_OSM_TILE_URL` | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | OpenStreetMap tile URL |
| `VITE_DEFAULT_LAT` | `26.8467` | Default map center latitude |
| `VITE_DEFAULT_LNG` | `80.9462` | Default map center longitude |
| `VITE_FACILITY_CACHE_TTL_MS` | `900000` | Facility `localStorage` TTL (15 min) |

### AI Engine (`api/ai_engine.py`)
| Variable | Value / Example | Notes |
| :--- | :--- | :--- |
| `APP_ENV` | `production` | Rejects wildcard `*` in `CORS_ORIGINS` |
| `LLM_PROVIDER` | `gemini` *(or `openai`)* | LLM provider when `LLM_API_KEY` is set |
| `LLM_API_KEY` | *(optional secret)* | Leave empty to operate safely in `offline-rules` mode |
| `LLM_MODEL` | `gemini-2.5-flash` | Target model ID |
| `LLM_TIMEOUT_SECONDS` | `10.0` | Falls back to deterministic `offline-rules` on timeout |

---

## 5. Step-by-Step Deployment Instructions

### Step 1: Provision Managed PostgreSQL & Run Migrations
1. Create a PostgreSQL 15+ database on **Neon**, **Supabase**, or **Railway** and copy the connection string (`postgresql+psycopg://...`).
2. From your local machine (`backend/`), initialize tables and optional seed data against the production PostgreSQL DB:
   ```bash
   cd backend
   DATABASE_URL="postgresql+psycopg://USER:PASS@HOST:5432/aanchal_db?sslmode=require" .venv/bin/alembic upgrade head
   # Optional sample healthcare facilities & demo accounts (review before running in production):
   DATABASE_URL="postgresql+psycopg://USER:PASS@HOST:5432/aanchal_db?sslmode=require" .venv/bin/python ../database/seeds/seed_dev.py
   ```
   *(Alternatively, apply [`database/schemas/postgresql_schema.sql`](database/schemas/postgresql_schema.sql) directly.)*

### Step 2: Review & Push to GitHub
1. Verify no `.env` files or SQLite DBs will be committed (`git status`).
2. Note: 6 static HTML prototype folders (`aanchal_landing_role_portal/`, `asha_worker/`, `booking/`, `hospital_operation_portal/`, `mother/`, `phc_doctor/`) exist both at the repo root (original locations) and archived under `frontend/prototypes/`. They are ignored by `.vercelignore` and do not affect Vercel builds.
3. Push your branch to GitHub.

### Step 3: Connect & Deploy on Vercel
1. Open **Vercel Dashboard → Add New → Project** and import your GitHub repository.
2. Confirm **Root Directory** is `.` (repository root). Vercel will automatically pick up [`vercel.json`](vercel.json).
3. Add all Environment Variables listed in Section 4 (generate a secure `JWT_SECRET` using `openssl rand -hex 32`).
4. Ensure **Vercel Deployment Protection** (Password/Vercel Auth) is disabled for Production `/api/*` if `backend/` calls `AI_ENGINE_URL=https://your-app.vercel.app` over HTTP, or host `AI_engine/` externally.
5. Click **Deploy**.

---

## 6. Known Serverless Caveats & Security Notes

1. **Ephemeral In-Memory OTP & Rate Limiter:**
   * `backend/app/services/auth_service.py` stores password-reset OTPs in `_LOCAL_RESET_OTPS` (process memory) when `AUTH_SERVICE_URL` is blank. On multi-instance serverless Vercel, a reset OTP issued by one serverless instance may not exist in another cold instance. For production password resets, either host `maternal-child-healthcare/` persistently (`AUTH_SERVICE_URL`) or back reset OTPs with PostgreSQL/Redis.
   * `SlidingWindowRateLimiter` (`backend/app/core/rate_limiter.py`) is process-local in-memory per serverless container; add Vercel WAF / Upstash Redis for global cross-instance rate limiting.
2. **Serverless Execution Timeout:**
   * Vercel Hobby accounts enforce a strict execution limit (10s default, configurable up to 60s on Hobby / 300s on Pro). Keep `SERVICE_TIMEOUT_SECONDS=8.0` and `LLM_TIMEOUT_SECONDS=10.0` well under `maxDuration: 30`.
3. **OpenStreetMap & OSRM Public Limits:**
   * Public `router.project-osrm.org` and `tile.openstreetmap.org` may rate-limit (`HTTP 429`) under heavy traffic; the Maps client gracefully degrades with offline banners and cached facilities, and URLs can be swapped via `VITE_OSRM_BASE_URL` / `VITE_OSM_TILE_URL`.
4. **Tracked SQLite Sample File:**
   * `maternal-child-healthcare/data/mch_auth_notifications.db` is tracked in Git from upstream setup. Remove it from Git tracking (`git rm --cached ...`) before publishing if you do not want sample SQLite data in your repository.

---

## 7. Post-Deployment Verification & Troubleshooting

After Vercel reports **Ready**, test these endpoints on `https://<your-app>.vercel.app`:

1. **Frontend SPA:** Open `https://<your-app>.vercel.app/` and navigate `#/mother`, `#/asha`, `#/doctor`, `#/maps`, `#/hospital`.
2. **Core Backend Health & DB:** `GET https://<your-app>.vercel.app/api/health` → expect `{"success": true, "data": {"status": "ok", "database": "connected", ...}}`.
3. **AI Engine Health:** `GET https://<your-app>.vercel.app/api/v1/ai/health` → expect `{"status": "ok", "mode": "offline-rules" | "live-ai-with-offline-fallback", ...}`.
4. **Facilities & Maps:** `GET https://<your-app>.vercel.app/api/facilities` → verify seeded facilities load on `#/maps`.

### Common Troubleshooting
* **`DATABASE_URL` / `database: "unreachable"`:** Confirm Postgres allows SSL (`?sslmode=require`) and Vercel IPs are not firewall-blocked; verify Alembic migrations ran against that database.
* **Backend 500 on cold start with `ValueError`:** Check Vercel Function logs—`ENVIRONMENT=production` intentionally blocks startup if `JWT_SECRET` is missing/`<32` chars, `DATABASE_URL` starts with `sqlite`, or `CORS_ORIGINS` is `*`.
* **Maps shows "development sample facilities" in production:** `GET /api/facilities` failed or DB has 0 seeded facilities; inspect `/api/health` and seed PostgreSQL.
* **`AI_ENGINE_UNAVAILABLE` on `POST /api/ai/assistant`:** Check `AI_ENGINE_URL` env var (do not leave it as `http://127.0.0.1:8000` in Vercel) and verify Vercel Deployment Protection isn't blocking server-to-server requests to `/api/v1/ai/*`.
