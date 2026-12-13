"""Phase 8 offline batch synchronization tests (deduplication, conflicts, rejections)."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_sync_batch_handles_applied_duplicate_conflict_and_rejected(client: TestClient):
    asha_token = _login(client, "9876543211", "Asha@1234")

    batch1 = {
        "items": [
            {
                "clientMutationId": "off-chk-101",
                "entityType": "checkup",
                "payload": {
                    "motherId": "mom-priya-001",
                    "gestationalWeeks": 29,
                    "systolicBp": 136,
                    "diastolicBp": 86,
                    "hemoglobinGdl": 9.2,
                },
            },
            {
                "clientMutationId": "off-chk-stale-conflict",
                "entityType": "checkup",
                "clientUpdatedAt": "2020-01-01T00:00:00Z",
                "payload": {
                    "id": "chk-priya-001",
                    "motherId": "mom-priya-001",
                    "gestationalWeeks": 28,
                    "systolicBp": 148,
                    "diastolicBp": 94,
                    "hemoglobinGdl": 8.6,
                },
            },
            {
                "clientMutationId": "off-chk-missing-mother",
                "entityType": "checkup",
                "payload": {
                    "motherId": "nonexistent-mother",
                    "gestationalWeeks": 25,
                    "systolicBp": 120,
                    "diastolicBp": 80,
                    "hemoglobinGdl": 11.0,
                },
            },
        ]
    }

    res1 = client.post(
        "/api/sync/batch",
        json=batch1,
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert res1.status_code == 200
    data1 = res1.json()["data"]
    assert data1["total"] == 3
    assert data1["applied"] == 1
    assert data1["conflicts"] == 1
    assert data1["rejected"] == 1

    # Replaying applied mutation returns DUPLICATE
    res2 = client.post(
        "/api/sync/batch",
        json={"items": [batch1["items"][0]]},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert res2.status_code == 200
    assert res2.json()["data"]["duplicates"] == 1
