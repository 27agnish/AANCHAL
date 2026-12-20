"""Authentication router (/api/auth/register, /api/auth/login, /api/auth/me) using AuthAdapter."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user, require_roles
from app.core.exceptions import ApiError, success_response
from app.core.i18n import resolve_request_lang, translate
from app.core.rate_limiter import rate_limiter, resolve_client_ip
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.auth import (
    AdminUserUpdateRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
)
from app.services.auth_adapter import AuthAdapter
from app.services.auth_service import user_to_dict

router = APIRouter(prefix="/api/auth", tags=["Authentication"])


@router.post("/register", status_code=201)
async def register(
    payload: RegisterRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    rate_limiter.check_and_record("auth_register", resolve_client_ip(request), limit=20, window_seconds=300)
    lang = resolve_request_lang(request)
    data = await AuthAdapter.register(db, payload)
    return success_response(
        data,
        status_code=201,
        extra_meta={"languageCode": lang, "localizedMessage": translate("AUTH_REGISTERED", lang)},
    )


@router.post("/login")
async def login(
    payload: LoginRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    ip = resolve_client_ip(request)
    rate_limiter.check_and_record("auth_login_ip", ip, limit=25, window_seconds=300)
    rate_limiter.check_and_record("auth_login_id", payload.identifier, limit=15, window_seconds=300)
    lang = resolve_request_lang(request)
    data = await AuthAdapter.login(db, payload)
    return success_response(
        data,
        extra_meta={"languageCode": lang, "localizedMessage": translate("AUTH_LOGGED_IN", lang)},
    )


@router.get("/me")
async def get_me(
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    token = extract_bearer_or_cookie_token(request)
    if not token:
        raise ApiError(401, "UNAUTHENTICATED", "Authentication credentials are required.")

    claims = decode_access_token(token)
    user: User | None = None
    if claims and claims.get("sub"):
        user = db.get(User, str(claims["sub"]))
        if user is not None:
            if not user.is_active:
                raise ApiError(403, "ACCOUNT_DEACTIVATED", "Account is deactivated.")
            if int(user.token_version) != int(claims.get("ver", -1)):
                raise ApiError(401, "SESSION_REVOKED", "Session has been revoked.")

    if user is None:
        # Allow upstream auth-service tokens to hydrate local PostgreSQL shadow user on first sight
        user = await AuthAdapter.fetch_upstream_me(db, token)
    if user is None:
        raise ApiError(401, "INVALID_SESSION", "Invalid or expired authentication token.")

    return success_response({"user": user_to_dict(user)})


@router.post("/logout")
async def logout(
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    token = extract_bearer_or_cookie_token(request)
    data = await AuthAdapter.logout(db, current_user, token)
    return success_response(data)


@router.post("/forgot-password")
async def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    rate_limiter.check_and_record("auth_forgot", resolve_client_ip(request), limit=10, window_seconds=300)
    data = await AuthAdapter.forgot_password(db, payload)
    return success_response(data)


@router.post("/reset-password")
async def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> JSONResponse:
    rate_limiter.check_and_record("auth_reset", resolve_client_ip(request), limit=10, window_seconds=300)
    data = await AuthAdapter.reset_password(db, payload)
    return success_response(data)


@router.get("/admin/users")
def list_admin_users(
    role: str | None = Query(default=None),
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    users = AuthAdapter.list_admin_users(db, current_user, role=role)
    return success_response({"users": users, "total": len(users)})


@router.patch("/admin/users/{user_id}")
def update_admin_user(
    user_id: str,
    payload: AdminUserUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    user = AuthAdapter.update_admin_user(db, user_id, current_user, payload)
    return success_response({"user": user})


@router.get("/staff/mothers")
def list_staff_mothers(
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    mothers = AuthAdapter.list_staff_mothers(db, current_user)
    return success_response({"mothers": mothers, "total": len(mothers)})
