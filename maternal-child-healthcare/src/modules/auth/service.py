"""Core business logic for Authentication, Password Reset OTP, and RBAC User Management."""

from __future__ import annotations

import hmac
import uuid
from datetime import datetime, timedelta, timezone
from typing import Any

from src.shared.config import get_settings
from src.shared.database import get_db, utc_now_iso
from src.shared.responses import ApiError

from .jwt_service import create_access_token
from .models import (
    AdminUpdateUserRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserRole,
    normalize_email,
    normalize_indian_mobile,
    user_row_to_dto,
)
from .otp_provider import dispatch_reset_otp
from .rate_limiter import rate_limiter
from .security import (
    dummy_password_check,
    generate_numeric_otp,
    hash_otp,
    hash_password,
    verify_otp_hash,
    verify_password,
)


def _resolve_identifier(raw: str) -> tuple[str | None, str | None]:
    """Return (normalized_mobile, normalized_email) from a raw login/reset identifier."""
    trimmed = raw.strip()
    if "@" in trimmed:
        try:
            return None, normalize_email(trimmed)
        except ValueError:
            return None, None
    try:
        return normalize_indian_mobile(trimmed), None
    except ValueError:
        return None, None


class AuthService:
    """Service layer for user registration, authentication, OTP reset, and admin RBAC."""

    @staticmethod
    def _validate_invite_code(role: UserRole, invite_code: str | None) -> None:
        settings = get_settings()
        if role == UserRole.ADMIN:
            if settings.IS_PRODUCTION:
                expected = settings.ADMIN_SETUP_CODE
                if not expected:
                    raise ApiError(
                        403,
                        "ADMIN_REGISTRATION_DISABLED",
                        "Admin registration is disabled until ADMIN_SETUP_CODE is configured.",
                    )
            else:
                expected = settings.ADMIN_SETUP_CODE or settings.HACKATHON_ADMIN_FALLBACK_CODE

            if not invite_code or not hmac.compare_digest(invite_code, expected):
                raise ApiError(
                    403,
                    "INVALID_INVITE_CODE",
                    "A valid Admin setup code is required to register as an Administrator.",
                    {"inviteCode": "Invalid or missing Admin setup code"},
                )

        if role == UserRole.DOCTOR and settings.DOCTOR_INVITE_CODE:
            if not invite_code or not hmac.compare_digest(invite_code, settings.DOCTOR_INVITE_CODE):
                raise ApiError(
                    403,
                    "INVALID_INVITE_CODE",
                    "A valid Doctor invite code is required for Medical Officer registration.",
                    {"inviteCode": "Invalid or missing Doctor invite code"},
                )

    @staticmethod
    def register(payload: RegisterRequest) -> tuple[dict[str, Any], str, int]:
        """Register a new user and return ({ user, accessToken, expiresAt }, token, max_age)."""
        AuthService._validate_invite_code(payload.role, payload.inviteCode)
        now = utc_now_iso()
        user_id = str(uuid.uuid4())
        pw_hash = hash_password(payload.password)

        with get_db() as conn:
            existing_mobile = conn.execute(
                "SELECT id FROM users WHERE mobile_number = ?",
                (payload.mobileNumber,),
            ).fetchone()
            if existing_mobile:
                raise ApiError(
                    409,
                    "MOBILE_ALREADY_REGISTERED",
                    "This mobile number is already registered. Please sign in or reset your password.",
                    {"mobileNumber": "Mobile number is already in use"},
                )

            if payload.email:
                existing_email = conn.execute(
                    "SELECT id FROM users WHERE email = ?",
                    (payload.email,),
                ).fetchone()
                if existing_email:
                    raise ApiError(
                        409,
                        "EMAIL_ALREADY_REGISTERED",
                        "This email address is already registered. Please sign in instead.",
                        {"email": "Email is already in use"},
                    )

            conn.execute(
                """
                INSERT INTO users (
                    id, full_name, mobile_number, email, password_hash,
                    role, village_or_location, assigned_asha_id,
                    is_active, token_version, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, NULL, 1, 1, ?, ?)
                """,
                (
                    user_id,
                    payload.fullName,
                    payload.mobileNumber,
                    payload.email,
                    pw_hash,
                    payload.role.value,
                    payload.villageOrLocation,
                    now,
                    now,
                ),
            )
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

        user_dto = user_row_to_dto(row)
        token, expires_at, max_age = create_access_token(
            user_id=user_dto["id"],
            role=user_dto["role"],
            token_version=1,
            remember_me=False,
        )
        return {"user": user_dto, "accessToken": token, "expiresAt": expires_at}, token, max_age

    @staticmethod
    def login(payload: LoginRequest, client_ip: str = "unknown") -> tuple[dict[str, Any], str, int]:
        """Authenticate via mobile or email and return session payload + cookie token."""
        mobile, email = _resolve_identifier(payload.identifier)
        rate_key = mobile or email or payload.identifier.lower()

        rate_limiter.assert_allowed("login_id", rate_key)
        rate_limiter.assert_allowed("login_ip", client_ip)

        row = None
        with get_db() as conn:
            if mobile:
                row = conn.execute(
                    "SELECT * FROM users WHERE mobile_number = ?",
                    (mobile,),
                ).fetchone()
            elif email:
                row = conn.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,),
                ).fetchone()

        if row is None:
            dummy_password_check(payload.password)
            rate_limiter.record_attempt("login_id", rate_key)
            rate_limiter.record_attempt("login_ip", client_ip)
            raise ApiError(
                401,
                "INVALID_CREDENTIALS",
                "Incorrect mobile number/email or password. Please try again.",
            )

        if not verify_password(payload.password, row["password_hash"]):
            rate_limiter.record_attempt("login_id", rate_key)
            rate_limiter.record_attempt("login_ip", client_ip)
            raise ApiError(
                401,
                "INVALID_CREDENTIALS",
                "Incorrect mobile number/email or password. Please try again.",
            )

        if not bool(row["is_active"]):
            raise ApiError(
                403,
                "ACCOUNT_DEACTIVATED",
                "Your account has been deactivated. Please contact your Block Health Administrator.",
            )

        rate_limiter.clear("login_id", rate_key)
        rate_limiter.clear("login_ip", client_ip)

        user_dto = user_row_to_dto(row)
        token, expires_at, max_age = create_access_token(
            user_id=user_dto["id"],
            role=user_dto["role"],
            token_version=int(row["token_version"]),
            remember_me=payload.rememberMe,
        )
        return {"user": user_dto, "accessToken": token, "expiresAt": expires_at}, token, max_age

    @staticmethod
    def get_user_by_id(user_id: str) -> dict[str, Any]:
        with get_db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
        if row is None:
            raise ApiError(404, "USER_NOT_FOUND", "User account not found.")
        return user_row_to_dto(row)

    @staticmethod
    def update_own_profile(user_id: str, payload: UpdateProfileRequest) -> dict[str, Any]:
        updates: list[str] = []
        params: list[Any] = []
        fields = payload.model_fields_set

        with get_db() as conn:
            row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()
            if row is None:
                raise ApiError(404, "USER_NOT_FOUND", "User account not found.")

            if "fullName" in fields and payload.fullName is not None:
                updates.append("full_name = ?")
                params.append(payload.fullName)
            if "villageOrLocation" in fields and payload.villageOrLocation is not None:
                updates.append("village_or_location = ?")
                params.append(payload.villageOrLocation)
            if "email" in fields:
                if payload.email is not None:
                    dup = conn.execute(
                        "SELECT id FROM users WHERE email = ? AND id != ?",
                        (payload.email, user_id),
                    ).fetchone()
                    if dup:
                        raise ApiError(
                            409,
                            "EMAIL_ALREADY_REGISTERED",
                            "This email address is already registered to another account.",
                            {"email": "Email is already in use"},
                        )
                updates.append("email = ?")
                params.append(payload.email)

            if updates:
                updates.append("updated_at = ?")
                params.append(utc_now_iso())
                params.append(user_id)
                conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
                row = conn.execute("SELECT * FROM users WHERE id = ?", (user_id,)).fetchone()

        return user_row_to_dto(row)

    @staticmethod
    def forgot_password(
        payload: ForgotPasswordRequest,
        client_ip: str = "unknown",
    ) -> tuple[dict[str, Any], dict[str, Any]]:
        """Generate a 6-digit SHA-256-hashed OTP and send via pluggable adapter."""
        settings = get_settings()
        raw_target = payload.identifier or ""
        mobile, email = _resolve_identifier(raw_target)
        rate_key = mobile or email or raw_target.lower()

        rate_limiter.assert_allowed("otp_req_ip", client_ip)
        rate_limiter.assert_allowed("otp_req_id", rate_key)
        rate_limiter.record_attempt("otp_req_ip", client_ip)
        rate_limiter.record_attempt("otp_req_id", rate_key)

        generic_msg = (
            "If an account matches those details, a 6-digit password reset OTP has been sent. "
            f"It is valid for {settings.OTP_EXPIRY_MINUTES} minutes."
        )

        row = None
        with get_db() as conn:
            if mobile:
                row = conn.execute(
                    "SELECT * FROM users WHERE mobile_number = ?",
                    (mobile,),
                ).fetchone()
            elif email:
                row = conn.execute(
                    "SELECT * FROM users WHERE email = ?",
                    (email,),
                ).fetchone()

            if row is None or not bool(row["is_active"]):
                return {"sent": True, "message": generic_msg}, {}

            otp = generate_numeric_otp(6)
            otp_digest = hash_otp(otp)
            expires_dt = datetime.now(timezone.utc) + timedelta(minutes=settings.OTP_EXPIRY_MINUTES)
            expires_iso = expires_dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
            now = utc_now_iso()

            conn.execute(
                """
                UPDATE users
                SET reset_token_hash = ?, reset_token_expires_at = ?, reset_attempts = 0, updated_at = ?
                WHERE id = ?
                """,
                (otp_digest, expires_iso, now, row["id"]),
            )

        delivery = dispatch_reset_otp(
            mobile_number=row["mobile_number"],
            email=row["email"],
            otp=otp,
            full_name=row["full_name"],
            prefer_email=bool(email and not mobile),
        )

        extra_meta: dict[str, Any] = {}
        if not settings.IS_PRODUCTION:
            extra_meta["devMockOtp"] = otp

        return {
            "sent": True,
            "message": generic_msg,
            "deliveryChannel": delivery.channel,
            "deliveryStatus": delivery.status,
            "expiresInMinutes": settings.OTP_EXPIRY_MINUTES,
        }, extra_meta

    @staticmethod
    def reset_password(payload: ResetPasswordRequest, client_ip: str = "unknown") -> dict[str, Any]:
        """Verify 6-digit OTP, enforce expiry & max attempts, reset password, and revoke prior tokens."""
        settings = get_settings()
        raw_target = payload.identifier or ""
        mobile, email = _resolve_identifier(raw_target)
        rate_key = mobile or email or raw_target.lower()

        rate_limiter.assert_allowed("otp_reset_ip", client_ip)
        rate_limiter.record_attempt("otp_reset_ip", client_ip)

        with get_db() as conn:
            row = None
            if mobile:
                row = conn.execute("SELECT * FROM users WHERE mobile_number = ?", (mobile,)).fetchone()
            elif email:
                row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

            if row is None or not row["reset_token_hash"] or not row["reset_token_expires_at"]:
                raise ApiError(
                    400,
                    "INVALID_OR_EXPIRED_OTP",
                    "The OTP is invalid or has expired. Please request a new OTP.",
                )

            attempts = int(row["reset_attempts"] or 0)
            if attempts >= settings.OTP_MAX_ATTEMPTS:
                raise ApiError(
                    429,
                    "OTP_MAX_ATTEMPTS",
                    "Maximum wrong OTP attempts reached. Please request a new OTP.",
                )

            if row["reset_token_expires_at"] <= utc_now_iso():
                raise ApiError(
                    400,
                    "INVALID_OR_EXPIRED_OTP",
                    "This OTP has expired. Please request a new 6-digit OTP.",
                )

            if not verify_otp_hash(payload.otp, row["reset_token_hash"]):
                new_attempts = attempts + 1
                conn.execute(
                    "UPDATE users SET reset_attempts = ?, updated_at = ? WHERE id = ?",
                    (new_attempts, utc_now_iso(), row["id"]),
                )
                if new_attempts >= settings.OTP_MAX_ATTEMPTS:
                    raise ApiError(
                        429,
                        "OTP_MAX_ATTEMPTS",
                        "Maximum wrong OTP attempts reached. Please request a new OTP.",
                    )
                remaining = settings.OTP_MAX_ATTEMPTS - new_attempts
                raise ApiError(
                    400,
                    "INVALID_OTP",
                    f"Incorrect OTP. You have {remaining} attempt(s) remaining.",
                    {"otp": "Incorrect 6-digit OTP"},
                )

            new_hash = hash_password(payload.newPassword)
            now = utc_now_iso()
            conn.execute(
                """
                UPDATE users
                SET password_hash = ?,
                    reset_token_hash = NULL,
                    reset_token_expires_at = NULL,
                    reset_attempts = 0,
                    token_version = token_version + 1,
                    updated_at = ?
                WHERE id = ?
                """,
                (new_hash, now, row["id"]),
            )

        rate_limiter.clear("login_id", rate_key)
        return {
            "reset": True,
            "message": "Your password has been updated. Please sign in with your new password.",
        }

    @staticmethod
    def admin_list_users(
        *,
        role: str | None = None,
        village: str | None = None,
        is_active: bool | None = None,
        search: str | None = None,
    ) -> list[dict[str, Any]]:
        clauses: list[str] = []
        params: list[Any] = []
        if role:
            clauses.append("role = ?")
            params.append(role)
        if village:
            clauses.append("LOWER(village_or_location) LIKE ?")
            params.append(f"%{village.strip().lower()}%")
        if is_active is not None:
            clauses.append("is_active = ?")
            params.append(1 if is_active else 0)
        if search:
            term = f"%{search.strip().lower()}%"
            clauses.append("(LOWER(full_name) LIKE ? OR mobile_number LIKE ? OR LOWER(COALESCE(email, '')) LIKE ?)")
            params.extend([term, term, term])

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        with get_db() as conn:
            rows = conn.execute(
                f"SELECT * FROM users {where_sql} ORDER BY created_at DESC",
                params,
            ).fetchall()
        return [user_row_to_dto(r) for r in rows]

    @staticmethod
    def admin_update_user(target_user_id: str, payload: AdminUpdateUserRequest) -> dict[str, Any]:
        fields = payload.model_fields_set
        with get_db() as conn:
            target = conn.execute("SELECT * FROM users WHERE id = ?", (target_user_id,)).fetchone()
            if target is None:
                raise ApiError(404, "USER_NOT_FOUND", "Target user was not found.")

            updates: list[str] = []
            params: list[Any] = []

            if "role" in fields and payload.role is not None:
                updates.append("role = ?")
                params.append(payload.role.value)
            if "isActive" in fields and payload.isActive is not None:
                updates.append("is_active = ?")
                params.append(1 if payload.isActive else 0)
                if not payload.isActive:
                    updates.append("token_version = token_version + 1")
            if "villageOrLocation" in fields and payload.villageOrLocation is not None:
                updates.append("village_or_location = ?")
                params.append(payload.villageOrLocation)
            if "assignedAshaId" in fields:
                if payload.assignedAshaId is not None:
                    asha_row = conn.execute(
                        "SELECT id, role, is_active FROM users WHERE id = ?",
                        (payload.assignedAshaId,),
                    ).fetchone()
                    if asha_row is None or asha_row["role"] != UserRole.ASHA.value or not bool(asha_row["is_active"]):
                        raise ApiError(
                            400,
                            "INVALID_ASHA_ASSIGNMENT",
                            "Assigned ASHA worker must be an active user with the ASHA role.",
                            {"assignedAshaId": "Invalid or inactive ASHA worker ID"},
                        )
                updates.append("assigned_asha_id = ?")
                params.append(payload.assignedAshaId)

            if updates:
                updates.append("updated_at = ?")
                params.append(utc_now_iso())
                params.append(target_user_id)
                conn.execute(f"UPDATE users SET {', '.join(updates)} WHERE id = ?", params)
                target = conn.execute("SELECT * FROM users WHERE id = ?", (target_user_id,)).fetchone()

        return user_row_to_dto(target)
