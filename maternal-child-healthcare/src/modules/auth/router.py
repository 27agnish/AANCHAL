"""FastAPI router for /api/auth/* endpoints."""

from __future__ import annotations

from typing import Any

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse

from src.shared.config import get_settings
from src.shared.responses import success_response

from .dependencies import require_role, verify_auth
from .models import (
    AdminUpdateUserRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    UpdateProfileRequest,
    UserRole,
)
from .service import AuthService

router = APIRouter(prefix="/api/auth", tags=["Authentication & RBAC"])


def _get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("X-Forwarded-For")
    if forwarded:
        return forwarded.split(",")[0].strip()
    return request.client.host if request.client else "unknown"


def _set_auth_cookie(response: JSONResponse, token: str, max_age: int) -> None:
    settings = get_settings()
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value=token,
        max_age=max_age,
        httponly=True,
        samesite="lax",
        secure=settings.IS_PRODUCTION,
        path="/",
    )


@router.post("/register")
def register_user(payload: RegisterRequest) -> JSONResponse:
    data, token, max_age = AuthService.register(payload)
    response = success_response(data, status_code=201)
    _set_auth_cookie(response, token, max_age)
    return response


@router.post("/login")
def login_user(payload: LoginRequest, request: Request) -> JSONResponse:
    data, token, max_age = AuthService.login(payload, client_ip=_get_client_ip(request))
    response = success_response(data, status_code=200)
    _set_auth_cookie(response, token, max_age)
    return response


@router.get("/me")
def get_current_user(current_user: dict[str, Any] = Depends(verify_auth)) -> JSONResponse:
    return success_response({"user": current_user})


@router.patch("/me")
def update_current_profile(
    payload: UpdateProfileRequest,
    current_user: dict[str, Any] = Depends(verify_auth),
) -> JSONResponse:
    updated = AuthService.update_own_profile(current_user["id"], payload)
    return success_response({"user": updated})


@router.post("/logout")
def logout_user() -> JSONResponse:
    settings = get_settings()
    response = success_response({"loggedOut": True})
    response.set_cookie(
        key=settings.AUTH_COOKIE_NAME,
        value="",
        max_age=0,
        httponly=True,
        samesite="lax",
        secure=settings.IS_PRODUCTION,
        path="/",
    )
    return response


@router.post("/forgot-password")
def forgot_password(payload: ForgotPasswordRequest, request: Request) -> JSONResponse:
    data, extra_meta = AuthService.forgot_password(payload, client_ip=_get_client_ip(request))
    return success_response(data, extra_meta=extra_meta)


@router.post("/reset-password")
def reset_password(payload: ResetPasswordRequest, request: Request) -> JSONResponse:
    data = AuthService.reset_password(payload, client_ip=_get_client_ip(request))
    return success_response(data)


@router.get("/admin/users")
def admin_list_users(
    role: UserRole | None = Query(default=None),
    village: str | None = Query(default=None),
    isActive: bool | None = Query(default=None),
    search: str | None = Query(default=None),
    _admin: dict[str, Any] = Depends(require_role([UserRole.ADMIN])),
) -> JSONResponse:
    users = AuthService.admin_list_users(
        role=role.value if role else None,
        village=village,
        is_active=isActive,
        search=search,
    )
    return success_response({"users": users, "total": len(users)})


@router.patch("/admin/users/{user_id}")
def admin_update_user(
    user_id: str,
    payload: AdminUpdateUserRequest,
    _admin: dict[str, Any] = Depends(require_role([UserRole.ADMIN])),
) -> JSONResponse:
    updated = AuthService.admin_update_user(user_id, payload)
    return success_response({"user": updated})


@router.get("/staff/mothers")
def staff_list_mothers(
    village: str | None = Query(default=None),
    current_user: dict[str, Any] = Depends(
        require_role([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
) -> JSONResponse:
    """List active mothers for authorized ASHA/Doctor/Admin reminder targeting."""
    effective_village = village
    if current_user["role"] == UserRole.ASHA.value and not effective_village:
        effective_village = current_user["villageOrLocation"]
    users = AuthService.admin_list_users(
        role=UserRole.MOTHER.value,
        village=effective_village,
        is_active=True,
    )
    if current_user["role"] == UserRole.ASHA.value:
        # Include mothers assigned directly to this ASHA OR in their village
        all_active_mothers = AuthService.admin_list_users(
            role=UserRole.MOTHER.value,
            is_active=True,
        )
        users = [
            m
            for m in all_active_mothers
            if m.get("assignedAshaId") == current_user["id"]
            or m["villageOrLocation"].lower() == current_user["villageOrLocation"].lower()
        ]
    return success_response({"users": users, "total": len(users)})
