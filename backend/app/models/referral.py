"""Referral and DoctorCareInstruction ORM models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import JSON, Boolean, DateTime, Float, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.clinical import AncCheckup
    from app.models.facility import HealthcareFacility
    from app.models.mother import Mother


class ReferralStatus(str, Enum):
    PENDING = "PENDING"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    IN_TRANSIT = "IN_TRANSIT"
    ADMITTED = "ADMITTED"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"


class Referral(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "referrals"
    __table_args__ = (
        Index("idx_referrals_status_priority", "status", "priority"),
        Index("idx_referrals_facility_status", "target_facility_id", "status"),
    )

    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    checkup_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("anc_checkups.id", ondelete="SET NULL"),
        nullable=True,
    )
    referred_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    assigned_doctor_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    target_facility_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    priority: Mapped[str] = mapped_column(String(16), default="MONITOR", nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=ReferralStatus.PENDING.value,
        index=True,
        nullable=False,
    )
    trigger_reason: Mapped[str] = mapped_column(Text, nullable=False)
    ai_risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_handoff_bullets: Mapped[list[dict[str, Any]] | None] = mapped_column(JSON, nullable=True)
    ai_formatted_brief: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_source: Mapped[str] = mapped_column(String(32), default="offline-rules", nullable=False)
    ai_clinical_disclaimer: Mapped[str | None] = mapped_column(Text, nullable=True)
    asha_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    distance_km: Mapped[float | None] = mapped_column(Float, nullable=True)
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=True,
    )

    mother: Mapped["Mother"] = relationship("Mother", back_populates="referrals")
    checkup: Mapped["AncCheckup | None"] = relationship("AncCheckup")
    target_facility: Mapped["HealthcareFacility | None"] = relationship("HealthcareFacility")
    care_instructions: Mapped[list["DoctorCareInstruction"]] = relationship(
        "DoctorCareInstruction",
        back_populates="referral",
        cascade="all, delete-orphan",
    )


class DoctorCareInstruction(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "doctor_care_instructions"
    __table_args__ = (
        Index("idx_care_instr_mother_created", "mother_id", "created_at"),
    )

    referral_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("referrals.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    doctor_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="RESTRICT"),
        index=True,
        nullable=False,
    )
    instruction_text: Mapped[str] = mapped_column(Text, nullable=False)
    follow_up_within_hours: Mapped[int | None] = mapped_column(Integer, nullable=True)
    approved_by_clinician: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    acknowledged_by_asha_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )
    acknowledged_by_mother_at: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
    )

    referral: Mapped["Referral | None"] = relationship(
        "Referral",
        back_populates="care_instructions",
    )
    mother: Mapped["Mother"] = relationship("Mother", back_populates="care_instructions")
