"""Comprehensive verification tests for Authentication & RBAC module."""

from __future__ import annotations

from fastapi.testclient import TestClient


def _register_user(
    client: TestClient,
    *,
    full_name: str = "Sunita Devi",
    mobile: str = "9876543210",
    email: str | None = "sunita@example.com",
    password: str = "StrongPass1",
    confirm_password: str = "StrongPass1",
    role: str = "MOTHER",
    village: str = "Patia, Bhubaneswar",
    invite_code: str | None = None,
):
    return client.post(
        "/api/auth/register",
        json={
            "fullName": full_name,
            "mobileNumber": mobile,
            "email": email,
            "password": password,
            "confirmPassword": confirm_password,
            "role": role,
            "villageOrLocation": village,
            "inviteCode": invite_code,
        },
    )


def test_registration_validation_and_mobile_normalization(client: TestClient):
    # Invalid Indian mobile (starts with 4)
    bad_mobile = _register_user(client, mobile="4876543210")
    assert bad_mobile.status_code == 400
    assert bad_mobile.json()["success"] is False
    assert bad_mobile.json()["error"]["code"] == "VALIDATION_ERROR"

    # Weak password (no uppercase/digit)
    weak_pw = _register_user(client, password="weakpassword", confirm_password="weakpassword")
    assert weak_pw.status_code == 400
    assert weak_pw.json()["error"]["code"] == "VALIDATION_ERROR"

    # Mismatched confirmPassword
    mismatch = _register_user(client, password="StrongPass1", confirm_password="StrongPass2")
    assert mismatch.status_code == 400
    assert mismatch.json()["error"]["code"] == "VALIDATION_ERROR"

    # Valid registration with +91 formatting
    ok = _register_user(client, mobile="+91 98765-43210")
    assert ok.status_code == 201
    body = ok.json()
    assert body["success"] is True
    assert body["data"]["user"]["mobileNumber"] == "9876543210"
    assert "passwordHash" not in body["data"]["user"]
    assert "password" not in body["data"]["user"]
    assert "timestamp" in body["meta"]

    # Duplicate mobile -> 409
    dup_mobile = _register_user(client, mobile="9876543210", email="other@example.com")
    assert dup_mobile.status_code == 409
    assert dup_mobile.json()["error"]["code"] == "MOBILE_ALREADY_REGISTERED"

    # Duplicate email -> 409
    dup_email = _register_user(client, mobile="9876543299", email="SUNITA@EXAMPLE.COM")
    assert dup_email.status_code == 409
    assert dup_email.json()["error"]["code"] == "EMAIL_ALREADY_REGISTERED"


def test_admin_and_doctor_invite_codes(client: TestClient, monkeypatch):
    # Admin without code rejected
    no_code = _register_user(
        client,
        full_name="Admin User",
        mobile="9876543213",
        email="admin@example.com",
        role="ADMIN",
    )
    assert no_code.status_code == 403
    assert no_code.json()["error"]["code"] == "INVALID_INVITE_CODE"

    # Admin with dev fallback code succeeds
    with_code = _register_user(
        client,
        full_name="Admin User",
        mobile="9876543213",
        email="admin@example.com",
        role="ADMIN",
        invite_code="KIIT-MCH-ADMIN-2027",
    )
    assert with_code.status_code == 201

    # Doctor invite enforcement when DOCTOR_INVITE_CODE is configured
    monkeypatch.setenv("DOCTOR_INVITE_CODE", "DOC-ODISHA-2027")
    bad_doc = _register_user(
        client,
        full_name="Dr. Nayak",
        mobile="9876543212",
        email="doc@example.com",
        role="DOCTOR",
        invite_code="WRONG",
    )
    assert bad_doc.status_code == 403
    good_doc = _register_user(
        client,
        full_name="Dr. Nayak",
        mobile="9876543212",
        email="doc@example.com",
        role="DOCTOR",
        invite_code="DOC-ODISHA-2027",
    )
    assert good_doc.status_code == 201


def test_login_mobile_and_email_wrong_password_logout_and_me(client: TestClient):
    _register_user(client, mobile="9876543210", email="mother@example.com")

    # Wrong password -> 401
    bad = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "WrongPassword1"},
    )
    assert bad.status_code == 401
    assert bad.json()["error"]["code"] == "INVALID_CREDENTIALS"

    # Login via mobile with +91 prefix
    ok_mobile = client.post(
        "/api/auth/login",
        json={"identifier": "+91 9876543210", "password": "StrongPass1", "rememberMe": True},
    )
    assert ok_mobile.status_code == 200
    assert ok_mobile.json()["data"]["user"]["email"] == "mother@example.com"

    # /me works via cookie set by login
    me_res = client.get("/api/auth/me")
    assert me_res.status_code == 200
    assert me_res.json()["data"]["user"]["role"] == "MOTHER"

    # Logout clears cookie
    out_res = client.post("/api/auth/logout")
    assert out_res.status_code == 200
    assert "max-age=0" in out_res.headers.get("set-cookie", "").lower()

    # /me now fails without token
    me_after = client.get("/api/auth/me")
    assert me_after.status_code == 401

    # Login via email (case-insensitive)
    ok_email = client.post(
        "/api/auth/login",
        json={"identifier": "MOTHER@EXAMPLE.COM", "password": "StrongPass1"},
    )
    assert ok_email.status_code == 200
    token = ok_email.json()["data"]["accessToken"]

    # Bearer token also works
    me_bearer = client.get("/api/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert me_bearer.status_code == 200


def test_inactive_user_and_rbac_cross_role_denial(client: TestClient):
    mother_res = _register_user(client, mobile="9876543210", email="m1@example.com", role="MOTHER")
    mother_id = mother_res.json()["data"]["user"]["id"]
    mother_token = mother_res.json()["data"]["accessToken"]

    asha_res = _register_user(
        client, full_name="Mamata ASHA", mobile="9876543211", email="a1@example.com", role="ASHA"
    )
    asha_id = asha_res.json()["data"]["user"]["id"]

    # MOTHER denied admin endpoints -> 403
    assert (
        client.get(
            "/api/auth/admin/users",
            headers={"Authorization": f"Bearer {mother_token}"},
        ).status_code
        == 403
    )
    assert (
        client.patch(
            f"/api/auth/admin/users/{mother_id}",
            json={"role": "ADMIN"},
            headers={"Authorization": f"Bearer {mother_token}"},
        ).status_code
        == 403
    )

    # Admin registers and assigns ASHA + deactivates mother
    admin_res = _register_user(
        client,
        full_name="Ramesh Admin",
        mobile="9876543213",
        email="adm@example.com",
        role="ADMIN",
        invite_code="KIIT-MCH-ADMIN-2027",
    )
    admin_token = admin_res.json()["data"]["accessToken"]

    assign = client.patch(
        f"/api/auth/admin/users/{mother_id}",
        json={"assignedAshaId": asha_id},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert assign.status_code == 200
    assert assign.json()["data"]["user"]["assignedAshaId"] == asha_id

    deactivate = client.patch(
        f"/api/auth/admin/users/{mother_id}",
        json={"isActive": False},
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert deactivate.status_code == 200
    assert deactivate.json()["data"]["user"]["isActive"] is False

    # Inactive user rejected on /me (403) and /login (403)
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {mother_token}"}).status_code
        == 403
    )
    login_deactivated = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "StrongPass1"},
    )
    assert login_deactivated.status_code == 403
    assert login_deactivated.json()["error"]["code"] == "ACCOUNT_DEACTIVATED"


def test_mobile_otp_forgot_and_reset_password_flow(client: TestClient):
    reg = _register_user(client, mobile="9876543210", email="otp@example.com")
    old_token = reg.json()["data"]["accessToken"]

    # Request OTP in dev mode -> returns devMockOtp in meta
    forgot = client.post("/api/auth/forgot-password", json={"mobileNumber": "9876543210"})
    assert forgot.status_code == 200
    otp = forgot.json()["meta"]["devMockOtp"]
    assert len(otp) == 6 and otp.isdigit()

    # Wrong OTP fails
    wrong = client.post(
        "/api/auth/reset-password",
        json={
            "mobileNumber": "9876543210",
            "otp": "000000" if otp != "000000" else "111111",
            "newPassword": "NewPassword1",
            "confirmPassword": "NewPassword1",
        },
    )
    assert wrong.status_code == 400
    assert wrong.json()["error"]["code"] == "INVALID_OTP"

    # Correct OTP succeeds and revokes prior JWT
    reset = client.post(
        "/api/auth/reset-password",
        json={
            "mobileNumber": "9876543210",
            "otp": otp,
            "newPassword": "NewPassword1",
            "confirmPassword": "NewPassword1",
        },
    )
    assert reset.status_code == 200

    # Prior token is revoked -> 401
    assert (
        client.get("/api/auth/me", headers={"Authorization": f"Bearer {old_token}"}).status_code
        == 401
    )

    # Single-use OTP cannot be reused
    reuse = client.post(
        "/api/auth/reset-password",
        json={
            "mobileNumber": "9876543210",
            "otp": otp,
            "newPassword": "AnotherPassword1",
            "confirmPassword": "AnotherPassword1",
        },
    )
    assert reuse.status_code == 400

    # Login with new password succeeds
    login_new = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "NewPassword1"},
    )
    assert login_new.status_code == 200


def test_login_rate_limiting(client: TestClient):
    _register_user(client, mobile="9876543210")
    for _ in range(10):
        res = client.post(
            "/api/auth/login",
            json={"identifier": "9876543210", "password": "WrongPassword1"},
        )
        assert res.status_code == 401

    blocked = client.post(
        "/api/auth/login",
        json={"identifier": "9876543210", "password": "StrongPass1"},
    )
    assert blocked.status_code == 429
    assert blocked.json()["error"]["code"] == "TOO_MANY_ATTEMPTS"
