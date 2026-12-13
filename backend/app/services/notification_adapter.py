"""Notification service & optional maternal-child-healthcare (:8010) adapter."""

from __future__ import annotations

import logging
from datetime import datetime
from typing import Any

import httpx
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.exceptions import ApiError
from app.database.base import utc_now
from app.models.operations import (
    DeliveryChannel,
    DeliveryStatus,
    Notification,
    NotificationCategory,
    NotificationSource,
)
from app.models.user import User, UserRole

logger = logging.getLogger("aanchal.notifications")


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def notification_to_dict(n: Notification) -> dict[str, Any]:
    return {
        "id": n.id,
        "recipientId": n.recipient_id,
        "senderId": n.sender_id,
        "title": n.title,
        "message": n.message,
        "category": n.category,
        "source": n.source,
        "isRead": n.is_read,
        "readAt": _iso(n.read_at),
        "scheduledFor": _iso(n.scheduled_for),
        "deliveryChannel": n.delivery_channel,
        "deliveryStatus": n.delivery_status,
        "deliveryProviderMeta": n.delivery_provider_meta,
        "dedupeKey": n.dedupe_key,
        "createdAt": _iso(n.created_at) or "",
        "updatedAt": _iso(n.updated_at) or "",
    }


class NotificationAdapter:
    """Stores in-app notifications in PostgreSQL and optionally forwards to :8010."""

    @staticmethod
    async def create_notification(
        db: Session,
        *,
        recipient_id: str,
        sender_id: str | None,
        title: str,
        message: str,
        category: NotificationCategory | str,
        source: NotificationSource | str = NotificationSource.SYSTEM,
        channel: DeliveryChannel | str = DeliveryChannel.IN_APP,
        scheduled_for: datetime | None = None,
        dedupe_key: str | None = None,
        forward_bearer_token: str | None = None,
    ) -> dict[str, Any] | None:
        recipient = db.get(User, recipient_id)
        if recipient is None or not recipient.is_active:
            return None

        cat_val = category.value if isinstance(category, NotificationCategory) else str(category)
        src_val = source.value if isinstance(source, NotificationSource) else str(source)
        chn_val = channel.value if isinstance(channel, DeliveryChannel) else str(channel)

        if dedupe_key:
            existing = db.execute(
                select(Notification).where(
                    Notification.recipient_id == recipient_id,
                    Notification.dedupe_key == dedupe_key,
                )
            ).scalar_one_or_none()
            if existing is not None:
                return notification_to_dict(existing)

        delivery_status = DeliveryStatus.DELIVERED.value
        meta: dict[str, Any] = {"provider": "AanchalPostgreSQLStore", "upstreamSynced": False}

        settings = get_settings()
        base = settings.auth_service_url.strip().rstrip("/")
        sender = db.get(User, sender_id) if sender_id else None
        can_forward_upstream = sender is not None and sender.role in {
            UserRole.ASHA.value,
            UserRole.DOCTOR.value,
            UserRole.ADMIN.value,
        }
        if base and forward_bearer_token and can_forward_upstream:
            try:
                async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                    resp = await client.post(
                        f"{base}/api/notifications",
                        headers={"Authorization": f"Bearer {forward_bearer_token}"},
                        json={
                            "recipientId": recipient_id,
                            "title": title[:140],
                            "message": message[:1000],
                            "category": cat_val,
                            "channel": chn_val,
                            "scheduledFor": _iso(scheduled_for),
                            "dedupeKey": dedupe_key,
                        },
                    )
                    if resp.status_code in (200, 201):
                        upstream_notif = (resp.json().get("data") or {}).get("notification") or {}
                        delivery_status = upstream_notif.get("deliveryStatus", delivery_status)
                        meta = {"provider": "UpstreamNotificationService", "upstreamSynced": True}
            except Exception as exc:
                logger.warning("Upstream notification forward failed (%s); stored locally.", type(exc).__name__)
        elif base and forward_bearer_token and not can_forward_upstream:
            meta["upstreamSkippedReason"] = "staff_only_upstream"

        notif = Notification(
            recipient_id=recipient_id,
            sender_id=sender_id,
            title=title[:140],
            message=message[:1000],
            category=cat_val,
            source=src_val,
            scheduled_for=scheduled_for,
            delivery_channel=chn_val,
            delivery_status=delivery_status,
            delivery_provider_meta=meta,
            dedupe_key=dedupe_key[:160] if dedupe_key else None,
        )
        db.add(notif)
        db.flush()
        return notification_to_dict(notif)

    @staticmethod
    def list_for_user(
        db: Session,
        user_id: str,
        *,
        unread_only: bool = False,
        limit: int = 20,
    ) -> dict[str, Any]:
        stmt = select(Notification).where(Notification.recipient_id == user_id)
        if unread_only:
            stmt = stmt.where(Notification.is_read.is_(False))
        rows = db.execute(stmt.order_by(Notification.created_at.desc()).limit(limit)).scalars().all()
        unread_count = int(
            db.execute(
                select(func.count()).where(
                    Notification.recipient_id == user_id,
                    Notification.is_read.is_(False),
                )
            ).scalar_one()
            or 0
        )
        return {
            "notifications": [notification_to_dict(n) for n in rows],
            "unreadCount": unread_count,
        }

    @staticmethod
    def mark_read(db: Session, notification_id: str, user_id: str) -> dict[str, Any]:
        notif = db.get(Notification, notification_id)
        if notif is None:
            raise ApiError(404, "NOTIFICATION_NOT_FOUND", "Notification was not found.")
        if notif.recipient_id != user_id:
            raise ApiError(403, "FORBIDDEN", "You can only update your own notifications.")
        if not notif.is_read:
            notif.is_read = True
            notif.read_at = utc_now()
            db.flush()
        return notification_to_dict(notif)

    @staticmethod
    def mark_all_read(db: Session, user_id: str) -> dict[str, int]:
        rows = (
            db.execute(
                select(Notification).where(
                    Notification.recipient_id == user_id,
                    Notification.is_read.is_(False),
                )
            )
            .scalars()
            .all()
        )
        now = utc_now()
        for n in rows:
            n.is_read = True
            n.read_at = now
        db.flush()
        return {"updatedCount": len(rows)}

    @staticmethod
    def delete_notification(db: Session, notification_id: str, current_user: User) -> dict[str, Any]:
        notif = db.get(Notification, notification_id)
        if notif is None:
            raise ApiError(404, "NOTIFICATION_NOT_FOUND", "Notification was not found.")
        if notif.recipient_id != current_user.id and current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "You can only delete your own notifications.")
        db.delete(notif)
        db.flush()
        return {"deleted": True, "id": notification_id}
