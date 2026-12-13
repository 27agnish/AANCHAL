"""Phase 3 Cross-Module Backend Integration, CORS, SOS Targeting & Extended Sync Conflict Tests."""

from __future__ import annotations

from datetime import datetime, timezone
from fastapi.testclient import TestClient

from app.core.config import Settings
from app.core.rate_limiter import rate_limiter
from app.database.session import get_db
from app.main import create_app


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_maps_backend_cors_and_facility_hospital_booking_contract(client: TestClient):
    mother_token = _login(client, "9876543210", "Mother@123")

    # 1. CORS preflight & response header for Maps (:5174)
    preflight = client.options(
        "/api/facilities",
        headers={
            "Origin": "http://localhost:5174",
            "Access-Control-Request-Method": "GET",
        },
    )
    assert preflight.status_code == 200
    assert preflight.headers.get("access-control-allow-origin") == "http://localhost:5174"

    # 2. Facility search & hospitalId linkage -> Hospital ward details
    facs = client.get(
        "/api/facilities?lat=26.8467&lng=80.9462&facilityType=GOV_HOSPITAL",
        headers={"Origin": "http://localhost:5174"},
    )
    assert facs.status_code == 200
    assert facs.headers.get("access-control-allow-origin") == "http://localhost:5174"
    items = facs.json()["data"]["facilities"]
    assert len(items) >= 1
    hosp_id = items[0]["hospitalId"]
    assert hosp_id is not None

    hosp = client.get(f"/api/hospitals/{hosp_id}?lat=26.8467&lng=80.9462")
    assert hosp.status_code == 200
    hosp_data = hosp.json()["data"]["hospital"]
    assert hosp_data["totalAvailableBeds"] >= 0
    assert len(hosp_data["beds"]) >= 1

    # 3. Booking via Maps payload -> persists in /api/bookings & notifies Mother
    bkg = client.post(
        "/api/bookings",
        json={
            "motherId": "mom-priya-001",
            "facilityId": items[0]["id"],
            "scheduledAt": "2026-12-26T10:30:00Z",
            "timeSlotLabel": "10:30 AM - 11:00 AM",
            "reason": "Maps Locator ANC Visit",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert bkg.status_code == 201
    token = bkg.json()["data"]["booking"]["bookingToken"]

    listed = client.get("/api/bookings", headers={"Authorization": f"Bearer {mother_token}"})
    assert listed.status_code == 200
    assert any(b["bookingToken"] == token for b in listed.json()["data"]["bookings"])


def test_mother_booking_skips_staff_only_upstream_and_sos_notifies_mother(
    client: TestClient,
    monkeypatch,
):
    mother_token = _login(client, "9876543210", "Mother@123")
    doc_token = _login(client, "9876543212", "Doctor@123")

    monkeypatch.setattr(
        "app.services.notification_adapter.get_settings",
        lambda: Settings(ENVIRONMENT="development", AUTH_SERVICE_URL="http://127.0.0.1:8010"),
    )

    forwarded_calls: list[str] = []

    async def track_forward(self, url, *args, **kwargs):
        forwarded_calls.append(str(url))
        raise RuntimeError("offline upstream test")

    monkeypatch.setattr("app.services.notification_adapter.httpx.AsyncClient.post", track_forward)

    # Mother booking succeeds locally without attempting upstream /api/notifications call
    bkg = client.post(
        "/api/bookings",
        json={
            "motherId": "mom-priya-001",
            "facilityId": "fac-rampur-phc",
            "scheduledAt": "2026-12-27T09:00:00Z",
            "timeSlotLabel": "09:00 AM - 09:30 AM",
            "reason": "ANC Consultation",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert bkg.status_code == 201
    assert len(forwarded_calls) == 0

    mom_notifs = client.get("/api/notifications", headers={"Authorization": f"Bearer {mother_token}"}).json()
    booking_notif = next(n for n in mom_notifs["data"]["notifications"] if "Appointment Confirmed" in n["title"])
    assert booking_notif["deliveryProviderMeta"]["upstreamSkippedReason"] == "staff_only_upstream"

    # Mother triggers SOS -> Doctor confirms ambulance -> Doctor token notifies Mother
    sos_res = client.post(
        "/api/sos",
        json={
            "motherId": "mom-priya-001",
            "facilityId": "fac-sadar-gov-hosp",
            "latitude": 26.8467,
            "longitude": 80.9462,
            "emergencyType": "ECLAMPSIA_RISK",
            "symptoms": ["Severe headache"],
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert sos_res.status_code == 201
    sos_id = sos_res.json()["data"]["sos"]["id"]

    sos_upd = client.patch(
        f"/api/sos/{sos_id}",
        json={
            "status": "AMBULANCE_CONFIRMED",
            "ambulanceDispatched": True,
            "dispatchReference": "AMB-UP32-108",
        },
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert sos_upd.status_code == 200
    assert sos_upd.json()["data"]["sos"]["ambulanceDispatched"] is True

    mom_notifs_after = client.get("/api/notifications", headers={"Authorization": f"Bearer {mother_token}"}).json()
    assert any("AMB-UP32-108" in n["title"] for n in mom_notifs_after["data"]["notifications"])


def test_extended_sync_batch_care_instruction_ack_conflict_and_duplicate(client: TestClient):
    mother_token = _login(client, "9876543210", "Mother@123")
    instrs = client.get(
        "/api/mothers/mom-priya-001/care-instructions",
        headers={"Authorization": f"Bearer {mother_token}"},
    ).json()["data"]["careInstructions"]
    inst_id = instrs[0]["id"]

    future_ts = datetime(2099, 1, 1, tzinfo=timezone.utc).isoformat()
    stale_ts = "2020-01-01T00:00:00Z"

    # 1. Stale clientUpdatedAt produces CONFLICT
    conflict_res = client.post(
        "/api/sync/batch",
        json={
            "items": [
                {
                    "clientMutationId": "ack-stale-1",
                    "entityType": "care_instruction_ack",
                    "clientUpdatedAt": stale_ts,
                    "payload": {"instructionId": inst_id, "acknowledgementNote": "Old offline ack"},
                }
            ]
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert conflict_res.status_code == 200
    assert conflict_res.json()["data"]["conflicts"] == 1

    # 2. Fresh clientUpdatedAt applies and replays as DUPLICATE
    apply_payload = {
        "items": [
            {
                "clientMutationId": "ack-fresh-1",
                "entityType": "care_instruction_ack",
                "clientUpdatedAt": future_ts,
                "payload": {"instructionId": inst_id, "acknowledgementNote": "Confirmed offline"},
            }
        ]
    }
    ok_res = client.post(
        "/api/sync/batch",
        json=apply_payload,
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert ok_res.status_code == 200
    assert ok_res.json()["data"]["applied"] == 1
    assert ok_res.json()["data"]["results"][0]["serverRecord"]["acknowledgedByMotherAt"] is not None

    dup_res = client.post(
        "/api/sync/batch",
        json=apply_payload,
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert dup_res.status_code == 200
    assert dup_res.json()["data"]["duplicates"] == 1
