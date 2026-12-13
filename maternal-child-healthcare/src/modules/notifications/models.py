"""Pydantic schemas, enums, and DTO mappers for Smart Notifications."""

from __future__ import annotations

import json
from datetime import datetime, timezone
from enum import Enum
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator

from src.modules.auth.models import UserRole


class NotificationCategory(str, Enum):
    PREGNANCY_CHECKUP = "PREGNANCY_CHECKUP"
    CHILD_VACCINATION = "CHILD_VACCINATION"
    MATERNAL_CHECKUP = "MATERNAL_CHECKUP"
    MEDICINE_REMINDER = "MEDICINE_REMINDER"
    DOCTOR_APPOINTMENT = "DOCTOR_APPOINTMENT"
    CHILD_GROWTH = "CHILD_GROWTH"
    HEALTH_ANNOUNCEMENT = "HEALTH_ANNOUNCEMENT"
    ASHA_TASK = "ASHA_TASK"


class NotificationSource(str, Enum):
    SYSTEM = "SYSTEM"
    ASHA = "ASHA"
    DOCTOR = "DOCTOR"
    ADMIN = "ADMIN"
    AI_ENGINE = "AI_ENGINE"
    ROUTING = "ROUTING"


class DeliveryChannel(str, Enum):
    IN_APP = "IN_APP"
    SMS = "SMS"
    EMAIL = "EMAIL"
    PUSH = "PUSH"


class DeliveryStatus(str, Enum):
    DELIVERED = "DELIVERED"
    MOCK_DELIVERED = "MOCK_DELIVERED"
    PENDING = "PENDING"
    FAILED = "FAILED"


ASHA_ALLOWED_CATEGORIES = {
    NotificationCategory.PREGNANCY_CHECKUP,
    NotificationCategory.CHILD_VACCINATION,
    NotificationCategory.MATERNAL_CHECKUP,
    NotificationCategory.MEDICINE_REMINDER,
    NotificationCategory.CHILD_GROWTH,
}

DOCTOR_ALLOWED_CATEGORIES = {
    NotificationCategory.DOCTOR_APPOINTMENT,
    NotificationCategory.MATERNAL_CHECKUP,
    NotificationCategory.PREGNANCY_CHECKUP,
    NotificationCategory.MEDICINE_REMINDER,
}


def normalize_iso_timestamp(raw: str | None) -> str | None:
    """Validate and normalize an ISO-8601 timestamp string to UTC Z format."""
    if raw is None:
        return None
    trimmed = raw.strip()
    if not trimmed:
        return None
    try:
        candidate = trimmed[:-1] + "+00:00" if trimmed.endswith("Z") else trimmed
        dt = datetime.fromisoformat(candidate)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=timezone.utc)
        else:
            dt = dt.astimezone(timezone.utc)
        return dt.strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"
    except ValueError as exc:
        raise ValueError("Enter a valid date and time in ISO-8601 format") from exc


class BroadcastTarget(BaseModel):
    role: UserRole | None = None
    villageOrLocation: str | None = None
    allUsers: bool = False

    @field_validator("villageOrLocation")
    @classmethod
    def _clean_village(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed or None


class CreateNotificationInput(BaseModel):
    recipientId: str | None = None
    senderId: str | None = None
    title: str
    message: str
    category: NotificationCategory
    source: NotificationSource = NotificationSource.SYSTEM
    scheduledFor: str | None = None
    channel: DeliveryChannel = DeliveryChannel.IN_APP
    dedupeKey: str | None = None
    broadcastTarget: BroadcastTarget | None = None
    simulateFailure: bool = False

    @field_validator("title")
    @classmethod
    def _validate_title(cls, v: str) -> str:
        trimmed = v.strip()
        if not (2 <= len(trimmed) <= 140):
            raise ValueError("Title must be between 2 and 140 characters")
        return trimmed

    @field_validator("message")
    @classmethod
    def _validate_message(cls, v: str) -> str:
        trimmed = v.strip()
        if not (2 <= len(trimmed) <= 1000):
            raise ValueError("Message must be between 2 and 1000 characters")
        return trimmed

    @field_validator("scheduledFor")
    @classmethod
    def _validate_scheduled(cls, v: str | None) -> str | None:
        return normalize_iso_timestamp(v)

    @field_validator("dedupeKey")
    @classmethod
    def _clean_dedupe(cls, v: str | None) -> str | None:
        if v is None:
            return None
        trimmed = v.strip()
        return trimmed[:160] if trimmed else None


class MarkAllReadRequest(BaseModel):
    category: NotificationCategory | None = None


class NotificationQueryParams(BaseModel):
    category: NotificationCategory | None = None
    status: Literal["all", "unread", "read"] = "all"
    timeline: Literal["all", "upcoming", "history"] = "all"
    page: int = Field(default=1, ge=1)
    limit: int = Field(default=20, ge=1, le=100)


def notification_row_to_dto(row: Any) -> dict[str, Any]:
    """Convert a SQLite notification row into a clean camelCase DTO."""
    meta_raw = row["delivery_provider_meta"]
    meta_parsed: dict[str, Any] | None = None
    if meta_raw:
        try:
            meta_parsed = json.loads(meta_raw)
        except Exception:
            meta_parsed = {"raw": meta_raw}

    return {
        "id": row["id"],
        "recipientId": row["recipient_id"],
        "senderId": row["sender_id"],
        "title": row["title"],
        "message": row["message"],
        "category": row["category"],
        "source": row["source"],
        "isRead": bool(row["is_read"]),
        "readAt": row["read_at"],
        "scheduledFor": row["scheduled_for"],
        "deliveryChannel": row["delivery_channel"],
        "deliveryStatus": row["delivery_status"],
        "deliveryProviderMeta": meta_parsed,
        "dedupeKey": row["dedupe_key"],
        "createdAt": row["created_at"],
        "updatedAt": row["updated_at"],
    }
