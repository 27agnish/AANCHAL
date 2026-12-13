"""Additional RBAC, validation, booking, bed, SOS, and rate-limit tests."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_mother_isolation_and_profile_update_restrictions(client: TestClient):
    # Register a second mother in another village
    reg = client.post(
        "/api/auth/register",
        json={
            "fullName": "Rani Devi",
            "mobileNumber": "9876599999",
            "email": "rani@example.com",
            "password": "StrongPass1",
            "confirmPassword": "StrongPass1",
            "role": "MOTHER",
            "villageOrLocation": "Sitapur",
        },
    )
    assert reg.status_code == 201
    rani_token = reg.json()["data"]["accessToken"]

    # Rani cannot read Priya's mother profile, checkups, or referrals -> 403
    assert (
        client.get("/api/mothers/mom-priya-001", headers={"Authorization": f"Bearer {rani_token}"}).status_code
        == 403
    )
    assert (
        client.get("/api/checkups/mom-priya-001", headers={"Authorization": f"Bearer {rani_token}"}).status_code
        == 403
    )
    assert (
        client.get("/api/referrals/ref-priya-001", headers={"Authorization": f"Bearer {rani_token}"}).status_code
        == 403
    )

    # Priya can read her own record and update only preferredLanguage / emergencyContact
    priya_token = _login(client, "9876543210", "Mother@123")
    own = client.get("/api/mothers/mom-priya-001", headers={"Authorization": f"Bearer {priya_token}"})
    assert own.status_code == 200

    denied_patch = client.patch(
        "/api/mothers/mom-priya-001",
        json={"village": "OtherVillage"},
        headers={"Authorization": f"Bearer {priya_token}"},
    )
    assert denied_patch.status_code == 403

    ok_patch = client.patch(
        "/api/mothers/mom-priya-001",
        json={"preferredLanguage": "or"},
        headers={"Authorization": f"Bearer {priya_token}"},
    )
    assert ok_patch.status_code == 200
    assert ok_patch.json()["data"]["mother"]["preferredLanguage"] == "or"


def test_facilities_hospitals_beds_validation_and_sos_dispatch(client: TestClient):
    admin_token = _login(client, "9876543213", "Admin@1234")
    asha_token = _login(client, "9876543211", "Asha@1234")
    doc_token = _login(client, "9876543212", "Doctor@123")

    # Facility filters & hospital details
    phcs = client.get("/api/facilities?facilityType=PHC&lat=26.8467&lng=80.9462")
    assert phcs.status_code == 200
    assert all(f["facilityType"] == "PHC" for f in phcs.json()["data"]["facilities"])

    hosps = client.get("/api/hospitals?lat=26.8467&lng=80.9462")
    assert hosps.status_code == 200
    assert hosps.json()["data"]["total"] >= 2
    hosp_id = hosps.json()["data"]["hospitals"][0]["id"]

    hosp_detail = client.get(f"/api/hospitals/{hosp_id}")
    assert hosp_detail.status_code == 200

    hosp_beds = client.get(f"/api/beds/{hosp_id}")
    assert hosp_beds.status_code == 200
    bed_id = hosp_beds.json()["data"]["beds"][0]["id"]

    # Exceeds schema max -> 422, exceeds ward total -> 400
    too_large = client.patch(
        f"/api/beds/{bed_id}",
        json={"availableBeds": 9999},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert too_large.status_code == 422

    bad_bed = client.patch(
        f"/api/beds/{bed_id}",
        json={"availableBeds": 100},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bad_bed.status_code == 400

    # SOS dispatch requires dispatchReference when ambulanceDispatched=True
    sos = client.post(
        "/api/sos",
        json={"motherId": "mom-priya-001", "latitude": 26.8467, "longitude": 80.9462},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert sos.status_code == 201
    sos_id = sos.json()["data"]["sos"]["id"]
    assert sos.json()["data"]["sos"]["ambulanceDispatched"] is False

    bad_dispatch = client.patch(
        f"/api/sos/{sos_id}",
        json={"status": "AMBULANCE_CONFIRMED", "ambulanceDispatched": True},
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert bad_dispatch.status_code == 400

    ok_dispatch = client.patch(
        f"/api/sos/{sos_id}",
        json={
            "status": "AMBULANCE_CONFIRMED",
            "ambulanceDispatched": True,
            "dispatchReference": "108-LKO-8842",
        },
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert ok_dispatch.status_code == 200
    assert ok_dispatch.json()["data"]["sos"]["ambulanceDispatched"] is True
    assert ok_dispatch.json()["data"]["sos"]["dispatchReference"] == "108-LKO-8842"
