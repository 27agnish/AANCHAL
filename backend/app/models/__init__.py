"""Export all SQLAlchemy ORM models so Base.metadata registers every table."""

from app.models.clinical import AncCheckup, Newborn, VaccinationRecord, VaccinationStatus
from app.models.facility import BedType, FacilityType, HealthcareFacility, Hospital, HospitalBed
from app.models.mother import Mother, PregnancyRecord, PregnancyStatus, RiskLevel
from app.models.operations import (
    AppointmentBooking,
    BookingStatus,
    DeliveryChannel,
    DeliveryStatus,
    Notification,
    NotificationCategory,
    NotificationSource,
    SosRequest,
    SosStatus,
    SyncIdempotencyLog,
)
from app.models.referral import DoctorCareInstruction, Referral, ReferralStatus
from app.models.user import User, UserRole

__all__ = [
    "AncCheckup",
    "AppointmentBooking",
    "BedType",
    "BookingStatus",
    "DeliveryChannel",
    "DeliveryStatus",
    "DoctorCareInstruction",
    "FacilityType",
    "HealthcareFacility",
    "Hospital",
    "HospitalBed",
    "Mother",
    "Newborn",
    "Notification",
    "NotificationCategory",
    "NotificationSource",
    "PregnancyRecord",
    "PregnancyStatus",
    "Referral",
    "ReferralStatus",
    "RiskLevel",
    "SosRequest",
    "SosStatus",
    "SyncIdempotencyLog",
    "User",
    "UserRole",
    "VaccinationRecord",
    "VaccinationStatus",
]
