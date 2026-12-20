"""ANC checkups router integrated with AI Engine risk scoring & alert notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user, require_roles
from app.core.exceptions import success_response
from app.core.i18n import resolve_request_lang, translate
from app.database.session import get_db
from app.models.facility import HealthcareFacility
from app.models.mother import Mother
from app.models.operations import NotificationCategory, NotificationSource
from app.models.user import User, UserRole
from app.schemas.checkup import CheckupCreateRequest
from app.services.ai_adapter import AiEngineAdapter
from app.services.checkup_service import CheckupService
from app.services.notification_adapter import NotificationAdapter

router = APIRouter(prefix="/api/checkups", tags=["ANC Checkups"])


@router.post("", status_code=201)
async def create_checkup(
    payload: CheckupCreateRequest,
    request: Request,
    current_user: User = Depends(
        require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
    db: Session = Depends(get_db),
) -> JSONResponse:
    checkup_dto, deduplicated, auto_ref_id = await CheckupService.create_checkup(
        db,
        current_user,
        payload,
        ai_risk_evaluator=AiEngineAdapter.evaluate_risk_score,
    )
    mother = db.get(Mother, payload.motherId)
    lang = resolve_request_lang(request)
    if not deduplicated and checkup_dto["aiRiskLevel"] == "URGENT":
        token = extract_bearer_or_cookie_token(request)
        if mother and mother.user_id:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=mother.user_id,
                sender_id=current_user.id,
                title=translate("CHECKUP_URGENT_TITLE", lang),
                message=translate("CHECKUP_URGENT_BODY", lang),
                category=NotificationCategory.MATERNAL_CHECKUP,
                source=NotificationSource.AI_ENGINE,
                dedupe_key=f"urgent-chk-mom-{checkup_dto['id']}",
                forward_bearer_token=token,
            )
        doctors = (
            db.execute(select(User).where(User.role == UserRole.DOCTOR.value, User.is_active.is_(True)))
            .scalars()
            .all()
        )
        facility = db.get(HealthcareFacility, payload.targetFacilityId) if payload.targetFacilityId else None
        area_tokens = [
            tok.strip().lower()
            for tok in [
                mother.village if mother else None,
                mother.district if mother else None,
                facility.village_or_city if facility else None,
                facility.district if facility else None,
            ]
            if tok and tok.strip()
        ]
        prioritized = [
            d for d in doctors if any(tok in (d.village_or_location or "").lower() for tok in area_tokens)
        ]
        targeted_doctors = prioritized + [d for d in doctors if d not in prioritized]
        for doc in targeted_doctors[:5]:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=doc.id,
                sender_id=current_user.id,
                title=f"Urgent Referral Alert: {mother.full_name if mother else 'Patient'}",
                message=f"AI screening flagged URGENT checkup (BP {payload.systolicBp:.0f}/{payload.diastolicBp:.0f}, Hb {payload.hemoglobinGdl:.1f}).",
                category=NotificationCategory.DOCTOR_APPOINTMENT,
                source=NotificationSource.AI_ENGINE,
                dedupe_key=f"urgent-chk-doc-{checkup_dto['id']}-{doc.id}",
                forward_bearer_token=token,
            )

    status_code = 200 if deduplicated else 201
    return success_response(
        {
            "checkup": checkup_dto,
            "deduplicated": deduplicated,
            "autoReferralId": auto_ref_id,
        },
        status_code=status_code,
    )


@router.get("/{mother_id}")
def list_mother_checkups(
    mother_id: str,
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = CheckupService.list_checkups(db, mother_id, current_user, limit=limit)
    return success_response({"checkups": items, "total": len(items)})


@router.get("/{mother_id}/history")
def get_mother_checkup_history(
    mother_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    history = CheckupService.get_checkup_history(db, mother_id, current_user)
    return success_response(history)
