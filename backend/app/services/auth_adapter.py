"""Adapter bridging maternal-child-healthcare Auth service (:8010) with PostgreSQL User sync."""

from __future__ import annotations

import logging
from typing import Any

import httpx
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApiError
from app.core.security import create_access_token
from app.models.user import User
from app.schemas.auth import (
    AdminUserUpdateRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.auth_service import AuthService, user_to_dict

logger = logging.getLogger("aanchal.auth_adapter")


def sync_user_shadow(db: Session, user_dto: dict[str, Any]) -> User:
    """Upsert an authoritative User shadow row in PostgreSQL for FK integrity."""
    uid = str(user_dto["id"])
    mobile = str(user_dto["mobileNumber"])
    email = user_dto.get("email")

    existing = db.get(User, uid)
    if existing is None:
        existing = db.execute(select(User).where(User.mobile_number == mobile)).scalar_one_or_none()
    if existing is None and email:
        existing = db.execute(select(User).where(User.email == email)).scalar_one_or_none()

    if existing is None:
        existing = User(
            id=uid,
            full_name=str(user_dto.get("fullName") or "User"),
            mobile_number=mobile,
            email=email,
            password_hash="external-auth-managed",
            role=str(user_dto["role"]).upper(),
            village_or_location=str(user_dto.get("villageOrLocation") or "Unknown"),
            assigned_asha_id=user_dto.get("assignedAshaId"),
            is_active=bool(user_dto.get("isActive", True)),
            token_version=1,
        )
        db.add(existing)
    else:
        existing.full_name = str(user_dto.get("fullName") or existing.full_name)
        existing.mobile_number = mobile or existing.mobile_number
        if email and not db.execute(select(User).where(User.email == email, User.id != existing.id)).scalar_one_or_none():
            existing.email = email
        existing.role = str(user_dto.get("role") or existing.role).upper()
        existing.village_or_location = str(
            user_dto.get("villageOrLocation") or existing.village_or_location
        )
        if user_dto.get("assignedAshaId") is not None:
            existing.assigned_asha_id = user_dto.get("assignedAshaId")
        existing.is_active = bool(user_dto.get("isActive", True))
    db.flush()
    return existing


def _align_shadow_auth_response(db: Session, data: dict[str, Any]) -> dict[str, Any]:
    if not data.get("user"):
        return data
    upstream_id = str(data["user"]["id"])
    shadow = sync_user_shadow(db, data["user"])
    if shadow.id != upstream_id:
        token, expires_at = create_access_token(
            user_id=shadow.id,
            role=shadow.role,
            token_version=shadow.token_version,
        )
        data = {
            **data,
            "user": user_to_dict(shadow),
            "accessToken": token,
            "expiresAt": expires_at,
        }
    return data


class AuthAdapter:
    """Delegates auth to maternal-child-healthcare when configured, with clean local fallback."""

    @staticmethod
    async def register(db: Session, payload: RegisterRequest) -> dict[str, Any]:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if not base:
            return AuthService.register_local(db, payload)

        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(
                    f"{base}/api/auth/register",
                    json=payload.model_dump(),
                )
            body = resp.json()
            if resp.status_code >= 400 or body.get("success") is False:
                err = body.get("error") or {}
                raise ApiError(
                    resp.status_code,
                    err.get("code", "AUTH_SERVICE_ERROR"),
                    err.get("message", "Registration failed."),
                    err.get("details"),
                )
            data = body.get("data") or {}
            return _align_shadow_auth_response(db, data)
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Upstream auth register unavailable (%s).", type(exc).__name__)
            if settings.is_production:
                raise ApiError(503, "AUTH_SERVICE_UNAVAILABLE", "Authentication service is unavailable.") from exc
            return AuthService.register_local(db, payload)

    @staticmethod
    async def login(db: Session, payload: LoginRequest) -> dict[str, Any]:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if not base:
            return AuthService.login_local(db, payload)

        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(
                    f"{base}/api/auth/login",
                    json=payload.model_dump(),
                )
            body = resp.json()
            if resp.status_code >= 400 or body.get("success") is False:
                err = body.get("error") or {}
                raise ApiError(
                    resp.status_code,
                    err.get("code", "AUTH_SERVICE_ERROR"),
                    err.get("message", "Authentication failed."),
                    err.get("details"),
                )
            data = body.get("data") or {}
            return _align_shadow_auth_response(db, data)
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Upstream auth login unavailable (%s).", type(exc).__name__)
            if settings.is_production:
                raise ApiError(503, "AUTH_SERVICE_UNAVAILABLE", "Authentication service is unavailable.") from exc
            return AuthService.login_local(db, payload)

    @staticmethod
    async def fetch_upstream_me(db: Session, bearer_token: str) -> User | None:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if not base:
            return None
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.get(
                    f"{base}/api/auth/me",
                    headers={"Authorization": f"Bearer {bearer_token}"},
                )
            if resp.status_code != 200:
                return None
            body = resp.json()
            user_dto = (body.get("data") or {}).get("user")
            if not user_dto:
                return None
            return sync_user_shadow(db, user_dto)
        except Exception:
            return None

    @staticmethod
    async def logout(db: Session, current_user: User, bearer_token: str | None) -> dict[str, Any]:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if base and bearer_token:
            try:
                async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                    await client.post(
                        f"{base}/api/auth/logout",
                        headers={"Authorization": f"Bearer {bearer_token}"},
                    )
            except Exception as exc:
                logger.warning("Upstream auth logout skipped (%s).", type(exc).__name__)
        return AuthService.logout_local(db, current_user)

    @staticmethod
    async def forgot_password(db: Session, payload: ForgotPasswordRequest) -> dict[str, Any]:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if not base:
            return AuthService.forgot_password_local(db, payload)
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(f"{base}/api/auth/forgot-password", json=payload.model_dump())
            body = resp.json()
            if resp.status_code >= 400 or body.get("success") is False:
                err = body.get("error") or {}
                raise ApiError(
                    resp.status_code,
                    err.get("code", "AUTH_SERVICE_ERROR"),
                    err.get("message", "Password reset request failed."),
                )
            return body.get("data") or {}
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Upstream forgot-password unavailable (%s).", type(exc).__name__)
            if settings.is_production:
                raise ApiError(503, "AUTH_SERVICE_UNAVAILABLE", "Authentication service is unavailable.") from exc
            return AuthService.forgot_password_local(db, payload)

    @staticmethod
    async def reset_password(db: Session, payload: ResetPasswordRequest) -> dict[str, Any]:
        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        if not base:
            return AuthService.reset_password_local(db, payload)
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(f"{base}/api/auth/reset-password", json=payload.model_dump())
            body = resp.json()
            if resp.status_code >= 400 or body.get("success") is False:
                err = body.get("error") or {}
                raise ApiError(
                    resp.status_code,
                    err.get("code", "AUTH_SERVICE_ERROR"),
                    err.get("message", "Password reset failed."),
                )
            return body.get("data") or {}
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("Upstream reset-password unavailable (%s).", type(exc).__name__)
            if settings.is_production:
                raise ApiError(503, "AUTH_SERVICE_UNAVAILABLE", "Authentication service is unavailable.") from exc
            return AuthService.reset_password_local(db, payload)

    @staticmethod
    def list_admin_users(db: Session, current_user: User, *, role: str | None = None) -> list[dict[str, Any]]:
        return AuthService.list_admin_users(db, current_user, role=role)

    @staticmethod
    def update_admin_user(
        db: Session,
        target_user_id: str,
        current_user: User,
        payload: AdminUserUpdateRequest,
    ) -> dict[str, Any]:
        return AuthService.update_admin_user(db, target_user_id, current_user, payload)

    @staticmethod
    def list_staff_mothers(db: Session, current_user: User) -> list[dict[str, Any]]:
        return AuthService.list_staff_mothers(db, current_user)
