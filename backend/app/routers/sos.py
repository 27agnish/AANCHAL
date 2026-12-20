"""Emergency SOS router wired with NotificationAdapter."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user, require_roles
from app.core.exceptions import success_response
from app.core.i18n import resolve_request_lang, translate
from app.core.rate_limiter import rate_limiter, resolve_client_ip
from app.database.session import get_db
from app.models.mother import Mother
from app.models.operations import NotificationCategory, NotificationSource
from app.models.user import User, UserRole
from app.schemas.operations import SosCreateRequest, SosUpdateRequest
from app.services.booking_sos_service import SosService
from app.services.notification_adapter import NotificationAdapter

router = APIRouter(prefix="/api/sos", tags=["Emergency SOS"])


@router.post("", status_code=201)
async def create_sos(
    payload: SosCreateRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    rate_limiter.check_and_record("sos_trigger", f"{current_user.id}:{resolve_client_ip(request)}", limit=20, window_seconds=300)
    sos = SosService.create_sos(db, current_user, payload)
    lang = resolve_request_lang(request)
    sos_title = translate("SOS_ALERT_TITLE", lang, emergencyType=sos["emergencyType"])
    sos_body = translate("SOS_ALERT_BODY", lang, facility=sos.get("facilityName") or "PHC")

    token = extract_bearer_or_cookie_token(request)
    responders = SosService.select_responders(db, sos.get("facilityId"))
    for responder in responders:
        await NotificationAdapter.create_notification(
            db,
            recipient_id=responder.id,
            sender_id=current_user.id,
            title=sos_title,
            message=sos_body,
            category=NotificationCategory.MATERNAL_CHECKUP,
            source=NotificationSource.ROUTING,
            dedupe_key=f"sos-alert-{sos['id']}-{responder.id}",
            forward_bearer_token=token,
        )

    return success_response(
        {"sos": sos},
        status_code=201,
        extra_meta={"languageCode": lang, "localizedMessage": sos_body},
    )


@router.get("")
def list_sos(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = SosService.list_sos(db, current_user)
    return success_response({"sosRequests": items, "total": len(items)})


@router.patch("/{sos_id}")
async def update_sos(
    sos_id: str,
    payload: SosUpdateRequest,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    updated = SosService.update_sos(db, sos_id, current_user, payload)
    if updated["status"] in {"ACKNOWLEDGED", "AMBULANCE_CONFIRMED"}:
        token = extract_bearer_or_cookie_token(request)
        recipients: set[str] = set()
        if updated.get("triggeredByUserId"):
            recipients.add(str(updated["triggeredByUserId"]))
        if updated.get("motherId"):
            mother = db.get(Mother, updated["motherId"])
            if mother:
                if mother.user_id:
                    recipients.add(mother.user_id)
                if mother.assigned_asha_id:
                    recipients.add(mother.assigned_asha_id)

        title = (
            f"Ambulance Dispatched ({updated['dispatchReference']})"
            if updated.get("ambulanceDispatched") and updated.get("dispatchReference")
            else f"Emergency SOS {updated['status']}"
        )
        msg = (
            f"SOS handled by {updated.get('facilityName') or 'nearest facility'}. Status: {updated['status']}."
        )
        for uid in recipients:
            if uid == current_user.id:
                continue
            await NotificationAdapter.create_notification(
                db,
                recipient_id=uid,
                sender_id=current_user.id,
                title=title,
                message=msg,
                category=NotificationCategory.MATERNAL_CHECKUP,
                source=NotificationSource.ROUTING,
                dedupe_key=f"sos-upd-{sos_id}-{updated['status']}-{uid}",
                forward_bearer_token=token,
            )
    return success_response({"sos": updated})
