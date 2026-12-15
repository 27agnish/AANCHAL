"""Pydantic v2 schemas for Facilities, Hospitals, and Hospital Beds."""

from __future__ import annotations

from typing import Any, Literal
from pydantic import BaseModel, Field, field_validator

from app.utils.geo import validate_coordinates


class BedCreateRequest(BaseModel):
    hospitalId: str = Field(..., min_length=1, max_length=36)
    wardName: str = Field(..., min_length=2, max_length=120)
    bedType: Literal[
        "MATERNITY",
        "HIGH_RISK_MATERNITY",
        "LABOR_ROOM",
        "NICU",
        "OBSERVATION",
        "EMERGENCY",
    ]
    totalBeds: int = Field(..., ge=0, le=5000)
    availableBeds: int = Field(..., ge=0, le=5000)
    occupiedBeds: int | None = Field(default=None, ge=0, le=5000)


class FacilityCreateRequest(BaseModel):
    name: str = Field(..., min_length=2, max_length=180)
    facilityType: Literal[
        "GOV_HOSPITAL",
        "PHC",
        "CHC",
        "PRIVATE_HOSPITAL",
        "EMERGENCY",
    ]
    address: str = Field(..., min_length=3, max_length=300)
    villageOrCity: str = Field(..., min_length=2, max_length=120)
    district: str = Field(..., min_length=2, max_length=120)
    state: str = Field(default="Uttar Pradesh", min_length=2, max_length=80)
    pincode: str | None = Field(default=None, max_length=12)
    latitude: float = Field(..., ge=-90, le=90)
    longitude: float = Field(..., ge=-180, le=180)
    contactPhone: str = Field(..., min_length=3, max_length=20)
    emergencyPhone: str | None = Field(default=None, max_length=20)
    services: list[str] = Field(default_factory=list)
    doctorsAvailableCount: int = Field(default=0, ge=0, le=500)
    is24x7: bool = False
    isEmergencyCapable: bool = False

    @field_validator("latitude")
    @classmethod
    def _v_lat(cls, v: float) -> float:
        validate_coordinates(v, 1.0)
        return v

    @field_validator("longitude")
    @classmethod
    def _v_lng(cls, v: float) -> float:
        validate_coordinates(1.0, v)
        return v


class FacilityUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=2, max_length=180)
    address: str | None = Field(default=None, min_length=3, max_length=300)
    contactPhone: str | None = Field(default=None, min_length=3, max_length=20)
    emergencyPhone: str | None = Field(default=None, max_length=20)
    services: list[str] | None = None
    doctorsAvailableCount: int | None = Field(default=None, ge=0, le=500)
    is24x7: bool | None = None
    isEmergencyCapable: bool | None = None
    isActive: bool | None = None


class HospitalCreateRequest(BaseModel):
    facilityId: str = Field(..., min_length=1, max_length=36)
    hospitalCode: str = Field(..., min_length=3, max_length=40)
    registrationNumber: str | None = Field(default=None, max_length=64)
    maternityWardCount: int = Field(default=1, ge=0, le=100)
    nicuIncubatorCount: int = Field(default=0, ge=0, le=500)
    bloodBankUnits: int = Field(default=0, ge=0, le=5000)
    ambulancesReady: int = Field(default=0, ge=0, le=200)
    onDutySpecialists: list[dict[str, Any]] = Field(default_factory=list)
    adminUserId: str | None = Field(default=None, max_length=36)


class HospitalBedOut(BaseModel):
    id: str
    hospitalId: str
    hospitalName: str | None = None
    facilityId: str | None = None
    wardName: str
    bedType: str
    totalBeds: int
    availableBeds: int
    occupiedBeds: int
    updatedByUserId: str | None = None
    updatedAt: str


class BedUpdateRequest(BaseModel):
    totalBeds: int | None = Field(default=None, ge=0, le=5000)
    availableBeds: int | None = Field(default=None, ge=0, le=5000)
    occupiedBeds: int | None = Field(default=None, ge=0, le=5000)
    wardName: str | None = Field(default=None, min_length=2, max_length=120)


class FacilityOut(BaseModel):
    id: str
    name: str
    facilityType: str
    address: str
    villageOrCity: str
    district: str
    state: str
    pincode: str | None = None
    latitude: float
    longitude: float
    contactPhone: str
    emergencyPhone: str | None = None
    services: list[str]
    doctorsAvailableCount: int
    is24x7: bool
    isEmergencyCapable: bool
    isActive: bool
    distanceKm: float | None = None
    totalAvailableBeds: int | None = None
    hospitalId: str | None = None


class HospitalOut(BaseModel):
    id: str
    facilityId: str
    hospitalCode: str
    registrationNumber: str | None = None
    name: str
    facilityType: str
    address: str
    district: str
    latitude: float
    longitude: float
    contactPhone: str
    emergencyPhone: str | None = None
    maternityWardCount: int
    nicuIncubatorCount: int
    bloodBankUnits: int
    ambulancesReady: int
    onDutySpecialists: list[dict[str, Any]]
    beds: list[HospitalBedOut] = Field(default_factory=list)
    totalAvailableBeds: int
    distanceKm: float | None = None
    distanceKm: float | None = None
