"""Pydantic v2 schemas for ANC Checkups and Longitudinal History."""

from __future__ import annotations

from datetime import datetime
from typing import Any
from pydantic import BaseModel, Field


class CheckupCreateRequest(BaseModel):
    motherId: str = Field(..., min_length=1, max_length=36)
    pregnancyId: str | None = Field(default=None, max_length=36)
    visitedAt: datetime | None = None
    gestationalWeeks: float = Field(..., ge=0, le=45)
    systolicBp: float = Field(..., ge=40, le=300)
    diastolicBp: float = Field(..., ge=20, le=200)
    hemoglobinGdl: float = Field(..., ge=1.0, le=25.0)
    weightKg: float | None = Field(default=None, ge=20.0, le=250.0)
    heartRateBpm: float | None = Field(default=None, ge=30, le=220)
    dangerSigns: list[str] = Field(default_factory=list)
    ashaNotes: str = Field(default="", max_length=2000)
    syncedFromOffline: bool = False
    idempotencyKey: str | None = Field(default=None, max_length=128)
    autoCreateReferralOnUrgent: bool = True
    targetFacilityId: str | None = Field(default=None, max_length=36)


class CheckupOut(BaseModel):
    id: str
    motherId: str
    pregnancyId: str | None = None
    recordedByUserId: str | None = None
    visitedAt: str
    gestationalWeeks: float
    systolicBp: float
    diastolicBp: float
    hemoglobinGdl: float
    weightKg: float | None = None
    heartRateBpm: float | None = None
    dangerSigns: list[str]
    ashaNotes: str
    aiRiskLevel: str
    aiRiskTierColor: str
    aiRiskScore: int | None = None
    aiTriggeredFactors: list[str]
    aiTrendAnalysis: dict[str, Any] | None = None
    aiRecommendedNextStep: str | None = None
    aiSource: str
    aiClinicalDisclaimer: str | None = None
    syncedFromOffline: bool
    idempotencyKey: str | None = None
    createdAt: str
    updatedAt: str
