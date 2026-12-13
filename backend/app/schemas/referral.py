"""Pydantic v2 schemas for Referrals and Doctor Care Instructions."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field


class ReferralCreateRequest(BaseModel):
    motherId: str = Field(..., min_length=1, max_length=36)
    checkupId: str | None = Field(default=None, max_length=36)
    targetFacilityId: str | None = Field(default=None, max_length=36)
    assignedDoctorId: str | None = Field(default=None, max_length=36)
    priority: Literal["URGENT", "MONITOR", "ROUTINE"] | None = None
    triggerReason: str = Field(..., min_length=3, max_length=1000)
    ashaNotes: str = Field(default="", max_length=2000)
    idempotencyKey: str | None = Field(default=None, max_length=128)


class ReferralUpdateRequest(BaseModel):
    status: Literal[
        "PENDING",
        "ACKNOWLEDGED",
        "IN_TRANSIT",
        "ADMITTED",
        "RESOLVED",
        "CANCELLED",
    ] | None = None
    assignedDoctorId: str | None = Field(default=None, max_length=36)
    targetFacilityId: str | None = Field(default=None, max_length=36)
    careInstructionText: str | None = Field(default=None, min_length=3, max_length=2000)
    followUpWithinHours: int | None = Field(default=None, ge=1, le=720)


class CareInstructionCreateRequest(BaseModel):
    instructionText: str = Field(..., min_length=3, max_length=2000)
    followUpWithinHours: int | None = Field(default=None, ge=1, le=720)


class CareInstructionAckRequest(BaseModel):
    acknowledgementNote: str | None = Field(default=None, max_length=500)


class CareInstructionOut(BaseModel):
    id: str
    referralId: str | None = None
    motherId: str
    doctorId: str
    instructionText: str
    followUpWithinHours: int | None = None
    approvedByClinician: bool
    acknowledgedByAshaAt: str | None = None
    acknowledgedByMotherAt: str | None = None
    createdAt: str
    updatedAt: str


class ReferralOut(BaseModel):
    id: str
    motherId: str
    motherName: str | None = None
    checkupId: str | None = None
    referredByUserId: str | None = None
    assignedDoctorId: str | None = None
    targetFacilityId: str | None = None
    targetFacilityName: str | None = None
    priority: str
    status: str
    triggerReason: str
    aiRiskScore: int | None = None
    aiHandoffBullets: list[dict[str, Any]] | None = None
    aiFormattedBrief: str | None = None
    aiSource: str
    aiClinicalDisclaimer: str | None = None
    ashaNotes: str
    distanceKm: float | None = None
    acknowledgedAt: str | None = None
    resolvedAt: str | None = None
    careInstructions: list[CareInstructionOut] = Field(default_factory=list)
    createdAt: str
    updatedAt: str
