"""FastAPI router for /api/notifications/* endpoints."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse

from src.modules.auth.dependencies import require_role, verify_auth
from src.modules.auth.models import UserRole
from src.shared.responses import success_response

from .models import CreateNotificationInput, MarkAllReadRequest, NotificationCategory
from .service import NotificationService

router = APIRouter(prefix="/api/notifications", tags=["Smart Notifications"])


@router.get("")
def list_notifications(
    category: NotificationCategory | None = Query(default=None),
    status: Literal["all", "unread", "read"] = Query(default="all"),
    timeline: Literal["all", "upcoming", "history"] = Query(default="all"),
    scope: Literal["inbox", "all"] = Query(default="inbox"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: dict[str, Any] = Depends(verify_auth),
) -> JSONResponse:
    data = NotificationService.list_notifications(
        user_id=current_user["id"],
        is_admin=(current_user["role"] == UserRole.ADMIN.value),
        scope=scope,
        category=category,
        status=status,
        timeline=timeline,
        page=page,
        limit=limit,
    )
    return success_response(data)


@router.post("")
def create_notification(
    payload: CreateNotificationInput,
    current_user: dict[str, Any] = Depends(
        require_role([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
) -> JSONResponse:
    result = NotificationService.create_from_api(
        current_user=current_user,
        payload=payload,
    )
    status_code = 200 if result.get("deduplicated") else 201
    return success_response(result, status_code=status_code)


@router.patch("/read-all")
def mark_all_notifications_read(
    payload: MarkAllReadRequest | None = None,
    current_user: dict[str, Any] = Depends(verify_auth),
) -> JSONResponse:
    category = payload.category if payload else None
    result = NotificationService.mark_all_as_read(current_user["id"], category=category)
    return success_response(result)


@router.patch("/{notification_id}/read")
def mark_notification_read(
    notification_id: str,
    current_user: dict[str, Any] = Depends(verify_auth),
) -> JSONResponse:
    updated = NotificationService.mark_as_read(notification_id, current_user["id"])
    return success_response({"notification": updated})


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: str,
    current_user: dict[str, Any] = Depends(verify_auth),
) -> JSONResponse:
    result = NotificationService.delete_notification(notification_id, current_user["id"])
    return success_response(result)


@router.get("/admin/delivery-logs")
def admin_delivery_logs(
    limit: int = Query(default=50, ge=1, le=200),
    _admin: dict[str, Any] = Depends(require_role([UserRole.ADMIN])),
) -> JSONResponse:
    logs = NotificationService.get_delivery_logs(limit=limit)
    return success_response({"logs": logs, "total": len(logs)})
