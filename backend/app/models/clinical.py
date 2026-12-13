"""ANC checkups, Newborns, and VaccinationRecord ORM models."""

from __future__ import annotations

from datetime import date, datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin, utc_now

if TYPE_CHECKING:
    from app.models.facility import HealthcareFacility
    from app.models.mother import Mother, PregnancyRecord


class VaccinationStatus(str, Enum):
    UPCOMING = "UPCOMING"
    COMPLETED = "COMPLETED"
    OVERDUE = "OVERDUE"
    SKIPPED = "SKIPPED"


class AncCheckup(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "anc_checkups"
    __table_args__ = (
        CheckConstraint("gestational_weeks >= 0 AND gestational_weeks <= 45", name="ck_anc_weeks"),
        CheckConstraint("systolic_bp >= 40 AND systolic_bp <= 300", name="ck_anc_sbp"),
        CheckConstraint("diastolic_bp >= 20 AND diastolic_bp <= 200", name="ck_anc_dbp"),
        CheckConstraint("hemoglobin_gdl >= 1.0 AND hemoglobin_gdl <= 25.0", name="ck_anc_hb"),
        Index("idx_anc_mother_visited", "mother_id", "visited_at"),
        Index("idx_anc_risk_level", "ai_risk_level"),
    )

    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pregnancy_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("pregnancy_records.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    recorded_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    visited_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=utc_now,
        index=True,
        nullable=False,
    )
    gestational_weeks: Mapped[float] = mapped_column(Float, nullable=False)
    systolic_bp: Mapped[float] = mapped_column(Float, nullable=False)
    diastolic_bp: Mapped[float] = mapped_column(Float, nullable=False)
    hemoglobin_gdl: Mapped[float] = mapped_column(Float, nullable=False)
    weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    heart_rate_bpm: Mapped[float | None] = mapped_column(Float, nullable=True)
    danger_signs: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    asha_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)

    # AI Clinical Decision-Support Screening Output (never a medical diagnosis)
    ai_risk_level: Mapped[str] = mapped_column(String(16), default="ROUTINE", nullable=False)
    ai_risk_tier_color: Mapped[str] = mapped_column(String(16), default="GREEN", nullable=False)
    ai_risk_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    ai_triggered_factors: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    ai_trend_analysis: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    ai_recommended_next_step: Mapped[str | None] = mapped_column(Text, nullable=True)
    ai_source: Mapped[str] = mapped_column(String(32), default="pending", nullable=False)
    ai_clinical_disclaimer: Mapped[str | None] = mapped_column(Text, nullable=True)

    synced_from_offline: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    idempotency_key: Mapped[str | None] = mapped_column(
        String(128),
        unique=True,
        index=True,
        nullable=True,
    )

    mother: Mapped["Mother"] = relationship("Mother", back_populates="checkups")
    pregnancy: Mapped["PregnancyRecord | None"] = relationship(
        "PregnancyRecord",
        back_populates="checkups",
    )


class Newborn(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "newborns"
    __table_args__ = (
        CheckConstraint(
            "birth_weight_kg IS NULL OR (birth_weight_kg >= 0.4 AND birth_weight_kg <= 7.0)",
            name="ck_newborn_birth_weight",
        ),
    )

    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    pregnancy_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("pregnancy_records.id", ondelete="SET NULL"),
        nullable=True,
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    sex: Mapped[str] = mapped_column(String(16), default="UNKNOWN", nullable=False)
    date_of_birth: Mapped[date] = mapped_column(Date, index=True, nullable=False)
    birth_weight_kg: Mapped[float | None] = mapped_column(Float, nullable=True)
    delivery_facility_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="SET NULL"),
        nullable=True,
    )
    apgar_score: Mapped[int | None] = mapped_column(Integer, nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mother: Mapped["Mother"] = relationship("Mother", back_populates="newborns")
    pregnancy: Mapped["PregnancyRecord | None"] = relationship(
        "PregnancyRecord",
        back_populates="newborns",
    )
    delivery_facility: Mapped["HealthcareFacility | None"] = relationship("HealthcareFacility")
    vaccinations: Mapped[list["VaccinationRecord"]] = relationship(
        "VaccinationRecord",
        back_populates="newborn",
        cascade="all, delete-orphan",
    )


class VaccinationRecord(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "vaccination_records"
    __table_args__ = (
        Index("idx_vax_mother_status", "mother_id", "status"),
        Index("idx_vax_due_date", "due_date"),
    )

    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    newborn_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("newborns.id", ondelete="CASCADE"),
        index=True,
        nullable=True,
    )
    vaccine_name: Mapped[str] = mapped_column(String(100), nullable=False)
    dose_label: Mapped[str] = mapped_column(String(64), nullable=False)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    administered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(
        String(20),
        default=VaccinationStatus.UPCOMING.value,
        index=True,
        nullable=False,
    )
    facility_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="SET NULL"),
        nullable=True,
    )
    recorded_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    batch_number: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mother: Mapped["Mother"] = relationship("Mother", back_populates="vaccinations")
    newborn: Mapped["Newborn | None"] = relationship("Newborn", back_populates="vaccinations")
    facility: Mapped["HealthcareFacility | None"] = relationship("HealthcareFacility")
