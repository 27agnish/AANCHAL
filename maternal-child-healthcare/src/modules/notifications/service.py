"""NotificationService: role-scoped creation, deduplication, inbox filtering, and cross-module API."""

from __future__ import annotations

import json
import math
import uuid
from typing import Any

from src.modules.auth.models import UserRole
from src.shared.database import get_db, utc_now_iso
from src.shared.responses import ApiError

from .delivery import DeliveryDispatcher, DeliveryPayload
from .models import (
    ASHA_ALLOWED_CATEGORIES,
    DOCTOR_ALLOWED_CATEGORIES,
    BroadcastTarget,
    CreateNotificationInput,
    NotificationCategory,
    NotificationSource,
    notification_row_to_dto,
)


class NotificationService:
    """Clean service contract usable internally and by teammate modules (AI Engine & Routing)."""

    @staticmethod
    def create_notification(
        payload: CreateNotificationInput | dict[str, Any],
    ) -> dict[str, Any]:
        """Create an in-app (+ optional external channel) notification with idempotent dedupeKey."""
        data = (
            payload
            if isinstance(payload, CreateNotificationInput)
            else CreateNotificationInput.model_validate(payload)
        )
        if not data.recipientId:
            raise ApiError(
                400,
                "RECIPIENT_REQUIRED",
                "Please select a recipient for this notification.",
                {"recipientId": "recipientId is required"},
            )

        with get_db() as conn:
            recipient = conn.execute(
                "SELECT id, full_name, mobile_number, email, is_active FROM users WHERE id = ?",
                (data.recipientId,),
            ).fetchone()
            if recipient is None:
                raise ApiError(
                    404,
                    "RECIPIENT_NOT_FOUND",
                    "The selected recipient account does not exist.",
                    {"recipientId": "Recipient not found"},
                )
            if not bool(recipient["is_active"]):
                raise ApiError(
                    400,
                    "RECIPIENT_INACTIVE",
                    "Cannot send notifications to a deactivated user account.",
                    {"recipientId": "Recipient account is inactive"},
                )

            if data.dedupeKey:
                existing = conn.execute(
                    "SELECT * FROM notifications WHERE recipient_id = ? AND dedupe_key = ?",
                    (data.recipientId, data.dedupeKey),
                ).fetchone()
                if existing is not None:
                    return {
                        "notification": notification_row_to_dto(existing),
                        "deduplicated": True,
                    }

            notif_id = str(uuid.uuid4())
            now = utc_now_iso()
            delivery = DeliveryDispatcher.dispatch(
                DeliveryPayload(
                    notification_id=notif_id,
                    recipient_id=recipient["id"],
                    recipient_name=recipient["full_name"],
                    recipient_mobile=recipient["mobile_number"],
                    recipient_email=recipient["email"],
                    title=data.title,
                    message=data.message,
                    category=data.category.value,
                    channel=data.channel,
                    simulate_failure=data.simulateFailure,
                )
            )
            meta_json = json.dumps(
                {
                    "provider": delivery.provider,
                    "detail": delivery.detail,
                    **delivery.metadata,
                }
            )

            conn.execute(
                """
                INSERT INTO notifications (
                    id, recipient_id, sender_id, title, message, category, source,
                    is_read, read_at, scheduled_for, delivery_channel, delivery_status,
                    delivery_provider_meta, dedupe_key, created_at, updated_at
                ) VALUES (?, ?, ?, ?, ?, ?, ?, 0, NULL, ?, ?, ?, ?, ?, ?, ?)
                """,
                (
                    notif_id,
                    data.recipientId,
                    data.senderId,
                    data.title,
                    data.message,
                    data.category.value,
                    data.source.value,
                    data.scheduledFor,
                    data.channel.value,
                    delivery.status.value,
                    meta_json,
                    data.dedupeKey,
                    now,
                    now,
                ),
            )
            created = conn.execute(
                "SELECT * FROM notifications WHERE id = ?",
                (notif_id,),
            ).fetchone()

        return {
            "notification": notification_row_to_dto(created),
            "deduplicated": False,
        }

    @classmethod
    def create_bulk_notifications(
        cls,
        inputs: list[CreateNotificationInput | dict[str, Any]],
    ) -> dict[str, Any]:
        """Batch-create notifications and report created vs deduplicated counts."""
        created_count = 0
        deduplicated_count = 0
        notifications: list[dict[str, Any]] = []
        for item in inputs:
            result = cls.create_notification(item)
            notifications.append(result["notification"])
            if result["deduplicated"]:
                deduplicated_count += 1
            else:
                created_count += 1
        return {
            "createdCount": created_count,
            "deduplicatedCount": deduplicated_count,
            "notifications": notifications,
        }

    @classmethod
    def admin_broadcast(
        cls,
        *,
        sender_id: str,
        payload: CreateNotificationInput,
        target: BroadcastTarget,
    ) -> dict[str, Any]:
        """Resolve matching active recipients for an ADMIN broadcast and dispatch."""
        clauses = ["is_active = 1"]
        params: list[Any] = []
        if not target.allUsers:
            if target.role:
                clauses.append("role = ?")
                params.append(target.role.value)
            if target.villageOrLocation:
                clauses.append("LOWER(village_or_location) LIKE ?")
                params.append(f"%{target.villageOrLocation.lower()}%")

        where_sql = " AND ".join(clauses)
        with get_db() as conn:
            rows = conn.execute(
                f"SELECT id FROM users WHERE {where_sql}",
                params,
            ).fetchall()

        if not rows:
            return {
                "createdCount": 0,
                "deduplicatedCount": 0,
                "notifications": [],
                "broadcast": True,
            }

        inputs: list[CreateNotificationInput] = []
        for row in rows:
            per_user_dedupe = (
                f"{payload.dedupeKey}:{row['id']}" if payload.dedupeKey else None
            )
            inputs.append(
                CreateNotificationInput(
                    recipientId=row["id"],
                    senderId=sender_id,
                    title=payload.title,
                    message=payload.message,
                    category=payload.category,
                    source=NotificationSource.ADMIN,
                    scheduledFor=payload.scheduledFor,
                    channel=payload.channel,
                    dedupeKey=per_user_dedupe,
                    simulateFailure=payload.simulateFailure,
                )
            )
        result = cls.create_bulk_notifications(inputs)
        result["broadcast"] = True
        return result

    @classmethod
    def create_from_api(
        cls,
        *,
        current_user: dict[str, Any],
        payload: CreateNotificationInput,
    ) -> dict[str, Any]:
        """Enforce role-scoped targeting & category rules for POST /api/notifications."""
        role = UserRole(current_user["role"])

        if role == UserRole.MOTHER:
            raise ApiError(
                403,
                "FORBIDDEN",
                "Mothers cannot create notifications for other users.",
            )

        if role in (UserRole.ASHA, UserRole.DOCTOR) and payload.broadcastTarget is not None:
            raise ApiError(
                403,
                "FORBIDDEN",
                "Only Block Health Administrators can broadcast system-wide or village-wide announcements.",
            )

        if role == UserRole.ASHA:
            if payload.category not in ASHA_ALLOWED_CATEGORIES:
                raise ApiError(
                    403,
                    "FORBIDDEN_CATEGORY",
                    "ASHA workers can only send pregnancy, vaccination, maternal, medicine, or child growth reminders.",
                )
            if not payload.recipientId:
                raise ApiError(
                    400,
                    "RECIPIENT_REQUIRED",
                    "Please select a mother in your assigned village or caseload.",
                    {"recipientId": "recipientId is required"},
                )
            with get_db() as conn:
                target = conn.execute(
                    "SELECT id, role, village_or_location, assigned_asha_id, is_active FROM users WHERE id = ?",
                    (payload.recipientId,),
                ).fetchone()
            if target is None:
                raise ApiError(404, "RECIPIENT_NOT_FOUND", "Selected patient was not found.")
            if not bool(target["is_active"]):
                raise ApiError(400, "RECIPIENT_INACTIVE", "Selected patient account is deactivated.")
            same_village = (
                target["village_or_location"].strip().lower()
                == current_user["villageOrLocation"].strip().lower()
            )
            assigned_to_me = target["assigned_asha_id"] == current_user["id"]
            if target["role"] != UserRole.MOTHER.value or not (same_village or assigned_to_me):
                raise ApiError(
                    403,
                    "OUTSIDE_ASHA_CASELOAD",
                    "ASHA workers can only create reminders for mothers in their assigned village or caseload.",
                )
            scoped = payload.model_copy(
                update={"senderId": current_user["id"], "source": NotificationSource.ASHA}
            )
            return cls.create_notification(scoped)

        if role == UserRole.DOCTOR:
            if payload.category not in DOCTOR_ALLOWED_CATEGORIES:
                raise ApiError(
                    403,
                    "FORBIDDEN_CATEGORY",
                    "Doctors can send appointment, maternal checkup, pregnancy checkup, or medicine reminders.",
                )
            if not payload.recipientId:
                raise ApiError(
                    400,
                    "RECIPIENT_REQUIRED",
                    "Please select a patient for this clinical reminder.",
                    {"recipientId": "recipientId is required"},
                )
            scoped = payload.model_copy(
                update={"senderId": current_user["id"], "source": NotificationSource.DOCTOR}
            )
            return cls.create_notification(scoped)

        # ADMIN
        if payload.broadcastTarget is not None:
            return cls.admin_broadcast(
                sender_id=current_user["id"],
                payload=payload,
                target=payload.broadcastTarget,
            )

        scoped = payload.model_copy(
            update={"senderId": current_user["id"], "source": NotificationSource.ADMIN}
        )
        return cls.create_notification(scoped)

    @staticmethod
    def get_unread_count(user_id: str) -> int:
        with get_db() as conn:
            row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE recipient_id = ? AND is_read = 0",
                (user_id,),
            ).fetchone()
        return int(row["cnt"]) if row else 0

    @staticmethod
    def list_notifications(
        *,
        user_id: str,
        is_admin: bool = False,
        scope: str = "inbox",
        category: NotificationCategory | None = None,
        status: str = "all",
        timeline: str = "all",
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        clauses: list[str] = []
        params: list[Any] = []
        now = utc_now_iso()

        if not (is_admin and scope == "all"):
            clauses.append("recipient_id = ?")
            params.append(user_id)

        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)

        if status == "unread":
            clauses.append("is_read = 0")
        elif status == "read":
            clauses.append("is_read = 1")

        if timeline == "upcoming":
            clauses.append("scheduled_for IS NOT NULL AND scheduled_for > ?")
            params.append(now)
        elif timeline == "history":
            clauses.append("(scheduled_for IS NULL OR scheduled_for <= ?)")
            params.append(now)

        where_sql = f"WHERE {' AND '.join(clauses)}" if clauses else ""
        offset = (page - 1) * limit

        with get_db() as conn:
            total_row = conn.execute(
                f"SELECT COUNT(*) AS cnt FROM notifications {where_sql}",
                params,
            ).fetchone()
            total = int(total_row["cnt"]) if total_row else 0

            rows = conn.execute(
                f"""
                SELECT * FROM notifications
                {where_sql}
                ORDER BY
                    CASE WHEN scheduled_for IS NOT NULL AND scheduled_for > ? THEN 0 ELSE 1 END ASC,
                    created_at DESC
                LIMIT ? OFFSET ?
                """,
                [*params, now, limit, offset],
            ).fetchall()

            unread_row = conn.execute(
                "SELECT COUNT(*) AS cnt FROM notifications WHERE recipient_id = ? AND is_read = 0",
                (user_id,),
            ).fetchone()
            unread_count = int(unread_row["cnt"]) if unread_row else 0

        total_pages = max(1, math.ceil(total / limit)) if total > 0 else 1
        return {
            "notifications": [notification_row_to_dto(r) for r in rows],
            "unreadCount": unread_count,
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": total_pages,
            },
        }

    @staticmethod
    def mark_as_read(notification_id: str, user_id: str) -> dict[str, Any]:
        with get_db() as conn:
            row = conn.execute(
                "SELECT * FROM notifications WHERE id = ?",
                (notification_id,),
            ).fetchone()
            if row is None:
                raise ApiError(404, "NOTIFICATION_NOT_FOUND", "Notification not found.")
            if row["recipient_id"] != user_id:
                raise ApiError(
                    403,
                    "FORBIDDEN",
                    "You can only update your own notifications.",
                )
            if not bool(row["is_read"]):
                now = utc_now_iso()
                conn.execute(
                    "UPDATE notifications SET is_read = 1, read_at = ?, updated_at = ? WHERE id = ?",
                    (now, now, notification_id),
                )
                row = conn.execute(
                    "SELECT * FROM notifications WHERE id = ?",
                    (notification_id,),
                ).fetchone()
        return notification_row_to_dto(row)

    @staticmethod
    def mark_all_as_read(
        user_id: str,
        category: NotificationCategory | None = None,
    ) -> dict[str, Any]:
        now = utc_now_iso()
        clauses = ["recipient_id = ?", "is_read = 0"]
        params: list[Any] = [now, now, user_id]
        if category is not None:
            clauses.append("category = ?")
            params.append(category.value)

        with get_db() as conn:
            cur = conn.execute(
                f"UPDATE notifications SET is_read = 1, read_at = ?, updated_at = ? WHERE {' AND '.join(clauses)}",
                params,
            )
            updated_count = cur.rowcount
        return {"updatedCount": updated_count}

    @staticmethod
    def delete_notification(notification_id: str, user_id: str) -> dict[str, Any]:
        with get_db() as conn:
            row = conn.execute(
                "SELECT id, recipient_id FROM notifications WHERE id = ?",
                (notification_id,),
            ).fetchone()
            if row is None:
                raise ApiError(404, "NOTIFICATION_NOT_FOUND", "Notification not found.")
            if row["recipient_id"] != user_id:
                raise ApiError(
                    403,
                    "FORBIDDEN",
                    "You can only delete your own notifications.",
                )
            conn.execute("DELETE FROM notifications WHERE id = ?", (notification_id,))
        return {"deleted": True, "id": notification_id}

    @staticmethod
    def get_delivery_logs(limit: int = 50) -> list[dict[str, Any]]:
        with get_db() as conn:
            rows = conn.execute(
                """
                SELECT n.*, u.full_name AS recipient_name, u.role AS recipient_role
                FROM notifications n
                JOIN users u ON u.id = n.recipient_id
                ORDER BY n.created_at DESC
                LIMIT ?
                """,
                (limit,),
            ).fetchall()
        logs: list[dict[str, Any]] = []
        for r in rows:
            dto = notification_row_to_dto(r)
            dto["recipientName"] = r["recipient_name"]
            dto["recipientRole"] = r["recipient_role"]
            logs.append(dto)
        return logs

    # CamelCase aliases matching cross-team service contracts
    createNotification = create_notification
    createBulkNotifications = create_bulk_notifications
    getUnreadCount = get_unread_count
    markAsRead = mark_as_read
