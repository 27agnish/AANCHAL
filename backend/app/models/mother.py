"""Mother and PregnancyRecord ORM models."""

from __future__ import annotations

from datetime import date
from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import CheckConstraint, Date, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.clinical import AncCheckup, Newborn, VaccinationRecord
    from app.models.operations import AppointmentBooking, SosRequest
    from app.models.referral import DoctorCareInstruction, Referral
    from app.models.user import User


class PregnancyStatus(str, Enum):
    ACTIVE = "ACTIVE"
    HIGH_RISK = "HIGH_RISK"
    DELIVERED = "DELIVERED"
    CLOSED = "CLOSED"


class RiskLevel(str, Enum):
    URGENT = "URGENT"
    MONITOR = "MONITOR"
    ROUTINE = "ROUTINE"


class Mother(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "mothers"
    __table_args__ = (
        CheckConstraint("age_years >= 12 AND age_years <= 60", name="ck_mothers_age_range"),
        Index("idx_mothers_village_asha", "village", "assigned_asha_id"),
    )

    user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        unique=True,
        nullable=True,
    )
    care_card_id: Mapped[str] = mapped_column(String(40), unique=True, index=True, nullable=False)
    abha_id: Mapped[str | None] = mapped_column(String(32), index=True, nullable=True)
    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    age_years: Mapped[int] = mapped_column(Integer, nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(15), index=True, nullable=False)
    village: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    block: Mapped[str | None] = mapped_column(String(120), nullable=True)
    district: Mapped[str | None] = mapped_column(String(120), nullable=True)
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    blood_group: Mapped[str | None] = mapped_column(String(8), nullable=True)
    preferred_language: Mapped[str] = mapped_column(String(16), default="en", nullable=False)

    assigned_asha_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    created_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    emergency_contact_name: Mapped[str | None] = mapped_column(String(100), nullable=True)
    emergency_contact_phone: Mapped[str | None] = mapped_column(String(15), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    client_record_id: Mapped[str | None] = mapped_column(String(128), unique=True, nullable=True)

    user: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[user_id],
        back_populates="mother_profile",
    )
    assigned_asha: Mapped["User | None"] = relationship(
        "User",
        foreign_keys=[assigned_asha_id],
        back_populates="assigned_mothers",
    )
    pregnancies: Mapped[list["PregnancyRecord"]] = relationship(
        "PregnancyRecord",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    checkups: Mapped[list["AncCheckup"]] = relationship(
        "AncCheckup",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    newborns: Mapped[list["Newborn"]] = relationship(
        "Newborn",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    vaccinations: Mapped[list["VaccinationRecord"]] = relationship(
        "VaccinationRecord",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    referrals: Mapped[list["Referral"]] = relationship(
        "Referral",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    care_instructions: Mapped[list["DoctorCareInstruction"]] = relationship(
        "DoctorCareInstruction",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    bookings: Mapped[list["AppointmentBooking"]] = relationship(
        "AppointmentBooking",
        back_populates="mother",
        cascade="all, delete-orphan",
    )
    sos_requests: Mapped[list["SosRequest"]] = relationship(
        "SosRequest",
        back_populates="mother",
    )


class PregnancyRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "pregnancy_records"
    __table_args__ = (
        CheckConstraint("gravida >= 0", name="ck_pregnancy_gravida_nonneg"),
        CheckConstraint("para >= 0", name="ck_pregnancy_para_nonneg"),
        CheckConstraint(
            "gestational_weeks >= 0 AND gestational_weeks <= 45",
            name="ck_pregnancy_weeks_range",
        ),
        Index("idx_pregnancy_mother_status", "mother_id", "status"),
    )

    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    gravida: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    para: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    lmp_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    edd_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    gestational_weeks: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=PregnancyStatus.ACTIVE.value,
        index=True,
        nullable=False,
    )
    current_risk_level: Mapped[str] = mapped_column(
        String(16),
        default=RiskLevel.ROUTINE.value,
        index=True,
        nullable=False,
    )
    current_risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)

    mother: Mapped["Mother"] = relationship("Mother", back_populates="pregnancies")
    checkups: Mapped[list["AncCheckup"]] = relationship(
        "AncCheckup",
        back_populates="pregnancy",
    )
    newborns: Mapped[list["Newborn"]] = relationship(
        "Newborn",
        back_populates="pregnancy",
    )
