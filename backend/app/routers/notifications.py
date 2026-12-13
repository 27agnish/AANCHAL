"""Notifications router (/api/notifications*) backed by NotificationAdapter."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user, require_roles
from app.core.exceptions import ApiError, success_response
from app.database.session import get_db
from app.models.operations import DeliveryChannel, NotificationCategory, NotificationSource
from app.models.user import User, UserRole
from app.schemas.operations import NotificationCreateRequest
from app.services.notification_adapter import NotificationAdapter

router = APIRouter(prefix="/api/notifications", tags=["Notifications"])


@router.get("")
def list_notifications(
    unreadOnly: bool = Query(default=False),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    data = NotificationAdapter.list_for_user(
        db,
        current_user.id,
        unread_only=unreadOnly,
        limit=limit,
    )
    return success_response(data)


@router.post("", status_code=201)
async def create_notification(
    payload: NotificationCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    source = (
        NotificationSource.DOCTOR
        if current_user.role == UserRole.DOCTOR.value
        else NotificationSource.ASHA
        if current_user.role == UserRole.ASHA.value
        else NotificationSource.SYSTEM
    )
    notif = await NotificationAdapter.create_notification(
        db,
        recipient_id=payload.recipientId,
        sender_id=current_user.id,
        title=payload.title,
        message=payload.message,
        category=NotificationCategory(payload.category),
        source=source,
        channel=DeliveryChannel(payload.deliveryChannel),
        scheduled_for=payload.scheduledFor,
        dedupe_key=payload.dedupeKey,
        forward_bearer_token=extract_bearer_or_cookie_token(request),
    )
    if notif is None:
        raise ApiError(404, "RECIPIENT_NOT_FOUND", "Active notification recipient was not found.")
    return success_response({"notification": notif}, status_code=201)


@router.patch("/read-all")
def mark_all_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    data = NotificationAdapter.mark_all_read(db, current_user.id)
    return success_response(data)


@router.patch("/{notification_id}/read")
def mark_one_read(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    notif = NotificationAdapter.mark_read(db, notification_id, current_user.id)
    return success_response({"notification": notif})


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    result = NotificationAdapter.delete_notification(db, notification_id, current_user)
    return success_response(result)
