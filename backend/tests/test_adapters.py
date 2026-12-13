"""Phase 5 adapter integration tests (AI Engine, Auth & Notifications adapters)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_ai_assistant_gateway_enforces_mother_role_and_passes_context(
    client: TestClient,
    monkeypatch,
):
    mother_token = _login(client, "9876543210", "Mother@123")
    captured: dict = {}

    async def fake_ask(payload: dict):
        captured.update(payload)
        return {
            "reply": "Stay hydrated and bring your MCP card.",
            "languageCode": "hi",
            "languageName": "Hindi",
            "languageNativeName": "हिन्दी",
            "role": payload["role"],
            "isEmergency": False,
            "emergencyActions": [],
            "topic": "anc_prep",
            "clinicalDisclaimer": "Automated clinical decision-support screening pending doctor review. Not a medical diagnosis.",
            "source": "offline-rules",
            "respondedAt": "2026-12-13T00:00:00Z",
        }

    monkeypatch.setattr("app.routers.ai.AiEngineAdapter.ask_assistant", fake_ask)

    # Even if frontend claims role="asha", backend forces "mother" for MOTHER accounts
    res = client.post(
        "/api/ai/assistant",
        json={"message": "How do I prepare for ANC?", "languageCode": "hi", "role": "asha"},
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert res.status_code == 200
    assert captured["role"] == "mother"


def test_checkup_uses_ai_adapter_and_creates_notifications(
    client: TestClient,
    monkeypatch,
):
    asha_token = _login(client, "9876543211", "Asha@1234")
    doc_token = _login(client, "9876543212", "Doctor@123")
    mother_token = _login(client, "9876543210", "Mother@123")

    async def fake_risk(payload: dict):
        return {
            "patientId": payload["patientId"],
            "riskLevel": "URGENT",
            "riskTierColor": "RED",
            "riskScore": 91,
            "triggeredFactors": ["Reported danger sign: Blurred vision"],
            "trendAnalysis": {"abnormalTrends": []},
            "recommendedNextStep": "Urgent PHC doctor evaluation required.",
            "clinicalDisclaimer": "Automated clinical decision-support screening pending doctor review. Not a medical diagnosis.",
            "source": "offline-rules",
            "evaluatedAt": "2026-12-13T00:00:00Z",
        }

    monkeypatch.setattr("app.routers.checkups.AiEngineAdapter.evaluate_risk_score", fake_risk)

    chk = client.post(
        "/api/checkups",
        json={
            "motherId": "mom-priya-001",
            "gestationalWeeks": 29,
            "systolicBp": 150,
            "diastolicBp": 96,
            "hemoglobinGdl": 8.4,
            "dangerSigns": ["Blurred vision"],
            "idempotencyKey": "chk-ai-notif-1",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert chk.status_code == 201
    assert chk.json()["data"]["checkup"]["aiRiskScore"] == 91
    assert chk.json()["data"]["autoReferralId"] is not None

    # Doctor and Mother both receive automated notifications
    doc_notifs = client.get("/api/notifications", headers={"Authorization": f"Bearer {doc_token}"})
    assert doc_notifs.status_code == 200
    assert doc_notifs.json()["data"]["unreadCount"] >= 1

    mom_notifs = client.get("/api/notifications", headers={"Authorization": f"Bearer {mother_token}"})
    assert mom_notifs.status_code == 200
    assert mom_notifs.json()["data"]["unreadCount"] >= 1
