"""Appointment bookings and Emergency SOS request services."""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from sqlalchemy import or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ApiError
from app.database.base import utc_now
from app.models.facility import HealthcareFacility, Hospital
from app.models.mother import Mother
from app.models.operations import AppointmentBooking, BookingStatus, SosRequest, SosStatus
from app.models.user import User, UserRole
from app.schemas.operations import (
    BookingCreateRequest,
    BookingUpdateRequest,
    SosCreateRequest,
    SosUpdateRequest,
)
from app.services.mother_service import assert_mother_access
from app.utils.geo import haversine_km


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def booking_to_dict(b: AppointmentBooking) -> dict[str, Any]:
    return {
        "id": b.id,
        "bookingToken": b.booking_token,
        "motherId": b.mother_id,
        "motherName": b.mother.full_name if b.mother else None,
        "facilityId": b.facility_id,
        "facilityName": b.facility.name if b.facility else None,
        "doctorId": b.doctor_id,
        "scheduledAt": _iso(b.scheduled_at) or "",
        "timeSlotLabel": b.time_slot_label,
        "reason": b.reason,
        "status": b.status,
        "notes": b.notes,
        "createdAt": _iso(b.created_at) or "",
        "updatedAt": _iso(b.updated_at) or "",
    }


def sos_to_dict(s: SosRequest) -> dict[str, Any]:
    return {
        "id": s.id,
        "motherId": s.mother_id,
        "triggeredByUserId": s.triggered_by_user_id,
        "facilityId": s.facility_id,
        "facilityName": s.facility.name if s.facility else None,
        "latitude": s.latitude,
        "longitude": s.longitude,
        "emergencyType": s.emergency_type,
        "symptoms": list(s.symptoms or []),
        "status": s.status,
        "ambulanceDispatched": s.ambulance_dispatched,
        "dispatchReference": s.dispatch_reference,
        "statusDisclaimer": (
            "Emergency SOS logged. Ambulance dispatch is marked true only after coordinator confirmation."
        ),
        "notes": s.notes,
        "acknowledgedByUserId": s.acknowledged_by_user_id,
        "acknowledgedAt": _iso(s.acknowledged_at),
        "createdAt": _iso(s.created_at) or "",
        "updatedAt": _iso(s.updated_at) or "",
    }


class BookingService:
    """Appointment booking management with double-booking prevention and RBAC."""

    @staticmethod
    def create_booking(
        db: Session,
        current_user: User,
        payload: BookingCreateRequest,
    ) -> dict[str, Any]:
        mother = assert_mother_access(db, payload.motherId, current_user)
        facility = db.get(HealthcareFacility, payload.facilityId)
        if facility is None or not facility.is_active:
            raise ApiError(404, "FACILITY_NOT_FOUND", "Selected healthcare facility was not found.")

        duplicate = db.execute(
            select(AppointmentBooking).where(
                AppointmentBooking.mother_id == mother.id,
                AppointmentBooking.facility_id == facility.id,
                AppointmentBooking.scheduled_at == payload.scheduledAt,
                AppointmentBooking.time_slot_label == payload.timeSlotLabel.strip(),
                AppointmentBooking.status.in_(
                    [BookingStatus.CONFIRMED.value, BookingStatus.RESCHEDULED.value]
                ),
            )
        ).scalar_one_or_none()
        if duplicate is not None:
            raise ApiError(
                409,
                "DUPLICATE_BOOKING",
                "An active booking already exists for this mother, facility, and slot.",
            )

        booking = AppointmentBooking(
            booking_token=f"APT-{secrets.randbelow(9000) + 1000}-{secrets.token_hex(2).upper()}",
            mother_id=mother.id,
            facility_id=facility.id,
            doctor_id=payload.doctorId,
            booked_by_user_id=current_user.id,
            scheduled_at=payload.scheduledAt,
            time_slot_label=payload.timeSlotLabel.strip(),
            reason=payload.reason.strip(),
            status=BookingStatus.CONFIRMED.value,
            notes=payload.notes,
        )
        db.add(booking)
        db.flush()

        loaded = (
            db.execute(
                select(AppointmentBooking)
                .options(selectinload(AppointmentBooking.mother), selectinload(AppointmentBooking.facility))
                .where(AppointmentBooking.id == booking.id)
            )
            .scalar_one()
        )
        return booking_to_dict(loaded)

    @staticmethod
    def list_bookings(
        db: Session,
        current_user: User,
        *,
        status: str | None = None,
        facility_id: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(AppointmentBooking).options(
            selectinload(AppointmentBooking.mother),
            selectinload(AppointmentBooking.facility),
        )
        if current_user.role == UserRole.MOTHER.value:
            stmt = stmt.join(Mother).where(
                or_(
                    Mother.user_id == current_user.id,
                    Mother.mobile_number == current_user.mobile_number,
                )
            )
        elif current_user.role == UserRole.ASHA.value:
            stmt = stmt.join(Mother).where(
                or_(
                    AppointmentBooking.booked_by_user_id == current_user.id,
                    Mother.assigned_asha_id == current_user.id,
                )
            )

        if status:
            stmt = stmt.where(AppointmentBooking.status == status.upper())
        if facility_id:
            stmt = stmt.where(AppointmentBooking.facility_id == facility_id)

        rows = db.execute(stmt.order_by(AppointmentBooking.scheduled_at.asc())).scalars().all()
        return [booking_to_dict(b) for b in rows]

    @staticmethod
    def update_booking(
        db: Session,
        booking_id: str,
        current_user: User,
        payload: BookingUpdateRequest,
    ) -> dict[str, Any]:
        booking = (
            db.execute(
                select(AppointmentBooking)
                .options(selectinload(AppointmentBooking.mother), selectinload(AppointmentBooking.facility))
                .where(AppointmentBooking.id == booking_id)
            )
            .scalar_one_or_none()
        )
        if booking is None:
            raise ApiError(404, "BOOKING_NOT_FOUND", "Booking was not found.")
        assert_mother_access(db, booking.mother_id, current_user)

        if payload.status == BookingStatus.COMPLETED.value and current_user.role not in {
            UserRole.DOCTOR.value,
            UserRole.ADMIN.value,
        }:
            raise ApiError(403, "FORBIDDEN", "Only clinic staff can mark a booking as COMPLETED.")

        next_scheduled = payload.scheduledAt if payload.scheduledAt is not None else booking.scheduled_at
        next_slot = payload.timeSlotLabel.strip() if payload.timeSlotLabel is not None else booking.time_slot_label
        next_status = payload.status if payload.status is not None else booking.status

        if next_status in {BookingStatus.CONFIRMED.value, BookingStatus.RESCHEDULED.value} and (
            payload.scheduledAt is not None or payload.timeSlotLabel is not None
        ):
            conflict = db.execute(
                select(AppointmentBooking).where(
                    AppointmentBooking.id != booking.id,
                    AppointmentBooking.mother_id == booking.mother_id,
                    AppointmentBooking.facility_id == booking.facility_id,
                    AppointmentBooking.scheduled_at == next_scheduled,
                    AppointmentBooking.time_slot_label == next_slot,
                    AppointmentBooking.status.in_(
                        [BookingStatus.CONFIRMED.value, BookingStatus.RESCHEDULED.value]
                    ),
                )
            ).scalar_one_or_none()
            if conflict is not None:
                raise ApiError(
                    409,
                    "DUPLICATE_BOOKING",
                    "An active booking already exists for this mother, facility, and rescheduled slot.",
                )

        if payload.scheduledAt is not None:
            booking.scheduled_at = payload.scheduledAt
        if payload.timeSlotLabel is not None:
            booking.time_slot_label = next_slot
        if payload.notes is not None:
            booking.notes = payload.notes
        if payload.status is not None:
            booking.status = payload.status

        db.flush()
        return booking_to_dict(booking)


class SosService:
    """Emergency SOS logging without false ambulance-dispatch claims."""

    @staticmethod
    def create_sos(
        db: Session,
        current_user: User,
        payload: SosCreateRequest,
    ) -> dict[str, Any]:
        mother_id = payload.motherId
        if mother_id is not None:
            assert_mother_access(db, mother_id, current_user)
        elif current_user.role == UserRole.MOTHER.value:
            own_mother = db.execute(
                select(Mother).where(
                    or_(
                        Mother.user_id == current_user.id,
                        Mother.mobile_number == current_user.mobile_number,
                    )
                )
            ).scalar_one_or_none()
            if own_mother is not None:
                mother_id = own_mother.id

        facility_id = payload.facilityId
        if facility_id is not None:
            if db.get(HealthcareFacility, facility_id) is None:
                raise ApiError(404, "FACILITY_NOT_FOUND", "Target emergency facility not found.")
        elif payload.latitude is not None and payload.longitude is not None:
            emergency_facs = (
                db.execute(
                    select(HealthcareFacility).where(
                        HealthcareFacility.is_active.is_(True),
                        HealthcareFacility.is_emergency_capable.is_(True),
                    )
                )
                .scalars()
                .all()
            )
            if emergency_facs:
                nearest = min(
                    emergency_facs,
                    key=lambda f: haversine_km(
                        payload.latitude,  # type: ignore[arg-type]
                        payload.longitude,  # type: ignore[arg-type]
                        f.latitude,
                        f.longitude,
                    ),
                )
                facility_id = nearest.id

        sos = SosRequest(
            mother_id=mother_id,
            triggered_by_user_id=current_user.id,
            facility_id=facility_id,
            latitude=payload.latitude,
            longitude=payload.longitude,
            emergency_type=payload.emergencyType.strip().upper(),
            symptoms=[s.strip() for s in payload.symptoms if s and s.strip()],
            status=SosStatus.TRIGGERED.value,
            ambulance_dispatched=False,  # Never claim dispatched without confirmation
            notes=payload.notes,
        )
        db.add(sos)
        db.flush()

        loaded = (
            db.execute(
                select(SosRequest)
                .options(selectinload(SosRequest.facility))
                .where(SosRequest.id == sos.id)
            )
            .scalar_one()
        )
        return sos_to_dict(loaded)

    @staticmethod
    def list_sos(db: Session, current_user: User) -> list[dict[str, Any]]:
        stmt = select(SosRequest).options(selectinload(SosRequest.facility))
        if current_user.role == UserRole.MOTHER.value:
            stmt = stmt.where(SosRequest.triggered_by_user_id == current_user.id)
        elif current_user.role == UserRole.ASHA.value:
            stmt = stmt.where(SosRequest.triggered_by_user_id == current_user.id)
        rows = db.execute(stmt.order_by(SosRequest.created_at.desc())).scalars().all()
        return [sos_to_dict(s) for s in rows]

    @staticmethod
    def update_sos(
        db: Session,
        sos_id: str,
        current_user: User,
        payload: SosUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role not in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            raise ApiError(
                403,
                "FORBIDDEN",
                "Only Doctors or Hospital Administrators can acknowledge or dispatch SOS requests.",
            )
        sos = (
            db.execute(
                select(SosRequest)
                .options(selectinload(SosRequest.facility))
                .where(SosRequest.id == sos_id)
            )
            .scalar_one_or_none()
        )
        if sos is None:
            raise ApiError(404, "SOS_NOT_FOUND", "SOS request was not found.")

        sos.status = payload.status
        if payload.ambulanceDispatched is True:
            if not payload.dispatchReference:
                raise ApiError(
                    400,
                    "DISPATCH_REFERENCE_REQUIRED",
                    "A confirmed ambulance dispatch reference is required.",
                )
            sos.ambulance_dispatched = True
            sos.dispatch_reference = payload.dispatchReference.strip()
        elif payload.ambulanceDispatched is False:
            sos.ambulance_dispatched = False

        if payload.notes is not None:
            sos.notes = payload.notes
        if sos.acknowledged_at is None:
            sos.acknowledged_by_user_id = current_user.id
            sos.acknowledged_at = utc_now()
        db.flush()
        return sos_to_dict(sos)

    @staticmethod
    def select_responders(db: Session, facility_id: str | None) -> list[User]:
        """Prioritize target facility hospital admin & nearby district doctors before general staff."""
        selected: list[User] = []
        seen_ids: set[str] = set()
        facility = db.get(HealthcareFacility, facility_id) if facility_id else None

        if facility is not None:
            hosp = db.execute(select(Hospital).where(Hospital.facility_id == facility.id)).scalar_one_or_none()
            if hosp and hosp.admin_user_id:
                admin_user = db.get(User, hosp.admin_user_id)
                if admin_user and admin_user.is_active and admin_user.id not in seen_ids:
                    selected.append(admin_user)
                    seen_ids.add(admin_user.id)

        all_staff = (
            db.execute(
                select(User).where(
                    User.role.in_([UserRole.DOCTOR.value, UserRole.ADMIN.value]),
                    User.is_active.is_(True),
                )
            )
            .scalars()
            .all()
        )
        if facility is not None:
            area_tokens = [facility.village_or_city.lower(), facility.district.lower()]
            for staff in all_staff:
                if staff.id in seen_ids:
                    continue
                loc = (staff.village_or_location or "").lower()
                if any(tok and tok in loc for tok in area_tokens):
                    selected.append(staff)
                    seen_ids.add(staff.id)

        for staff in all_staff:
            if staff.id not in seen_ids:
                selected.append(staff)
                seen_ids.add(staff.id)
            if len(selected) >= 5:
                break
        return selected[:5]
