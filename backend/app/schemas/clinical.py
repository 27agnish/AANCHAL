"""Pydantic v2 schemas for Newborns and Vaccination Records."""

from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, Field


class NewbornCreateRequest(BaseModel):
    motherId: str = Field(..., min_length=1, max_length=36)
    pregnancyId: str | None = Field(default=None, max_length=36)
    name: str = Field(..., min_length=2, max_length=100)
    sex: Literal["FEMALE", "MALE", "OTHER", "UNKNOWN"] = "UNKNOWN"
    dateOfBirth: date
    birthWeightKg: float | None = Field(default=None, ge=0.4, le=7.0)
    deliveryFacilityId: str | None = Field(default=None, max_length=36)
    apgarScore: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = Field(default=None, max_length=2000)
    markPregnancyDelivered: bool = True


class NewbornUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=100)
    sex: Literal["FEMALE", "MALE", "OTHER", "UNKNOWN"] | None = None
    birthWeightKg: float | None = Field(default=None, ge=0.4, le=7.0)
    apgarScore: int | None = Field(default=None, ge=0, le=10)
    notes: str | None = Field(default=None, max_length=2000)


class NewbornOut(BaseModel):
    id: str
    motherId: str
    pregnancyId: str | None = None
    name: str
    sex: str
    dateOfBirth: str
    birthWeightKg: float | None = None
    deliveryFacilityId: str | None = None
    deliveryFacilityName: str | None = None
    apgarScore: int | None = None
    notes: str | None = None
    createdAt: str
    updatedAt: str


class VaccinationCreateRequest(BaseModel):
    motherId: str = Field(..., min_length=1, max_length=36)
    newbornId: str | None = Field(default=None, max_length=36)
    vaccineName: str = Field(..., min_length=2, max_length=100)
    doseLabel: str = Field(..., min_length=1, max_length=64)
    dueDate: date
    administeredAt: datetime | None = None
    status: Literal["UPCOMING", "COMPLETED", "OVERDUE", "SKIPPED"] = "UPCOMING"
    facilityId: str | None = Field(default=None, max_length=36)
    batchNumber: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)


class VaccinationUpdateRequest(BaseModel):
    status: Literal["UPCOMING", "COMPLETED", "OVERDUE", "SKIPPED"] | None = None
    dueDate: date | None = None
    administeredAt: datetime | None = None
    facilityId: str | None = Field(default=None, max_length=36)
    batchNumber: str | None = Field(default=None, max_length=64)
    notes: str | None = Field(default=None, max_length=1000)


class VaccinationScheduleGenerateRequest(BaseModel):
    newbornId: str | None = Field(default=None, max_length=36)
    anchorDate: date | None = None


class VaccinationOut(BaseModel):
    id: str
    motherId: str
    newbornId: str | None = None
    vaccineName: str
    doseLabel: str
    dueDate: str
    administeredAt: str | None = None
    status: str
    facilityId: str | None = None
    recordedByUserId: str | None = None
    batchNumber: str | None = None
    notes: str | None = None
    createdAt: str
    updatedAt: str
