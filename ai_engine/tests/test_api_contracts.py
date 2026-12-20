"""FastAPI endpoint & CORS contract tests."""

from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app


def _client() -> TestClient:
    app = create_app(Settings(LLM_API_KEY="", CORS_ORIGINS="http://localhost:5173"))
    return TestClient(app)


def test_health_and_languages_endpoints():
    client = _client()
    health = client.get("/health", headers={"Origin": "http://localhost:5173"})
    assert health.status_code == 200
    assert health.headers.get("access-control-allow-origin") == "http://localhost:5173"
    data = health.json()
    assert data["status"] == "ok"
    assert data["supportedLanguagesCount"] == 23

    langs = client.get("/api/v1/ai/languages")
    assert langs.status_code == 200
    codes = {item["code"] for item in langs.json()["languages"]}
    assert {"en", "hi", "or", "bn", "te", "ta", "mr", "gu", "kn", "ml", "pa", "as", "ur"}.issubset(codes)


def test_api_v1_risk_score_assistant_and_referral_endpoints():
    client = _client()

    risk_resp = client.post(
        "/api/v1/ai/risk-score",
        json={
            "patientId": "P-101",
            "gestationalWeeks": 32,
            "systolicBp": 154,
            "diastolicBp": 98,
            "hemoglobinGdl": 8.1,
            "weightKg": 61.0,
            "dangerSigns": ["Severe headache"],
            "previousVisits": [],
        },
    )
    assert risk_resp.status_code == 200
    assert risk_resp.json()["riskLevel"] == "URGENT"
    assert risk_resp.json()["riskScore"] == 86

    asst_resp = client.post(
        "/api/v1/ai/assistant",
        json={
            "message": "Tell me about BCG and Pentavalent-1 vaccines",
            "languageCode": "hi",
            "role": "mother",
            "patientContext": {"gestationalWeek": 36, "upcomingVaccine": "BCG"},
        },
    )
    assert asst_resp.status_code == 200
    assert asst_resp.json()["isEmergency"] is False
    assert asst_resp.json()["source"] == "offline-rules"

    ref_resp = client.post(
        "/api/v1/ai/referral-summary",
        json={
            "patientId": "P-101",
            "patientDemographics": {"ageYears": 25, "gravida": 1, "para": 0},
            "gestationalWeeks": 32,
            "currentVitals": {"systolicBp": 154, "diastolicBp": 98, "hemoglobinGdl": 8.1},
            "dangerSigns": ["Severe headache"],
            "ashaNotes": "Headache since morning",
            "previousVisits": [],
        },
    )
    assert ref_resp.status_code == 200
    assert len(ref_resp.json()["handoffBullets"]) == 3
