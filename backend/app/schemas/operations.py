"""Pydantic v2 schemas for Bookings, SOS Requests, and Offline Batch Sync."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from pydantic import BaseModel, Field

from app.schemas.checkup import CheckupCreateRequest
from app.schemas.mother import MotherCreateRequest


class BookingCreateRequest(BaseModel):
    motherId: str = Field(..., min_length=1, max_length=36)
    facilityId: str = Field(..., min_length=1, max_length=36)
    doctorId: str | None = Field(default=None, max_length=36)
    scheduledAt: datetime
    timeSlotLabel: str = Field(..., min_length=2, max_length=40)
    reason: str = Field(..., min_length=2, max_length=240)
    notes: str | None = Field(default=None, max_length=1000)


class BookingUpdateRequest(BaseModel):
    status: Literal["CONFIRMED", "RESCHEDULED", "COMPLETED", "CANCELLED"] | None = None
    scheduledAt: datetime | None = None
    timeSlotLabel: str | None = Field(default=None, min_length=2, max_length=40)
    notes: str | None = Field(default=None, max_length=1000)


class BookingOut(BaseModel):
    id: str
    bookingToken: str
    motherId: str
    motherName: str | None = None
    facilityId: str
    facilityName: str | None = None
    doctorId: str | None = None
    scheduledAt: str
    timeSlotLabel: str
    reason: str
    status: str
    notes: str | None = None
    createdAt: str
    updatedAt: str


class SosCreateRequest(BaseModel):
    motherId: str | None = Field(default=None, max_length=36)
    facilityId: str | None = Field(default=None, max_length=36)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    emergencyType: str = Field(default="MATERNAL_EMERGENCY", min_length=2, max_length=64)
    symptoms: list[str] = Field(default_factory=list)
    notes: str | None = Field(default=None, max_length=1000)


class SosUpdateRequest(BaseModel):
    status: Literal["TRIGGERED", "ACKNOWLEDGED", "AMBULANCE_CONFIRMED", "RESOLVED", "CANCELLED"]
    ambulanceDispatched: bool | None = None
    dispatchReference: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)


class SosOut(BaseModel):
    id: str
    motherId: str | None = None
    triggeredByUserId: str | None = None
    facilityId: str | None = None
    facilityName: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    emergencyType: str
    symptoms: list[str]
    status: str
    ambulanceDispatched: bool
    dispatchReference: str | None = None
    statusDisclaimer: str = (
        "Emergency SOS logged. Ambulance dispatch is marked true only after coordinator confirmation."
    )
    notes: str | None = None
    acknowledgedByUserId: str | None = None
    acknowledgedAt: str | None = None
    createdAt: str
    updatedAt: str


class NotificationCreateRequest(BaseModel):
    recipientId: str = Field(..., min_length=1, max_length=36)
    title: str = Field(..., min_length=2, max_length=140)
    message: str = Field(..., min_length=2, max_length=1000)
    category: Literal[
        "PREGNANCY_CHECKUP",
        "CHILD_VACCINATION",
        "MATERNAL_CHECKUP",
        "MEDICINE_REMINDER",
        "DOCTOR_APPOINTMENT",
        "CHILD_GROWTH",
        "HEALTH_ANNOUNCEMENT",
        "ASHA_TASK",
    ] = "HEALTH_ANNOUNCEMENT"
    scheduledFor: datetime | None = None
    deliveryChannel: Literal["IN_APP", "SMS", "EMAIL", "PUSH"] = "IN_APP"
    dedupeKey: str | None = Field(default=None, max_length=160)


class SyncBatchItem(BaseModel):
    clientMutationId: str = Field(..., min_length=4, max_length=128)
    entityType: Literal[
        "checkup",
        "mother",
        "sos",
        "booking",
        "newborn",
        "vaccination",
        "care_instruction_ack",
    ]
    clientUpdatedAt: datetime | None = None
    payload: dict[str, Any]


class SyncBatchRequest(BaseModel):
    items: list[SyncBatchItem] = Field(..., min_length=1, max_length=100)


class SyncItemResult(BaseModel):
    clientMutationId: str
    entityType: str
    status: Literal["APPLIED", "DUPLICATE", "CONFLICT", "REJECTED"]
    entityId: str | None = None
    detail: str
    serverRecord: dict[str, Any] | None = None


class SyncBatchResponse(BaseModel):
    total: int
    applied: int
    duplicates: int
    conflicts: int
    rejected: int
    results: list[SyncItemResult]


# Keep typed imports referenced for OpenAPI reuse
_TYPE_REFS = (CheckupCreateRequest, MotherCreateRequest)
