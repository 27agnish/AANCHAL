"""FastAPI authentication and RBAC dependencies for internal and teammate routes."""

from __future__ import annotations

from typing import Any, Callable, Iterable

from fastapi import Depends, Request

from src.shared.config import get_settings
from src.shared.database import get_db
from src.shared.responses import ApiError

from .jwt_service import decode_access_token
from .models import UserRole, user_row_to_dto


def _extract_token(request: Request) -> str | None:
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_name = get_settings().AUTH_COOKIE_NAME
    cookie_token = request.cookies.get(cookie_name)
    if cookie_token:
        return cookie_token.strip()
    return None


def verify_auth(request: Request) -> dict[str, Any]:
    """Validate active session token and re-fetch fresh role & active status from DB."""
    token = _extract_token(request)
    if not token:
        raise ApiError(
            401,
            "UNAUTHENTICATED",
            "Please sign in to continue.",
        )

    claims = decode_access_token(token)
    if not claims or not claims.get("sub"):
        raise ApiError(
            401,
            "INVALID_SESSION",
            "Your session has expired. Please sign in again.",
        )

    with get_db() as conn:
        row = conn.execute("SELECT * FROM users WHERE id = ?", (claims["sub"],)).fetchone()

    if row is None:
        raise ApiError(
            401,
            "INVALID_SESSION",
            "Your account session is no longer valid. Please sign in again.",
        )

    if not bool(row["is_active"]):
        raise ApiError(
            403,
            "ACCOUNT_DEACTIVATED",
            "Your account has been deactivated. Please contact your Block Health Administrator.",
        )

    if int(row["token_version"]) != int(claims.get("ver", -1)):
        raise ApiError(
            401,
            "SESSION_REVOKED",
            "Your session was signed out for security. Please sign in again.",
        )

    return user_row_to_dto(row)


def require_role(allowed_roles: Iterable[UserRole | str]) -> Callable[..., dict[str, Any]]:
    """FastAPI dependency factory enforcing that current user holds one of allowed_roles."""
    normalized = {r.value if isinstance(r, UserRole) else str(r).upper() for r in allowed_roles}

    def _guard(current_user: dict[str, Any] = Depends(verify_auth)) -> dict[str, Any]:
        if current_user["role"] not in normalized:
            raise ApiError(
                403,
                "FORBIDDEN",
                "You do not have permission to perform this action.",
                {"requiredRoles": sorted(normalized), "currentRole": current_user["role"]},
            )
        return current_user

    return _guard


# CamelCase aliases matching cross-team specification contracts
verifyAuth = verify_auth
requireRole = require_role
