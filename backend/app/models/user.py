"""User ORM model aligned with maternal-child-healthcare Auth & RBAC contract."""

from __future__ import annotations

from enum import Enum
from typing import TYPE_CHECKING

from sqlalchemy import Boolean, ForeignKey, Index, Integer, String
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base, TimestampMixin, UUIDPrimaryKeyMixin

if TYPE_CHECKING:
    from app.models.mother import Mother
    from app.models.operations import Notification


class UserRole(str, Enum):
    MOTHER = "MOTHER"
    ASHA = "ASHA"
    DOCTOR = "DOCTOR"
    ADMIN = "ADMIN"


class User(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "users"
    __table_args__ = (
        Index("idx_users_role_village", "role", "village_or_location"),
    )

    full_name: Mapped[str] = mapped_column(String(100), nullable=False)
    mobile_number: Mapped[str] = mapped_column(String(15), unique=True, index=True, nullable=False)
    email: Mapped[str | None] = mapped_column(String(254), unique=True, index=True, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[str] = mapped_column(String(20), index=True, nullable=False)
    village_or_location: Mapped[str] = mapped_column(String(120), index=True, nullable=False)
    assigned_asha_id: Mapped[str | None] = mapped_column(
        String(36),
        ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True,
    )
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    token_version: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    mother_profile: Mapped["Mother | None"] = relationship(
        "Mother",
        foreign_keys="Mother.user_id",
        back_populates="user",
        uselist=False,
    )
    assigned_mothers: Mapped[list["Mother"]] = relationship(
        "Mother",
        foreign_keys="Mother.assigned_asha_id",
        back_populates="assigned_asha",
    )
    received_notifications: Mapped[list["Notification"]] = relationship(
        "Notification",
        foreign_keys="Notification.recipient_id",
        back_populates="recipient",
        cascade="all, delete-orphan",
    )
