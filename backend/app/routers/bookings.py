"""Appointment bookings router wired with NotificationAdapter."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user
from app.core.exceptions import success_response
from app.database.session import get_db
from app.models.mother import Mother
from app.models.operations import NotificationCategory, NotificationSource
from app.models.user import User
from app.schemas.operations import BookingCreateRequest, BookingUpdateRequest
from app.services.booking_sos_service import BookingService
from app.services.notification_adapter import NotificationAdapter

router = APIRouter(prefix="/api/bookings", tags=["Bookings"])


@router.post("", status_code=201)
async def create_booking(
    payload: BookingCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    booking = BookingService.create_booking(db, current_user, payload)
    mother = db.get(Mother, booking["motherId"])
    if mother and mother.user_id:
        await NotificationAdapter.create_notification(
            db,
            recipient_id=mother.user_id,
            sender_id=current_user.id,
            title=f"Appointment Confirmed ({booking['bookingToken']})",
            message=f"Scheduled at {booking.get('facilityName') or 'PHC'} ({booking['timeSlotLabel']}).",
            category=NotificationCategory.DOCTOR_APPOINTMENT,
            source=NotificationSource.SYSTEM,
            dedupe_key=f"booking-{booking['id']}",
            forward_bearer_token=extract_bearer_or_cookie_token(request),
        )
    return success_response({"booking": booking}, status_code=201)


@router.get("")
def list_bookings(
    status: str | None = Query(default=None),
    facilityId: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = BookingService.list_bookings(db, current_user, status=status, facility_id=facilityId)
    return success_response({"bookings": items, "total": len(items)})


@router.patch("/{booking_id}")
def update_booking(
    booking_id: str,
    payload: BookingUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    updated = BookingService.update_booking(db, booking_id, current_user, payload)
    return success_response({"booking": updated})
