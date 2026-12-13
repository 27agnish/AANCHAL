"""FastAPI authentication and backend-enforced RBAC dependencies."""

from __future__ import annotations

from collections.abc import Callable, Iterable

from fastapi import Depends, Request
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApiError
from app.core.security import decode_access_token
from app.database.session import get_db
from app.models.user import User, UserRole


def extract_bearer_or_cookie_token(request: Request) -> str | None:
    """Extract JWT from Authorization Bearer header or HttpOnly auth cookie."""
    auth_header = request.headers.get("Authorization", "")
    if auth_header.lower().startswith("bearer "):
        token = auth_header[7:].strip()
        if token:
            return token
    cookie_token = request.cookies.get(get_settings().auth_cookie_name)
    if cookie_token:
        return cookie_token.strip()
    return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db),
) -> User:
    """
    Verify JWT signature/expiry and reload the authoritative User row from DB.
    Never trusts role claims sent by frontend headers or request bodies.
    """
    token = extract_bearer_or_cookie_token(request)
    if not token:
        raise ApiError(401, "UNAUTHENTICATED", "Authentication credentials are required.")

    claims = decode_access_token(token)
    if not claims or not claims.get("sub"):
        raise ApiError(401, "INVALID_SESSION", "Invalid or expired authentication token.")

    user = db.get(User, str(claims["sub"]))
    if user is None:
        raise ApiError(401, "INVALID_SESSION", "User account no longer exists.")

    if not user.is_active:
        raise ApiError(
            403,
            "ACCOUNT_DEACTIVATED",
            "Your account has been deactivated. Contact your administrator.",
        )

    if int(user.token_version) != int(claims.get("ver", -1)):
        raise ApiError(401, "SESSION_REVOKED", "Your session has been revoked. Please sign in again.")

    return user


def require_roles(allowed_roles: Iterable[UserRole | str]) -> Callable[..., User]:
    """Enforce backend RBAC against the DB-verified User.role."""
    normalized = {r.value if isinstance(r, UserRole) else str(r).upper() for r in allowed_roles}

    def _guard(current_user: User = Depends(get_current_user)) -> User:
        if current_user.role not in normalized:
            raise ApiError(
                403,
                "FORBIDDEN",
                "You do not have permission to perform this action.",
                {"requiredRoles": sorted(normalized), "currentRole": current_user.role},
            )
        return current_user

    return _guard
