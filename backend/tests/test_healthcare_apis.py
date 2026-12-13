"""Phase 4 API endpoint & RBAC verification tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_rbac_and_mothers_checkups_referrals_workflow(client: TestClient):
    mother_token = _login(client, "9876543210", "Mother@123")
    asha_token = _login(client, "9876543211", "Asha@1234")
    doc_token = _login(client, "9876543212", "Doctor@123")
    admin_token = _login(client, "9876543213", "Admin@1234")

    # /me returns DB-verified user
    me = client.get("/api/auth/me", headers={"Authorization": f"Bearer {asha_token}"})
    assert me.status_code == 200
    assert me.json()["data"]["user"]["role"] == "ASHA"

    # Mother cannot register another mother -> 403
    denied = client.post(
        "/api/mothers",
        json={"fullName": "Test", "ageYears": 24, "mobileNumber": "9876501111", "village": "Rampur"},
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert denied.status_code == 403

    # ASHA registers new mother
    created_mom = client.post(
        "/api/mothers",
        json={
            "fullName": "Sita Verma",
            "ageYears": 25,
            "mobileNumber": "9876501111",
            "village": "Rampur",
            "gestationalWeeks": 30,
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert created_mom.status_code == 201
    mom_id = created_mom.json()["data"]["mother"]["id"]

    # ASHA submits urgent checkup -> auto-creates referral
    chk = client.post(
        "/api/checkups",
        json={
            "motherId": mom_id,
            "gestationalWeeks": 30,
            "systolicBp": 152,
            "diastolicBp": 96,
            "hemoglobinGdl": 8.4,
            "dangerSigns": ["Severe headache"],
            "idempotencyKey": "chk-sita-1",
            "targetFacilityId": "fac-rampur-phc",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert chk.status_code == 201
    assert chk.json()["data"]["checkup"]["aiRiskLevel"] == "URGENT"
    ref_id = chk.json()["data"]["autoReferralId"]
    assert ref_id is not None

    # Idempotent checkup replay returns 200 deduplicated=True
    chk_dup = client.post(
        "/api/checkups",
        json={
            "motherId": mom_id,
            "gestationalWeeks": 30,
            "systolicBp": 152,
            "diastolicBp": 96,
            "hemoglobinGdl": 8.4,
            "dangerSigns": ["Severe headache"],
            "idempotencyKey": "chk-sita-1",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert chk_dup.status_code == 200
    assert chk_dup.json()["data"]["deduplicated"] is True

    # History endpoint returns checkup trajectory
    hist = client.get(f"/api/checkups/{mom_id}/history", headers={"Authorization": f"Bearer {doc_token}"})
    assert hist.status_code == 200
    assert hist.json()["data"]["totalVisits"] == 1

    # ASHA cannot issue doctor care instructions -> 403
    asha_instr = client.post(
        f"/api/referrals/{ref_id}/instructions",
        json={"instructionText": "Take medicine"},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert asha_instr.status_code == 403

    # Doctor submits care instruction -> 201
    doc_instr = client.post(
        f"/api/referrals/{ref_id}/instructions",
        json={"instructionText": "Admit for BP monitoring and repeat labs.", "followUpWithinHours": 12},
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert doc_instr.status_code == 201
    assert doc_instr.json()["data"]["careInstruction"]["approvedByClinician"] is True

    # Facilities, hospitals, beds, and admin-only bed update
    facs = client.get("/api/facilities?lat=26.8467&lng=80.9462")
    assert facs.status_code == 200
    assert facs.json()["data"]["total"] >= 5

    beds = client.get("/api/beds")
    assert beds.status_code == 200
    bed_id = beds.json()["data"]["beds"][0]["id"]

    assert (
        client.patch(
            f"/api/beds/{bed_id}",
            json={"availableBeds": 5},
            headers={"Authorization": f"Bearer {asha_token}"},
        ).status_code
        == 403
    )
    bed_ok = client.patch(
        f"/api/beds/{bed_id}",
        json={"availableBeds": 5},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bed_ok.status_code == 200

    # SOS never falsely claims ambulance dispatched
    sos = client.post(
        "/api/sos",
        json={"motherId": mom_id, "latitude": 26.8467, "longitude": 80.9462, "symptoms": ["Bleeding"]},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert sos.status_code == 201
    assert sos.json()["data"]["sos"]["ambulanceDispatched"] is False

    # Bookings
    booking = client.post(
        "/api/bookings",
        json={
            "motherId": mom_id,
            "facilityId": "fac-rampur-phc",
            "scheduledAt": "2026-12-20T10:30:00Z",
            "timeSlotLabel": "10:30 AM",
            "reason": "High-risk BP follow-up",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert booking.status_code == 201

    # Sync batch idempotency
    sync_payload = {
        "items": [
            {
                "clientMutationId": "mut-chk-99",
                "entityType": "checkup",
                "payload": {
                    "motherId": mom_id,
                    "gestationalWeeks": 31,
                    "systolicBp": 130,
                    "diastolicBp": 84,
                    "hemoglobinGdl": 9.9,
                },
            }
        ]
    }
    sync1 = client.post("/api/sync/batch", json=sync_payload, headers={"Authorization": f"Bearer {asha_token}"})
    assert sync1.status_code == 200
    assert sync1.json()["data"]["applied"] == 1
    sync2 = client.post("/api/sync/batch", json=sync_payload, headers={"Authorization": f"Bearer {asha_token}"})
    assert sync2.status_code == 200
    assert sync2.json()["data"]["duplicates"] == 1
