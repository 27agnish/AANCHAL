"""Phase 1 Backend Integration API tests covering all newly added & modified endpoints."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone
from fastapi.testclient import TestClient


def _login(client: TestClient, identifier: str, password: str) -> str:
    res = client.post("/api/auth/login", json={"identifier": identifier, "password": password})
    assert res.status_code == 200
    return res.json()["data"]["accessToken"]


def test_mother_self_profile_and_care_card_claim(client: TestClient):
    asha_token = _login(client, "9876543211", "Asha@1234")

    # 1. Self-onboarding for a brand-new mother account
    reg_self = client.post(
        "/api/auth/register",
        json={
            "fullName": "Kavita Devi",
            "mobileNumber": "9876511122",
            "password": "StrongPass1",
            "confirmPassword": "StrongPass1",
            "role": "MOTHER",
            "villageOrLocation": "Rampur",
        },
    )
    assert reg_self.status_code == 201
    kavita_token = reg_self.json()["data"]["accessToken"]

    self_prof = client.post(
        "/api/mothers/self-profile",
        json={
            "ageYears": 24,
            "village": "Rampur",
            "block": "Sadar Block",
            "district": "Lucknow",
            "latitude": 26.85,
            "longitude": 80.95,
            "gestationalWeeks": 20,
        },
        headers={"Authorization": f"Bearer {kavita_token}"},
    )
    assert self_prof.status_code == 201
    assert self_prof.json()["data"]["mother"]["careCardId"].startswith("ANC-SELF-")

    dup_self = client.post(
        "/api/mothers/self-profile",
        json={"ageYears": 24, "village": "Rampur"},
        headers={"Authorization": f"Bearer {kavita_token}"},
    )
    assert dup_self.status_code == 409

    # 2. ASHA registers an unlinked mother, then Mother claims via Care Card ID
    asha_mom = client.post(
        "/api/mothers",
        json={
            "fullName": "Pooja Kumari",
            "ageYears": 26,
            "mobileNumber": "9876522233",
            "village": "Rampur",
            "careCardId": "ANC-CLAIM-0099",
            "gestationalWeeks": 29,
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert asha_mom.status_code == 201
    pooja_mom_id = asha_mom.json()["data"]["mother"]["id"]

    reg_pooja = client.post(
        "/api/auth/register",
        json={
            "fullName": "Pooja Kumari",
            "mobileNumber": "9876522299",
            "password": "StrongPass1",
            "confirmPassword": "StrongPass1",
            "role": "MOTHER",
            "villageOrLocation": "Rampur",
        },
    )
    assert reg_pooja.status_code == 201
    pooja_token = reg_pooja.json()["data"]["accessToken"]

    bad_claim = client.post(
        "/api/mothers/claim-care-card",
        json={"careCardId": "ANC-CLAIM-0099", "mobileLastFour": "0000"},
        headers={"Authorization": f"Bearer {pooja_token}"},
    )
    assert bad_claim.status_code == 403

    ok_claim = client.post(
        "/api/mothers/claim-care-card",
        json={"careCardId": "ANC-CLAIM-0099", "mobileLastFour": "2233"},
        headers={"Authorization": f"Bearer {pooja_token}"},
    )
    assert ok_claim.status_code == 200
    assert ok_claim.json()["data"]["linked"] is True

    # Pregnancy status transition by ASHA
    preg_upd = client.patch(
        f"/api/mothers/{pooja_mom_id}/pregnancy",
        json={"status": "HIGH_RISK", "gestationalWeeks": 31.5},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert preg_upd.status_code == 200
    assert preg_upd.json()["data"]["pregnancy"]["status"] == "HIGH_RISK"


def test_newborns_vaccinations_and_care_instruction_acknowledgements(client: TestClient):
    mother_token = _login(client, "9876543210", "Mother@123")
    asha_token = _login(client, "9876543211", "Asha@1234")
    doc_token = _login(client, "9876543212", "Doctor@123")

    # Newborn create RBAC & lifecycle
    denied_nb = client.post(
        "/api/newborns",
        json={
            "motherId": "mom-priya-001",
            "name": "Baby Girl",
            "sex": "FEMALE",
            "dateOfBirth": "2026-12-10",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert denied_nb.status_code == 403

    nb = client.post(
        "/api/newborns",
        json={
            "motherId": "mom-priya-001",
            "name": "Aarav Kumar",
            "sex": "MALE",
            "dateOfBirth": "2026-12-10",
            "birthWeightKg": 3.1,
            "deliveryFacilityId": "fac-rampur-phc",
            "apgarScore": 9,
            "markPregnancyDelivered": True,
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert nb.status_code == 201
    nb_id = nb.json()["data"]["newborn"]["id"]

    nb_list = client.get("/api/mothers/mom-priya-001/newborns", headers={"Authorization": f"Bearer {mother_token}"})
    assert nb_list.status_code == 200
    assert any(item["id"] == nb_id for item in nb_list.json()["data"]["newborns"])

    nb_patch = client.patch(
        f"/api/newborns/{nb_id}",
        json={"notes": "Healthy breastfeeding established"},
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert nb_patch.status_code == 200
    assert nb_patch.json()["data"]["newborn"]["notes"] == "Healthy breastfeeding established"

    # Generate UIP schedule idempotently + update vaccine
    sched1 = client.post(
        "/api/vaccinations/mother/mom-priya-001/generate-schedule",
        json={"newbornId": nb_id, "anchorDate": "2026-12-10"},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert sched1.status_code == 201
    assert sched1.json()["data"]["createdCount"] == 4

    sched2 = client.post(
        "/api/vaccinations/mother/mom-priya-001/generate-schedule",
        json={"newbornId": nb_id, "anchorDate": "2026-12-10"},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert sched2.status_code == 201
    assert sched2.json()["data"]["createdCount"] == 0

    vax_list = client.get(
        f"/api/vaccinations/newborn/{nb_id}",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert vax_list.status_code == 200
    vax_id = vax_list.json()["data"]["vaccinations"][0]["id"]

    vax_done = client.patch(
        f"/api/vaccinations/{vax_id}",
        json={"status": "COMPLETED", "batchNumber": "BCG-441"},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert vax_done.status_code == 200
    assert vax_done.json()["data"]["vaccination"]["status"] == "COMPLETED"

    # Care instruction listing + acknowledgement by ASHA & Mother
    instr_list = client.get(
        "/api/mothers/mom-priya-001/care-instructions",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert instr_list.status_code == 200
    assert instr_list.json()["data"]["total"] >= 1
    inst_id = instr_list.json()["data"]["careInstructions"][0]["id"]

    ack_mom = client.patch(
        f"/api/care-instructions/{inst_id}/acknowledge",
        json={"acknowledgementNote": "Understood follow-up steps"},
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert ack_mom.status_code == 200
    assert ack_mom.json()["data"]["careInstruction"]["acknowledgedByMotherAt"] is not None

    ack_asha = client.patch(
        f"/api/care-instructions/{inst_id}/acknowledge",
        json={"acknowledgementNote": "Mother briefed during visit"},
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert ack_asha.status_code == 200
    assert ack_asha.json()["data"]["careInstruction"]["acknowledgedByAshaAt"] is not None

    ack_doc = client.patch(
        f"/api/care-instructions/{inst_id}/acknowledge",
        json={},
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert ack_doc.status_code == 403


def test_admin_facilities_hospitals_beds_and_booking_reschedule_conflict(client: TestClient):
    admin_token = _login(client, "9876543213", "Admin@1234")
    mother_token = _login(client, "9876543210", "Mother@123")

    # Admin creates a facility -> hospital -> bed ward
    fac_res = client.post(
        "/api/facilities",
        json={
            "name": "Patia Maternal Care Centre",
            "facilityType": "PHC",
            "address": "Patia Square, Bhubaneswar",
            "villageOrCity": "Patia",
            "district": "Khordha",
            "state": "Odisha",
            "latitude": 20.3533,
            "longitude": 85.8266,
            "contactPhone": "+91-674-2741100",
            "services": ["ANC", "Delivery"],
            "doctorsAvailableCount": 2,
            "is24x7": True,
            "isEmergencyCapable": True,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert fac_res.status_code == 201
    fac_id = fac_res.json()["data"]["facility"]["id"]

    hosp_res = client.post(
        "/api/hospitals",
        json={
            "facilityId": fac_id,
            "hospitalCode": "OD-KHD-PATIA-01",
            "maternityWardCount": 2,
            "ambulancesReady": 1,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert hosp_res.status_code == 201
    hosp_id = hosp_res.json()["data"]["hospital"]["id"]

    bed_res = client.post(
        "/api/beds",
        json={
            "hospitalId": hosp_id,
            "wardName": "Labor Bay A",
            "bedType": "LABOR_ROOM",
            "totalBeds": 6,
            "availableBeds": 4,
        },
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert bed_res.status_code == 201
    assert bed_res.json()["data"]["bed"]["occupiedBeds"] == 2

    # Booking reschedule duplicate-slot prevention
    b1 = client.post(
        "/api/bookings",
        json={
            "motherId": "mom-priya-001",
            "facilityId": fac_id,
            "scheduledAt": "2026-12-22T09:00:00Z",
            "timeSlotLabel": "09:00 AM",
            "reason": "ANC Visit 1",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    b2 = client.post(
        "/api/bookings",
        json={
            "motherId": "mom-priya-001",
            "facilityId": fac_id,
            "scheduledAt": "2026-12-22T11:00:00Z",
            "timeSlotLabel": "11:00 AM",
            "reason": "ANC Visit 2",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert b1.status_code == 201
    assert b2.status_code == 201

    conflict = client.patch(
        f"/api/bookings/{b2.json()['data']['booking']['id']}",
        json={
            "status": "RESCHEDULED",
            "scheduledAt": "2026-12-22T09:00:00Z",
            "timeSlotLabel": "09:00 AM",
        },
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert conflict.status_code == 409


def test_auth_notifications_parity_and_extended_sync_batch(client: TestClient):
    mother_token = _login(client, "9876543210", "Mother@123")
    asha_token = _login(client, "9876543211", "Asha@1234")
    doc_token = _login(client, "9876543212", "Doctor@123")
    admin_token = _login(client, "9876543213", "Admin@1234")

    # Notification create (staff) + delete (recipient)
    n_create = client.post(
        "/api/notifications",
        json={
            "recipientId": "usr-mother-priya",
            "title": "TT Booster Reminder",
            "message": "Please visit Rampur PHC tomorrow morning.",
            "category": "CHILD_VACCINATION",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert n_create.status_code == 201
    nid = n_create.json()["data"]["notification"]["id"]

    n_del = client.delete(
        f"/api/notifications/{nid}",
        headers={"Authorization": f"Bearer {mother_token}"},
    )
    assert n_del.status_code == 200

    # Referral auto-target facility + status-change notification to Mother
    ref_res = client.post(
        "/api/referrals",
        json={
            "motherId": "mom-priya-001",
            "triggerReason": "Persistently elevated BP on repeat check",
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert ref_res.status_code == 201
    assert ref_res.json()["data"]["referral"]["targetFacilityId"] is not None
    ref_id = ref_res.json()["data"]["referral"]["id"]

    ref_ack = client.patch(
        f"/api/referrals/{ref_id}",
        json={"status": "ACKNOWLEDGED"},
        headers={"Authorization": f"Bearer {doc_token}"},
    )
    assert ref_ack.status_code == 200

    # Extended offline sync batch: booking + newborn + vaccination + future conflict
    future_ts = (datetime.now(timezone.utc) + timedelta(hours=1)).isoformat()
    sync_res = client.post(
        "/api/sync/batch",
        json={
            "items": [
                {
                    "clientMutationId": "sync-bkg-1",
                    "entityType": "booking",
                    "clientUpdatedAt": future_ts,
                    "payload": {
                        "motherId": "mom-priya-001",
                        "facilityId": "fac-rampur-phc",
                        "scheduledAt": "2026-12-28T10:00:00Z",
                        "timeSlotLabel": "10:00 AM",
                        "reason": "Offline scheduled ANC follow-up",
                    },
                },
                {
                    "clientMutationId": "sync-nb-1",
                    "entityType": "newborn",
                    "payload": {
                        "motherId": "mom-priya-001",
                        "name": "Baby Ananya",
                        "sex": "FEMALE",
                        "dateOfBirth": "2026-12-11",
                    },
                },
                {
                    "clientMutationId": "sync-vax-1",
                    "entityType": "vaccination",
                    "payload": {
                        "motherId": "mom-priya-001",
                        "vaccineName": "Td-Booster",
                        "doseLabel": "Antenatal",
                        "dueDate": "2026-12-18",
                    },
                },
            ]
        },
        headers={"Authorization": f"Bearer {asha_token}"},
    )
    assert sync_res.status_code == 200
    assert sync_res.json()["data"]["applied"] == 3

    # Auth admin/staff & logout/reset endpoints
    staff_moms = client.get("/api/auth/staff/mothers", headers={"Authorization": f"Bearer {asha_token}"})
    assert staff_moms.status_code == 200
    assert staff_moms.json()["data"]["total"] >= 1

    admin_users = client.get("/api/auth/admin/users", headers={"Authorization": f"Bearer {admin_token}"})
    assert admin_users.status_code == 200
    assert admin_users.json()["data"]["total"] >= 4

    forgot = client.post("/api/auth/forgot-password", json={"identifier": "9876543210"})
    assert forgot.status_code == 200
    otp = forgot.json()["data"]["devMockOtp"]
    reset = client.post(
        "/api/auth/reset-password",
        json={
            "identifier": "9876543210",
            "otp": otp,
            "newPassword": "NewMother@123",
            "confirmPassword": "NewMother@123",
        },
    )
    assert reset.status_code == 200

    # Old mother token must now be revoked because token_version incremented
    revoked = client.get("/api/auth/me", headers={"Authorization": f"Bearer {mother_token}"})
    assert revoked.status_code == 401
