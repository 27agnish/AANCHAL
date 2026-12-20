"""Backend 23-language API & notification localization tests."""

from __future__ import annotations

import pytest

from app.core.i18n import MESSAGES, SUPPORTED_LANG_CODES, normalize_lang_code, translate

SCRIPT_RANGES = {
    "hi": (0x0900, 0x097F), "mr": (0x0900, 0x097F), "ne": (0x0900, 0x097F),
    "kok": (0x0900, 0x097F), "mai": (0x0900, 0x097F), "doi": (0x0900, 0x097F),
    "brx": (0x0900, 0x097F), "ks": (0x0900, 0x097F), "sa": (0x0900, 0x097F),
    "sd": (0x0900, 0x097F),
    "bn": (0x0980, 0x09FF), "as": (0x0980, 0x09FF), "mni": (0x0980, 0x09FF),
    "or": (0x0B00, 0x0B7F),
    "gu": (0x0A80, 0x0AFF),
    "pa": (0x0A00, 0x0A7F),
    "ta": (0x0B80, 0x0BFF),
    "te": (0x0C00, 0x0C7F),
    "kn": (0x0C80, 0x0CFF),
    "ml": (0x0D00, 0x0D7F),
    "sat": (0x1C50, 0x1C7F),
    "ur": (0x0600, 0x06FF),
}


def test_backend_supports_all_23_languages():
    assert len(SUPPORTED_LANG_CODES) == 23
    for key, lang_map in MESSAGES.items():
        for code in SUPPORTED_LANG_CODES:
            assert code in lang_map, f"Missing {code} in backend MESSAGES[{key}]"
            assert lang_map[code].strip(), f"Empty {code} in backend MESSAGES[{key}]"


@pytest.mark.parametrize("lang", SUPPORTED_LANG_CODES)
def test_api_error_localized_in_all_23_languages(client, lang: str):
    res = client.get("/api/auth/me", headers={"X-Aanchal-Lang": lang})
    assert res.status_code == 401
    err = res.json()["error"]
    assert err["code"] == "UNAUTHENTICATED"
    assert err["languageCode"] == lang
    assert err["localizedMessage"].strip()
    if lang != "en":
        lo, hi = SCRIPT_RANGES[lang]
        assert any(lo <= ord(c) <= hi for c in err["localizedMessage"]), (
            f"Localized auth error for {lang} lacks native script: {err['localizedMessage']}"
        )


def test_validation_error_and_ai_languages_endpoint(client):
    langs_res = client.get("/api/ai/languages")
    assert langs_res.status_code == 200
    items = langs_res.json()["data"]["languages"]
    assert len(items) == 23
    assert {item["code"] for item in items} == set(SUPPORTED_LANG_CODES)

    for code in ("en", "hi", "or", "sat", "ur", "ta", "bn"):
        val_res = client.post("/api/auth/login", json={}, headers={"X-Aanchal-Lang": code})
        assert val_res.status_code == 422
        err = val_res.json()["error"]
        assert err["languageCode"] == code
        assert err["localizedMessage"] == translate("VALIDATION_ERROR", code)


@pytest.mark.parametrize("lang", SUPPORTED_LANG_CODES)
def test_booking_and_sos_create_localized_responses_and_notifications(client, lang: str):
    login = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "Mother@123"},
        headers={"X-Aanchal-Lang": lang},
    )
    assert login.status_code == 200, login.text
    assert login.json()["meta"]["languageCode"] == lang
    assert login.json()["meta"]["localizedMessage"] == translate("AUTH_LOGGED_IN", lang)
    token = login.json()["data"]["accessToken"]
    headers = {"Authorization": f"Bearer {token}", "X-Aanchal-Lang": lang}

    mothers_res = client.get("/api/mothers", headers=headers)
    assert mothers_res.status_code == 200
    mother_id = mothers_res.json()["data"]["mothers"][0]["id"]

    fac_res = client.get("/api/facilities?lat=26.8467&lng=80.9462", headers=headers)
    assert fac_res.status_code == 200
    facility_id = fac_res.json()["data"]["facilities"][0]["id"]

    booking_res = client.post(
        "/api/bookings",
        json={
            "motherId": mother_id,
            "facilityId": facility_id,
            "scheduledAt": "2027-01-10T10:30:00Z",
            "timeSlotLabel": "10:30 AM",
            "reason": "Routine ANC Checkup",
        },
        headers=headers,
    )
    assert booking_res.status_code == 201, booking_res.text
    assert booking_res.json()["meta"]["languageCode"] == lang
    loc_msg = booking_res.json()["meta"]["localizedMessage"]
    if lang != "en":
        lo, hi = SCRIPT_RANGES[lang]
        assert any(lo <= ord(c) <= hi for c in loc_msg), (
            f"Booking response lacks native script for {lang}: {loc_msg}"
        )

    sos_res = client.post(
        "/api/sos",
        json={
            "motherId": mother_id,
            "latitude": 26.8467,
            "longitude": 80.9462,
            "symptoms": ["Severe headache"],
        },
        headers=headers,
    )
    assert sos_res.status_code == 201, sos_res.text
    assert sos_res.json()["meta"]["languageCode"] == lang
    sos_msg = sos_res.json()["meta"]["localizedMessage"]
    if lang != "en":
        lo, hi = SCRIPT_RANGES[lang]
        assert any(lo <= ord(c) <= hi for c in sos_msg), (
            f"SOS response lacks native script for {lang}: {sos_msg}"
        )

    assert normalize_lang_code("Santali") == "sat"
    assert normalize_lang_code("ur-IN") == "ur"
