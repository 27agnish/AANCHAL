# Aanchal Core Healthcare & Operations Backend (`backend/`)

Modular **FastAPI + PostgreSQL + SQLAlchemy 2.0 + Alembic** backend powering Aanchal's maternal & child health records, ANC checkups, AI Engine adapters, referrals, clinician care instructions, geospatial healthcare facilities, hospital beds, bookings, Emergency SOS, and offline batch synchronization.

---

## 1. Prerequisites & PostgreSQL Installation

* **Python:** `3.11+`
* **PostgreSQL:** `15+` (currently not pre-installed in the workspace environment — install before running migrations or production server)

### Installing PostgreSQL Locally (macOS Homebrew or Docker)

**Option A — Homebrew (macOS):**
```bash
brew install postgresql@16
brew services start postgresql@16
createdb aanchal_db
```

**Option B — Docker Compose:**
```bash
docker compose -f database/docker-compose.yml up -d
```

*(Alternatively, `docker run` manually:)*
```bash
docker run --name aanchal-postgres \
  -e POSTGRES_USER=postgres \
  -e POSTGRES_PASSWORD=postgres \
  -e POSTGRES_DB=aanchal_db \
  -p 5432:5432 -d postgres:16
```

---

## 2. Setup, Migrations, Seed & Run

```bash
cd backend
python3.11 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt

cp .env.example .env
# Edit .env -> set DATABASE_URL, CORS_ORIGINS, and a strong >=32-char JWT_SECRET

# Run Alembic migrations (configured via backend/alembic.ini -> ../database/migrations)
alembic upgrade head

# Seed sample facilities, hospitals, beds, users, and clinical records (idempotent)
python ../database/seeds/seed_dev.py

# Start API server (default port 8020 to avoid colliding with AI_engine :8000 and Auth module :8010)
uvicorn app.main:app --host 127.0.0.1 --port 8020 --reload
```

* **Swagger UI:** `http://127.0.0.1:8020/docs`
* **ReDoc:** `http://127.0.0.1:8020/redoc`
* **OpenAPI JSON:** `http://127.0.0.1:8020/openapi.json`

---

## 3. Environment Variables (`.env.example`)

| Variable | Default | Description |
|---|---|---|
| `ENVIRONMENT` | `development` | `development` or `production` (blocks boot with default `JWT_SECRET` in `production`) |
| `PORT` | `8020` | FastAPI listen port |
| `DATABASE_URL` | `postgresql+psycopg://postgres:postgres@localhost:5432/aanchal_db` | PostgreSQL SQLAlchemy connection URL |
| `CORS_ORIGINS` | `http://localhost:5173,http://localhost:5174` | Allowed origins (wildcard `*` rejected in production) |
| `JWT_SECRET` | *(dev-only placeholder)* | HS256 signing secret (**must** match `maternal-child-healthcare` if sharing tokens, >=32 chars in prod) |
| `AUTH_SERVICE_URL` | *(empty or `http://127.0.0.1:8010`)* | Optional upstream `maternal-child-healthcare` Auth & Notifications URL |
| `AI_ENGINE_URL` | `http://127.0.0.1:8000` | Existing MaaSathi Clinical AI Engine base URL |
| `TRUSTED_PROXIES` | *(empty)* | Comma-separated proxy IPs allowed to supply `X-Forwarded-For` |

---

## 4. Relational Database Schema (PostgreSQL / Alembic)

Defined in `app/models/` and migrated via `../database/migrations/versions/0001_initial_schema.py`:

1. `users` (`MOTHER`, `ASHA`, `DOCTOR`, `ADMIN`)
2. `mothers` (Care Card ID, ABHA ID, village/coords, assigned ASHA)
3. `pregnancy_records` (gravida, para, LMP/EDD, gestational weeks, risk tier)
4. `anc_checkups` (vitals, danger signs, AI screening metadata, `idempotency_key`)
5. `newborns`
6. `vaccination_records`
7. `referrals` (priority queue, AI handoff bullets, status lifecycle)
8. `doctor_care_instructions` (`approved_by_clinician` enforced for `DOCTOR` only)
9. `healthcare_facilities` (`GOV_HOSPITAL`, `PHC`, `CHC`, `PRIVATE_HOSPITAL`, `EMERGENCY`)
10. `hospitals`
11. `hospital_beds` (`available_beds + occupied_beds <= total_beds` constraint)
12. `appointment_bookings`
13. `sos_requests` (`ambulance_dispatched` stays `false` until confirmed with `dispatch_reference`)
14. `notifications` (with `UNIQUE(recipient_id, dedupe_key)`)
15. `sync_idempotency_logs` (offline batch deduplication)

---

## 5. Authentication, RBAC & API Endpoints

* **Authentication:** Send `Authorization: Bearer <accessToken>` (or HttpOnly cookie `mch_access_token`). Backend reloads `User` from DB on every request and never trusts frontend role headers/body claims.
* **Roles:**
  * `MOTHER`: Reads/updates own language & emergency contacts; views own checkups/referrals/bookings/SOS; triggers SOS; books visits; queries `/api/ai/assistant` (forced to `role="mother"`).
  * `ASHA`: Registers mothers & checkups in assigned caseload/village; creates referrals; syncs offline batches. Cannot approve doctor care instructions or edit hospital beds.
  * `DOCTOR`: Views prioritized referral queue; approves `DoctorCareInstruction`s; updates referrals/SOS dispatch; queries `/api/ai/risk-score` & `/api/ai/referral-summary`.
  * `ADMIN`: Manages hospital bed capacity (`PATCH /api/beds/{id}`), SOS dispatch, and cross-facility oversight.

### Core Endpoint Reference & Examples

* **Auth:** `POST /api/auth/register`, `POST /api/auth/login`, `GET /api/auth/me`, `POST /api/auth/logout`, `POST /api/auth/forgot-password`, `POST /api/auth/reset-password`, `GET/PATCH /api/auth/admin/users*`, `GET /api/auth/staff/mothers`
* **Mothers & Pregnancy:** `GET /api/mothers`, `GET /api/mothers/{id}`, `POST /api/mothers`, `PUT/PATCH /api/mothers/{id}`, `POST /api/mothers/self-profile`, `POST /api/mothers/claim-care-card`, `PATCH /api/mothers/{mother_id}/pregnancy`
* **Checkups:** `POST /api/checkups`, `GET /api/checkups/{mother_id}`, `GET /api/checkups/{mother_id}/history`
* **Newborns:** `POST /api/newborns`, `GET /api/mothers/{mother_id}/newborns`, `GET /api/newborns/{newborn_id}`, `PATCH /api/newborns/{newborn_id}`
* **Vaccinations:** `POST /api/vaccinations`, `GET /api/vaccinations/mother/{mother_id}`, `GET /api/vaccinations/newborn/{newborn_id}`, `PATCH /api/vaccinations/{vaccination_id}`, `POST /api/vaccinations/mother/{mother_id}/generate-schedule`
* **Referrals & Care Plan:** `POST /api/referrals`, `GET /api/referrals`, `GET /api/referrals/{id}`, `PATCH /api/referrals/{id}`, `POST /api/referrals/{id}/instructions`, `GET /api/mothers/{mother_id}/care-instructions`, `PATCH /api/care-instructions/{instruction_id}/acknowledge`
* **Facilities & Hospitals:** `GET /api/facilities?lat=26.8467&lng=80.9462&facilityType=PHC`, `GET /api/facilities/{id}`, `POST /api/facilities`, `PATCH /api/facilities/{facility_id}`, `GET /api/hospitals`, `GET /api/hospitals/{id}`, `POST /api/hospitals`
* **Beds:** `GET /api/beds`, `GET /api/beds/{hospital_id}`, `POST /api/beds`, `PATCH /api/beds/{id}`
* **Bookings & SOS:** `POST /api/bookings`, `GET /api/bookings`, `PATCH /api/bookings/{id}` (re-checks slot conflicts on reschedule), `POST /api/sos`, `GET /api/sos`, `PATCH /api/sos/{id}`
* **AI Adapter Gateway:** `GET /api/ai/health`, `GET /api/ai/languages`, `POST /api/ai/risk-score`, `POST /api/ai/assistant`, `POST /api/ai/referral-summary`
* **Notifications:** `GET /api/notifications`, `POST /api/notifications`, `PATCH /api/notifications/{id}/read`, `PATCH /api/notifications/read-all`, `DELETE /api/notifications/{id}`
* **Offline Sync:** `POST /api/sync/batch` (supports `mother`, `checkup`, `sos`, `booking`, `newborn`, `vaccination`, `care_instruction_ack`)

**Example — Submit ANC Checkup (`POST /api/checkups`):**
```json
{
  "motherId": "mom-priya-001",
  "gestationalWeeks": 30,
  "systolicBp": 152,
  "diastolicBp": 96,
  "hemoglobinGdl": 8.4,
  "dangerSigns": ["Severe headache"],
  "ashaNotes": "Persistent frontal headache",
  "idempotencyKey": "chk-priya-2026-12-13",
  "targetFacilityId": "fac-rampur-phc"
}
```

**Example — Offline Batch Sync (`POST /api/sync/batch`):**
```json
{
  "items": [
    {
      "clientMutationId": "offline-chk-001",
      "entityType": "checkup",
      "clientUpdatedAt": "2026-12-13T08:00:00Z",
      "payload": {
        "motherId": "mom-priya-001",
        "gestationalWeeks": 30,
        "systolicBp": 146,
        "diastolicBp": 92,
        "hemoglobinGdl": 8.8
      }
    }
  ]
}
```

---

## 6. Running Tests

```bash
cd backend
source .venv/bin/activate
pytest -v
```

---

## 7. Required Changes in Other Modules (Integration Notes for Teammates)

Per project isolation rules, no files outside `backend/` and `maps/` were modified. The following non-blocking improvements are recommended for teammates' modules before full production deployment:

1. **File:** `maternal-child-healthcare/src/shared/config.py` (Lines 38–41) & `maternal-child-healthcare/src/app.py` (Lines 31–37)
   * **Responsible:** Anilava (Auth & Notifications Module)
   * **Reason:** `JWT_SECRET` uses a hardcoded default even when `IS_PRODUCTION=True`, and `app.py` sets `allow_origins=["*"]` with `allow_credentials=True` (browsers reject credentialed requests with wildcard origin).
   * **Required Change:** Fail fast if `IS_PRODUCTION` uses default `JWT_SECRET`, and restrict `allow_origins` via `CORS_ORIGINS` env var (including `http://localhost:5173` and `http://localhost:5174`).
2. **File:** `maternal-child-healthcare/src/features/auth/auth-client.js` (Line 1)
   * **Responsible:** Anilava / Frontend Lead
   * **Reason:** `import { useSyncExternalStore } from "react";` breaks `sandbox.html` in native browser ES modules without a bundler.
   * **Required Change:** Move `useAuth()` into a separate `use-auth-react.js` file so `auth-client.js` has zero bare imports.
3. **File:** `AI_engine/app/constants.py` (Line 129) & `AI_engine/app/services/assistant_engine.py` (Line 154)
   * **Responsible:** AI Engine Owner
   * **Reason:** `"fits"` in `EMERGENCY_KEYWORDS` matches benign substring `"benefits"` (false Emergency SOS escalation).
   * **Required Change:** Replace naive `keyword in lowered` with word-boundary regex (`re.search(r"\b" + re.escape(kw) + r"\b", lowered)`) for ASCII/Latin keywords.
4. **File:** `AI_engine/app/services/referral_engine.py` (Line 112)
   * **Responsible:** AI Engine Owner
   * **Reason:** `.capitalize()` lowercases acronyms (`PHC`, `ANM`, `CBC`).
   * **Required Change:** Use `text[0].upper() + text[1:]` instead of `.capitalize()`.
