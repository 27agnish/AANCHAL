"""HealthcareFacility, Hospital, and HospitalBed ORM models."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.operations import AppointmentBooking, SosRequest


class FacilityType(str, Enum):
    GOV_HOSPITAL = "GOV_HOSPITAL"
    PHC = "PHC"
    CHC = "CHC"
    PRIVATE_HOSPITAL = "PRIVATE_HOSPITAL"
    EMERGENCY = "EMERGENCY"


class BedType(str, Enum):
    MATERNITY = "MATERNITY"
    HIGH_RISK_MATERNITY = "HIGH_RISK_MATERNITY"
    LABOR_ROOM = "LABOR_ROOM"
    NICU = "NICU"
    OBSERVATION = "OBSERVATION"
    EMERGENCY = "EMERGENCY"


class HealthcareFacility(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "healthcare_facilities"
    __table_args__ = (
        CheckConstraint("latitude >= -90 AND latitude <= 90", name="ck_facility_lat"),
        CheckConstraint("longitude >= -180 AND longitude <= 180", name="ck_facility_lng"),
        Index("idx_facility_type_active", "facility_type", "is_active"),
        Index("idx_facility_coords", "latitude", "longitude"),
    )

    name: Mapped[str] = mapped_column(String(160), index=True, nullable=False)
    facility_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    address: Mapped[str] = mapped_column(Text, nullable=False)
    village_or_city: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    district: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    state: Mapped[str] = mapped_column(String(80), default="Uttar Pradesh", nullable=False)
    pincode: Mapped[str | None] = mapped_column(String(12), nullable=True)
    latitude: Mapped[float] = mapped_column(Float, nullable=False)
    longitude: Mapped[float] = mapped_column(Float, nullable=False)
    contact_phone: Mapped[str] = mapped_column(String(24), nullable=False)
    emergency_phone: Mapped[str | None] = mapped_column(String(24), nullable=True)
    services: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    doctors_available_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    is_24x7: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_emergency_capable: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)

    hospital: Mapped["Hospital | None"] = relationship(
        "Hospital",
        back_populates="facility",
        uselist=False,
        cascade="all, delete-orphan",
    )
    bookings: Mapped[list["AppointmentBooking"]] = relationship(
        "AppointmentBooking",
        back_populates="facility",
    )
    sos_requests: Mapped[list["SosRequest"]] = relationship(
        "SosRequest",
        back_populates="facility",
    )


class Hospital(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "hospitals"

    facility_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="CASCADE"),
        unique=True,
        nullable=False,
    )
    hospital_code: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    registration_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    maternity_ward_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    nicu_incubator_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    blood_bank_units: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    ambulances_ready: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    on_duty_specialists: Mapped[list[dict[str, Any]]] = mapped_column(
        JSON,
        default=list,
        nullable=False,
    )
    admin_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    facility: Mapped["HealthcareFacility"] = relationship(
        "HealthcareFacility",
        back_populates="hospital",
    )
    beds: Mapped[list["HospitalBed"]] = relationship(
        "HospitalBed",
        back_populates="hospital",
        cascade="all, delete-orphan",
    )


class HospitalBed(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "hospital_beds"
    __table_args__ = (
        CheckConstraint("total_beds >= 0", name="ck_beds_total_nonneg"),
        CheckConstraint("available_beds >= 0", name="ck_beds_avail_nonneg"),
        CheckConstraint("occupied_beds >= 0", name="ck_beds_occ_nonneg"),
        CheckConstraint("available_beds + occupied_beds <= total_beds", name="ck_beds_sum_lte_total"),
        Index("idx_beds_hospital_type", "hospital_id", "bed_type"),
    )

    hospital_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("hospitals.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    ward_name: Mapped[str] = mapped_column(String(120), nullable=False)
    bed_type: Mapped[str] = mapped_column(String(32), index=True, nullable=False)
    total_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    available_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    occupied_beds: Mapped[int] = mapped_column(Integer, nullable=False)
    updated_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )

    hospital: Mapped["Hospital"] = relationship("Hospital", back_populates="beds")
