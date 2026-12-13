"""Authentication service & DTO helpers (standalone DB + optional Phase 5 upstream adapter)."""

from __future__ import annotations

from datetime import datetime, timedelta
import secrets
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApiError
from app.core.security import create_access_token, hash_password, verify_password
from app.database.base import utc_now
from app.models.user import User, UserRole
from app.schemas.auth import (
    AdminUserUpdateRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    normalize_email,
    normalize_mobile,
)

# Ephemeral non-production OTP store for local password-reset flows when :8010 is inactive
_LOCAL_RESET_OTPS: dict[str, tuple[str, datetime]] = {}


def _iso(dt: datetime | None) -> str:
    if dt is None:
        return ""
    return dt.isoformat().replace("+00:00", "Z")


def user_to_dict(user: User) -> dict[str, Any]:
    return {
        "id": user.id,
        "fullName": user.full_name,
        "mobileNumber": user.mobile_number,
        "email": user.email,
        "role": user.role,
        "villageOrLocation": user.village_or_location,
        "assignedAshaId": user.assigned_asha_id,
        "isActive": user.is_active,
        "createdAt": _iso(user.created_at),
        "updatedAt": _iso(user.updated_at),
    }


def _resolve_identifier(raw: str) -> tuple[str | None, str | None]:
    trimmed = raw.strip()
    if "@" in trimmed:
        try:
            return None, normalize_email(trimmed)
        except ValueError:
            return None, None
    try:
        return normalize_mobile(trimmed), None
    except ValueError:
        return None, None


class AuthService:
    """Handles user registration and authentication locally when upstream auth service is not used."""

    @staticmethod
    def register_local(db: Session, payload: RegisterRequest) -> dict[str, Any]:
        if payload.password != payload.confirmPassword:
            raise ApiError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

        # Prevent unverified ADMIN/DOCTOR privilege escalation locally unless explicitly allowed
        if payload.role in {UserRole.ADMIN.value, UserRole.DOCTOR.value} and not payload.inviteCode:
            raise ApiError(
                403,
                "INVITE_CODE_REQUIRED",
                f"An invite/setup code is required to register as {payload.role}.",
            )

        existing_mobile = db.execute(
            select(User).where(User.mobile_number == payload.mobileNumber)
        ).scalar_one_or_none()
        if existing_mobile is not None:
            raise ApiError(409, "MOBILE_ALREADY_REGISTERED", "Mobile number is already registered.")

        if payload.email:
            existing_email = db.execute(
                select(User).where(User.email == payload.email)
            ).scalar_one_or_none()
            if existing_email is not None:
                raise ApiError(409, "EMAIL_ALREADY_REGISTERED", "Email address is already registered.")

        user = User(
            full_name=payload.fullName.strip(),
            mobile_number=payload.mobileNumber,
            email=payload.email,
            password_hash=hash_password(payload.password),
            role=payload.role,
            village_or_location=payload.villageOrLocation.strip(),
        )
        db.add(user)
        db.flush()

        ttl_hours = 24 * 30 if False else None
        token, expires_at = create_access_token(
            user_id=user.id,
            role=user.role,
            token_version=user.token_version,
            ttl_hours=ttl_hours,
        )
        return {"user": user_to_dict(user), "accessToken": token, "expiresAt": expires_at}

    @staticmethod
    def logout_local(db: Session, current_user: User) -> dict[str, Any]:
        current_user.token_version = int(current_user.token_version) + 1
        db.flush()
        return {"loggedOut": True}

    @staticmethod
    def forgot_password_local(db: Session, payload: ForgotPasswordRequest) -> dict[str, Any]:
        mobile, email = _resolve_identifier(payload.identifier)
        user: User | None = None
        if mobile:
            user = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
        elif email:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        resp: dict[str, Any] = {
            "accepted": True,
            "message": "If an account matches that identifier, password reset instructions have been issued.",
        }
        if user is not None and user.is_active:
            otp = str(secrets.randbelow(900000) + 100000)
            _LOCAL_RESET_OTPS[user.id] = (otp, utc_now() + timedelta(minutes=10))
            if not get_settings().is_production:
                resp["devMockOtp"] = otp
        return resp

    @staticmethod
    def reset_password_local(db: Session, payload: ResetPasswordRequest) -> dict[str, Any]:
        if payload.newPassword != payload.confirmPassword:
            raise ApiError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

        mobile, email = _resolve_identifier(payload.identifier)
        user: User | None = None
        if mobile:
            user = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
        elif email:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        entry = _LOCAL_RESET_OTPS.get(user.id) if user else None
        if user is None or entry is None or entry[0] != payload.otp.strip() or entry[1] < utc_now():
            raise ApiError(400, "INVALID_OR_EXPIRED_OTP", "Invalid or expired OTP.")

        user.password_hash = hash_password(payload.newPassword)
        user.token_version = int(user.token_version) + 1
        _LOCAL_RESET_OTPS.pop(user.id, None)
        db.flush()
        return {"reset": True}

    @staticmethod
    def list_admin_users(
        db: Session,
        current_user: User,
        *,
        role: str | None = None,
    ) -> list[dict[str, Any]]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can view all user accounts.")
        stmt = select(User)
        if role:
            stmt = stmt.where(User.role == role.strip().upper())
        rows = db.execute(stmt.order_by(User.created_at.desc())).scalars().all()
        return [user_to_dict(u) for u in rows]

    @staticmethod
    def update_admin_user(
        db: Session,
        target_user_id: str,
        current_user: User,
        payload: AdminUserUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can modify user accounts.")
        target = db.get(User, target_user_id)
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Target user was not found.")
        if target.id == current_user.id and payload.isActive is False:
            raise ApiError(400, "CANNOT_DEACTIVATE_SELF", "Administrators cannot deactivate their own account.")

        revoke_needed = False
        if payload.isActive is not None and payload.isActive != target.is_active:
            target.is_active = payload.isActive
            revoke_needed = True
        if payload.role is not None and payload.role != target.role:
            target.role = payload.role
            revoke_needed = True
        if payload.assignedAshaId is not None:
            target.assigned_asha_id = payload.assignedAshaId
        if revoke_needed:
            target.token_version = int(target.token_version) + 1
        db.flush()
        return user_to_dict(target)

    @staticmethod
    def list_staff_mothers(db: Session, current_user: User) -> list[dict[str, Any]]:
        if current_user.role not in {UserRole.ASHA.value, UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            raise ApiError(403, "FORBIDDEN", "Only staff can list mother accounts.")
        rows = (
            db.execute(
                select(User)
                .where(User.role == UserRole.MOTHER.value, User.is_active.is_(True))
                .order_by(User.full_name.asc())
            )
            .scalars()
            .all()
        )
        return [user_to_dict(u) for u in rows]

    @staticmethod
    def login_local(db: Session, payload: LoginRequest) -> dict[str, Any]:
        mobile, email = _resolve_identifier(payload.identifier)
        user: User | None = None
        if mobile:
            user = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
        elif email:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        if user is None or not verify_password(payload.password, user.password_hash):
            raise ApiError(401, "INVALID_CREDENTIALS", "Incorrect mobile/email or password.")

        if not user.is_active:
            raise ApiError(403, "ACCOUNT_DEACTIVATED", "Account is deactivated.")

        ttl_hours = 24 * 30 if payload.rememberMe else None
        token, expires_at = create_access_token(
            user_id=user.id,
            role=user.role,
            token_version=user.token_version,
            ttl_hours=ttl_hours,
        )
        return {"user": user_to_dict(user), "accessToken": token, "expiresAt": expires_at}

    @staticmethod
    def logout_local(db: Session, current_user: User) -> dict[str, Any]:
        current_user.token_version = int(current_user.token_version) + 1
        db.flush()
        return {"loggedOut": True}

    @staticmethod
    def forgot_password_local(db: Session, payload: ForgotPasswordRequest) -> dict[str, Any]:
        mobile, email = _resolve_identifier(payload.identifier)
        user: User | None = None
        if mobile:
            user = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
        elif email:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        resp: dict[str, Any] = {
            "accepted": True,
            "message": "If an account matches that identifier, password reset instructions have been issued.",
        }
        if user is not None and user.is_active:
            otp = str(secrets.randbelow(900000) + 100000)
            _LOCAL_RESET_OTPS[user.id] = (otp, utc_now() + timedelta(minutes=10))
            if not get_settings().is_production:
                resp["devMockOtp"] = otp
        return resp

    @staticmethod
    def reset_password_local(db: Session, payload: ResetPasswordRequest) -> dict[str, Any]:
        if payload.newPassword != payload.confirmPassword:
            raise ApiError(400, "PASSWORD_MISMATCH", "Passwords do not match.")

        mobile, email = _resolve_identifier(payload.identifier)
        user: User | None = None
        if mobile:
            user = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
        elif email:
            user = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

        entry = _LOCAL_RESET_OTPS.get(user.id) if user else None
        if user is None or entry is None or entry[0] != payload.otp.strip() or entry[1] < utc_now():
            raise ApiError(400, "INVALID_OR_EXPIRED_OTP", "Invalid or expired OTP.")

        user.password_hash = hash_password(payload.newPassword)
        user.token_version = int(user.token_version) + 1
        _LOCAL_RESET_OTPS.pop(user.id, None)
        db.flush()
        return {"reset": True}

    @staticmethod
    def list_admin_users(
        db: Session,
        current_user: User,
        *,
        role: str | None = None,
    ) -> list[dict[str, Any]]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can view all user accounts.")
        stmt = select(User)
        if role:
            stmt = stmt.where(User.role == role.strip().upper())
        rows = db.execute(stmt.order_by(User.created_at.desc())).scalars().all()
        return [user_to_dict(u) for u in rows]

    @staticmethod
    def update_admin_user(
        db: Session,
        target_user_id: str,
        current_user: User,
        payload: AdminUserUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can modify user accounts.")
        target = db.get(User, target_user_id)
        if target is None:
            raise ApiError(404, "USER_NOT_FOUND", "Target user was not found.")
        if target.id == current_user.id and payload.isActive is False:
            raise ApiError(400, "CANNOT_DEACTIVATE_SELF", "Administrators cannot deactivate their own account.")

        revoke_needed = False
        if payload.isActive is not None and payload.isActive != target.is_active:
            target.is_active = payload.isActive
            revoke_needed = True
        if payload.role is not None and payload.role != target.role:
            target.role = payload.role
            revoke_needed = True
        if payload.assignedAshaId is not None:
            target.assigned_asha_id = payload.assignedAshaId
        if revoke_needed:
            target.token_version = int(target.token_version) + 1
        db.flush()
        return user_to_dict(target)

    @staticmethod
    def list_staff_mothers(db: Session, current_user: User) -> list[dict[str, Any]]:
        if current_user.role not in {UserRole.ASHA.value, UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            raise ApiError(403, "FORBIDDEN", "Only staff can list mother accounts.")
        rows = (
            db.execute(
                select(User)
                .where(User.role == UserRole.MOTHER.value, User.is_active.is_(True))
                .order_by(User.full_name.asc())
            )
            .scalars()
            .all()
        )
        return [user_to_dict(u) for u in rows]
