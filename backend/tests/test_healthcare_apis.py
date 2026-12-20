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


def test_facilities_hospitals_beds_handle_empty_db_missing_beds_and_coord_validation(tmp_path):
    from sqlalchemy import create_engine
    from sqlalchemy.orm import sessionmaker
    from app.core.config import Settings
    from app.database.base import Base
    from app.database.session import get_db
    from app.main import create_app
    from app.models.facility import HealthcareFacility, Hospital

    db_file = tmp_path / "empty_fac.db"
    engine = create_engine(f"sqlite:///{db_file}", connect_args={"check_same_thread": False})
    Base.metadata.create_all(bind=engine)
    EmptySession = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)

    app = create_app(Settings(ENVIRONMENT="development"))

    def _override_db():
        s = EmptySession()
        try:
            yield s
            s.commit()
        finally:
            s.close()

    app.dependency_overrides[get_db] = _override_db
    with TestClient(app) as tc:
        # 1. Empty DB returns 200 with empty arrays (never 500)
        for path in ["/api/facilities?lat=26.8467&lng=80.9462", "/api/facilities", "/api/hospitals", "/api/beds"]:
            res = tc.get(path)
            assert res.status_code == 200, res.text
            assert res.json()["data"]["total"] == 0

        # 2. Invalid/unpaired/non-finite coordinates return 422 validation error, never 500
        assert tc.get("/api/facilities?lat=999&lng=80.9462").status_code == 422
        assert tc.get("/api/facilities?lat=26.8467&lng=999").status_code == 422
        assert tc.get("/api/facilities?lat=26.8467").status_code == 422
        assert tc.get("/api/facilities?lat=nan&lng=80.9462").status_code == 422

        # 3. Hospital with zero bed records serializes cleanly with beds=[] and totalAvailableBeds=0
        with EmptySession() as s:
            fac = HealthcareFacility(
                id="fac-empty-beds",
                name="District Clinic",
                facility_type="GOV_HOSPITAL",
                address="Main Road",
                village_or_city="Sadar",
                district="Lucknow",
                state="Uttar Pradesh",
                latitude=26.85,
                longitude=80.95,
                contact_phone="108",
                services=[],
            )
            hosp = Hospital(
                id="hosp-empty-beds",
                facility_id="fac-empty-beds",
                hospital_code="HOSP-EMPTY-01",
                on_duty_specialists=[],
            )
            s.add_all([fac, hosp])
            s.commit()

        h_res = tc.get("/api/hospitals?lat=26.8467&lng=80.9462")
        assert h_res.status_code == 200
        hosp_dto = h_res.json()["data"]["hospitals"][0]
        assert hosp_dto["beds"] == []
        assert hosp_dto["totalAvailableBeds"] == 0
        assert hosp_dto["distanceKm"] is not None

        b_res = tc.get("/api/beds/hosp-empty-beds")
        assert b_res.status_code == 200
        assert b_res.json()["data"]["beds"] == []
        assert b_res.json()["data"]["total"] == 0

        f_no_coords = tc.get("/api/facilities")
        assert f_no_coords.status_code == 200
        assert f_no_coords.json()["data"]["facilities"][0]["distanceKm"] is None

        # 4. Unreachable database raises OperationalError -> clean 503 DATABASE_UNAVAILABLE without credential leak
        from sqlalchemy.exc import OperationalError

        def _broken_db():
            raise OperationalError(
                "SELECT 1",
                {},
                Exception("postgresql+psycopg://user:supersecret@localhost:5432/aanchal_db connection refused"),
            )
            yield  # pragma: no cover

        app.dependency_overrides[get_db] = _broken_db
        broken_res = tc.get("/api/facilities")
        assert broken_res.status_code == 503
        body = broken_res.json()
        assert body["error"]["code"] == "DATABASE_UNAVAILABLE"
        assert "supersecret" not in broken_res.text

    engine.dispose()
