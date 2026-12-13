"""Pydantic v2 schemas for Mothers and Pregnancy Records."""

from __future__ import annotations

from datetime import date
from typing import Literal
from pydantic import BaseModel, Field, field_validator

from app.schemas.auth import normalize_mobile
from app.utils.geo import validate_coordinates


class MotherCreateRequest(BaseModel):
    userId: str | None = None
    careCardId: str | None = Field(default=None, max_length=40)
    abhaId: str | None = Field(default=None, max_length=32)
    fullName: str = Field(..., min_length=2, max_length=100)
    ageYears: int = Field(..., ge=12, le=60)
    mobileNumber: str
    village: str = Field(..., min_length=2, max_length=120)
    block: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    bloodGroup: str | None = Field(default=None, max_length=8)
    preferredLanguage: str = Field(default="en", min_length=2, max_length=16)
    assignedAshaId: str | None = None
    emergencyContactName: str | None = Field(default=None, max_length=100)
    emergencyContactPhone: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    clientRecordId: str | None = Field(default=None, max_length=128)
    # Optional initial pregnancy record
    gravida: int = Field(default=1, ge=0, le=20)
    para: int = Field(default=0, ge=0, le=20)
    lmpDate: date | None = None
    eddDate: date | None = None
    gestationalWeeks: float = Field(default=0.0, ge=0, le=45)

    @field_validator("mobileNumber")
    @classmethod
    def _v_mobile(cls, v: str) -> str:
        return normalize_mobile(v)

    @field_validator("emergencyContactPhone")
    @classmethod
    def _v_emg_mobile(cls, v: str | None) -> str | None:
        return None if not v or not v.strip() else normalize_mobile(v)

    @field_validator("latitude")
    @classmethod
    def _v_lat(cls, v: float | None) -> float | None:
        if v is not None:
            validate_coordinates(v, 0.0)
        return v

    @field_validator("longitude")
    @classmethod
    def _v_lng(cls, v: float | None) -> float | None:
        if v is not None:
            validate_coordinates(0.0, v)
        return v


class MotherUpdateRequest(BaseModel):
    fullName: str | None = Field(default=None, min_length=2, max_length=100)
    ageYears: int | None = Field(default=None, ge=12, le=60)
    mobileNumber: str | None = None
    village: str | None = Field(default=None, min_length=2, max_length=120)
    block: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    bloodGroup: str | None = Field(default=None, max_length=8)
    preferredLanguage: str | None = Field(default=None, min_length=2, max_length=16)
    assignedAshaId: str | None = None
    emergencyContactName: str | None = Field(default=None, max_length=100)
    emergencyContactPhone: str | None = None
    notes: str | None = Field(default=None, max_length=2000)
    gestationalWeeks: float | None = Field(default=None, ge=0, le=45)
    eddDate: date | None = None

    @field_validator("mobileNumber")
    @classmethod
    def _v_mobile(cls, v: str | None) -> str | None:
        return None if v is None else normalize_mobile(v)

    @field_validator("emergencyContactPhone")
    @classmethod
    def _v_emg_mobile(cls, v: str | None) -> str | None:
        if v is None or not v.strip():
            return None
        return normalize_mobile(v)


class PregnancyOut(BaseModel):
    id: str
    motherId: str
    gravida: int
    para: int
    lmpDate: str | None = None
    eddDate: str | None = None
    gestationalWeeks: float
    status: str
    currentRiskLevel: str
    currentRiskScore: int | None = None


class MotherOut(BaseModel):
    id: str
    userId: str | None = None
    careCardId: str
    abhaId: str | None = None
    fullName: str
    ageYears: int
    mobileNumber: str
    village: str
    block: str | None = None
    district: str | None = None
    latitude: float | None = None
    longitude: float | None = None
    bloodGroup: str | None = None
    preferredLanguage: str
    assignedAshaId: str | None = None
    emergencyContactName: str | None = None
    emergencyContactPhone: str | None = None
    notes: str | None = None
    activePregnancy: PregnancyOut | None = None
    createdAt: str
    updatedAt: str


class MotherSelfCreateRequest(BaseModel):
    ageYears: int = Field(..., ge=12, le=60)
    village: str = Field(..., min_length=2, max_length=120)
    block: str | None = Field(default=None, max_length=120)
    district: str | None = Field(default=None, max_length=120)
    latitude: float | None = Field(default=None, ge=-90, le=90)
    longitude: float | None = Field(default=None, ge=-180, le=180)
    bloodGroup: str | None = Field(default=None, max_length=8)
    preferredLanguage: str = Field(default="en", min_length=2, max_length=16)
    emergencyContactName: str | None = Field(default=None, max_length=100)
    emergencyContactPhone: str | None = None
    gravida: int = Field(default=1, ge=0, le=20)
    para: int = Field(default=0, ge=0, le=20)
    lmpDate: date | None = None
    eddDate: date | None = None
    gestationalWeeks: float = Field(default=0.0, ge=0, le=45)

    @field_validator("emergencyContactPhone")
    @classmethod
    def _v_self_emg_mobile(cls, v: str | None) -> str | None:
        return None if not v or not v.strip() else normalize_mobile(v)

    @field_validator("latitude")
    @classmethod
    def _v_self_lat(cls, v: float | None) -> float | None:
        if v is not None:
            validate_coordinates(v, 1.0)
        return v

    @field_validator("longitude")
    @classmethod
    def _v_self_lng(cls, v: float | None) -> float | None:
        if v is not None:
            validate_coordinates(1.0, v)
        return v


class CareCardClaimRequest(BaseModel):
    careCardId: str = Field(..., min_length=3, max_length=40)
    mobileLastFour: str | None = Field(default=None, pattern=r"^\d{4}$")


class PregnancyUpdateRequest(BaseModel):
    status: Literal["ACTIVE", "HIGH_RISK", "DELIVERED", "CLOSED"] | None = None
    gravida: int | None = Field(default=None, ge=0, le=20)
    para: int | None = Field(default=None, ge=0, le=20)
    lmpDate: date | None = None
    eddDate: date | None = None
    gestationalWeeks: float | None = Field(default=None, ge=0, le=45)
    currentRiskLevel: Literal["URGENT", "MONITOR", "ROUTINE"] | None = None
