# MaaSathi Clinical AI Engine

FastAPI microservice providing clinical decision-support risk scoring, multilingual maternal & child health guidance, and automated PHC doctor referral summarization for the **MaaSathi** maternal healthcare PWA.

> **Clinical Safety Notice:** All outputs are labeled *"Automated clinical decision-support screening pending doctor review. Not a medical diagnosis."* The engine never diagnoses conditions or prescribes/alters medication dosages.

## Modules & Endpoints

| Module | Endpoint | Purpose |
|---|---|---|
| **Health & Languages** | `GET /health`, `GET /api/v1/ai/health`, `GET /api/v1/ai/languages` | Service status, active mode (`live-ai-with-offline-fallback` vs `offline-rules`), and 22 Scheduled Indian Languages + English metadata |
| **Module 1: Hybrid Clinical Risk Scoring & Trend Engine** | `POST /api/v1/ai/risk-score` | Non-overridable danger-sign Tier 1 guardrails (`URGENT`), threshold + longitudinal BP/Hb/weight trend analysis (`MONITOR`), and baseline care (`ROUTINE`) |
| **Module 2: Multilingual Maternal & Child Health Assistant** | `POST /api/v1/ai/assistant` | Multilingual emergency symptom interception (`isEmergency: true`, SOS/108 escalation) + nutrition, ANC, postpartum, and UIP immunization guidance across all 22 Scheduled Indian Languages + English |
| **Module 3: Automated Doctor Referral & Clinical Handoff Brief** | `POST /api/v1/ai/referral-summary` | Structured 3-bullet PHC clinical handoff summary (Primary Escalation Trigger, Longitudinal BP & Hemoglobin Trajectory, Pending Clinical Review Actions) |

## Quickstart (using `uv`)

```powershell
uv sync --extra dev
uv run uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Or with `pip` / virtual environment:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Copy `.env.example` to `.env` and optionally set `LLM_API_KEY` (supports `gemini` or `openai`-compatible providers). If `LLM_API_KEY` is omitted or unreachable, all endpoints run deterministically in `offline-rules` mode.

## Running Tests

```powershell
uv run pytest -v
```

## Frontend & Spring Boot Gateway Integration

- **CORS:** Pre-configured for `http://localhost:5173` (configurable via `CORS_ORIGINS`).
- **Frontend Reference Client:** See `frontend_reference/aiService.js` for drop-in `evaluateRisk()`, `askHealthAssistant()`, and `generateReferralSummary()` implementations targeting `VITE_AI_API_URL=http://localhost:8000/api/v1` with client-side `offline-rules` parity.
- **Spring Boot Gateway Compatibility:** All request/response payloads use strict camelCase JSON DTOs under `/api/v1/ai/*` suitable for direct `RestClient` / `WebClient` proxying.
