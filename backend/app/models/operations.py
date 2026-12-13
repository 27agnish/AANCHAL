"""AppointmentBooking, SosRequest, Notification, and SyncIdempotencyLog ORM models."""

from __future__ import annotations

from datetime import datetime
from enum import Enum
from typing import TYPE_CHECKING, Any

from sqlalchemy import (
    JSON,
    Boolean,
    DateTime,
    Float,
    ForeignKey,
    Index,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.facility import HealthcareFacility
    from app.models.mother import Mother
    from app.models.user import User


class BookingStatus(str, Enum):
    CONFIRMED = "CONFIRMED"
    RESCHEDULED = "RESCHEDULED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"


class SosStatus(str, Enum):
    TRIGGERED = "TRIGGERED"
    ACKNOWLEDGED = "ACKNOWLEDGED"
    AMBULANCE_CONFIRMED = "AMBULANCE_CONFIRMED"
    RESOLVED = "RESOLVED"
    CANCELLED = "CANCELLED"


class NotificationCategory(str, Enum):
    PREGNANCY_CHECKUP = "PREGNANCY_CHECKUP"
    CHILD_VACCINATION = "CHILD_VACCINATION"
    MATERNAL_CHECKUP = "MATERNAL_CHECKUP"
    MEDICINE_REMINDER = "MEDICINE_REMINDER"
    DOCTOR_APPOINTMENT = "DOCTOR_APPOINTMENT"
    CHILD_GROWTH = "CHILD_GROWTH"
    HEALTH_ANNOUNCEMENT = "HEALTH_ANNOUNCEMENT"
    ASHA_TASK = "ASHA_TASK"


class NotificationSource(str, Enum):
    SYSTEM = "SYSTEM"
    ASHA = "ASHA"
    DOCTOR = "DOCTOR"
    ADMIN = "ADMIN"
    AI_ENGINE = "AI_ENGINE"
    ROUTING = "ROUTING"


class DeliveryChannel(str, Enum):
    IN_APP = "IN_APP"
    SMS = "SMS"
    EMAIL = "EMAIL"
    PUSH = "PUSH"


class DeliveryStatus(str, Enum):
    DELIVERED = "DELIVERED"
    MOCK_DELIVERED = "MOCK_DELIVERED"
    PENDING = "PENDING"
    FAILED = "FAILED"


class AppointmentBooking(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "appointment_bookings"
    __table_args__ = (
        Index("idx_bookings_facility_scheduled", "facility_id", "scheduled_at"),
        Index("idx_bookings_mother_status", "mother_id", "status"),
    )

    booking_token: Mapped[str] = mapped_column(String(32), unique=True, index=True, nullable=False)
    mother_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    facility_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    doctor_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    booked_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    scheduled_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=False,
    )
    time_slot_label: Mapped[str] = mapped_column(String(40), nullable=False)
    reason: Mapped[str] = mapped_column(String(240), nullable=False)
    status: Mapped[str] = mapped_column(
        String(24),
        default=BookingStatus.CONFIRMED.value,
        index=True,
        nullable=False,
    )
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)

    mother: Mapped["Mother"] = relationship("Mother", back_populates="bookings")
    facility: Mapped["HealthcareFacility"] = relationship(
        "HealthcareFacility",
        back_populates="bookings",
    )


class SosRequest(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sos_requests"
    __table_args__ = (
        Index("idx_sos_status_created", "status", "created_at"),
    )

    mother_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("mothers.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    triggered_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    facility_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("healthcare_facilities.id", ondelete="SET NULL"),
        index=True,
        nullable=True,
    )
    latitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    longitude: Mapped[float | None] = mapped_column(Float, nullable=True)
    emergency_type: Mapped[str] = mapped_column(
        String(64),
        default="MATERNAL_EMERGENCY",
        nullable=False,
    )
    symptoms: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    status: Mapped[str] = mapped_column(
        String(28),
        default=SosStatus.TRIGGERED.value,
        index=True,
        nullable=False,
    )
    # Must remain False unless explicitly confirmed by emergency coordinator/hospital
    ambulance_dispatched: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    dispatch_reference: Mapped[str | None] = mapped_column(String(64), nullable=True)
    notes: Mapped[str | None] = mapped_column(Text, nullable=True)
    acknowledged_by_user_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    mother: Mapped["Mother | None"] = relationship("Mother", back_populates="sos_requests")
    facility: Mapped["HealthcareFacility | None"] = relationship(
        "HealthcareFacility",
        back_populates="sos_requests",
    )


class Notification(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "notifications"
    __table_args__ = (
        UniqueConstraint("recipient_id", "dedupe_key", name="uq_notifications_recipient_dedupe"),
        Index("idx_notifications_recipient_read", "recipient_id", "is_read"),
    )

    recipient_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    sender_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    title: Mapped[str] = mapped_column(String(140), nullable=False)
    message: Mapped[str] = mapped_column(Text, nullable=False)
    category: Mapped[str] = mapped_column(String(40), index=True, nullable=False)
    source: Mapped[str] = mapped_column(String(24), default="SYSTEM", nullable=False)
    is_read: Mapped[bool] = mapped_column(Boolean, default=False, index=True, nullable=False)
    read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    scheduled_for: Mapped[datetime | None] = mapped_column(
        DateTime(timezone=True),
        index=True,
        nullable=True,
    )
    delivery_channel: Mapped[str] = mapped_column(
        String(16),
        default=DeliveryChannel.IN_APP.value,
        nullable=False,
    )
    delivery_status: Mapped[str] = mapped_column(
        String(24),
        default=DeliveryStatus.DELIVERED.value,
        nullable=False,
    )
    delivery_provider_meta: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
    dedupe_key: Mapped[str | None] = mapped_column(String(160), nullable=True)

    recipient: Mapped["User"] = relationship(
        "User",
        foreign_keys=[recipient_id],
        back_populates="received_notifications",
    )


class SyncIdempotencyLog(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "sync_idempotency_logs"
    __table_args__ = (
        UniqueConstraint("user_id", "client_mutation_id", name="uq_sync_user_mutation"),
    )

    user_id: Mapped[str] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="CASCADE"),
        index=True,
        nullable=False,
    )
    client_mutation_id: Mapped[str] = mapped_column(String(128), index=True, nullable=False)
    entity_type: Mapped[str] = mapped_column(String(48), nullable=False)
    entity_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False)
    response_snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSON, nullable=True)
