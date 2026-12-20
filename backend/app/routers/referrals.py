"""Referrals & Doctor Care Instructions router wired with AI Summary & Notifications."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import extract_bearer_or_cookie_token, get_current_user, require_roles
from app.core.exceptions import success_response
from app.core.i18n import resolve_request_lang, translate
from app.database.session import get_db
from app.models.mother import Mother
from app.models.operations import NotificationCategory, NotificationSource
from app.models.user import User, UserRole
from app.schemas.referral import (
    CareInstructionAckRequest,
    CareInstructionCreateRequest,
    ReferralCreateRequest,
    ReferralUpdateRequest,
)
from app.services.ai_adapter import AiEngineAdapter
from app.services.notification_adapter import NotificationAdapter
from app.services.referral_service import ReferralService

router = APIRouter(prefix="/api/referrals", tags=["Referrals & Clinical Handoff"])
care_router = APIRouter(tags=["Care Instructions"])


@router.post("", status_code=201)
async def create_referral(
    payload: ReferralCreateRequest,
    request: Request,
    current_user: User = Depends(
        require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
    db: Session = Depends(get_db),
) -> JSONResponse:
    ref_dto, deduplicated = await ReferralService.create_referral(
        db,
        current_user,
        payload,
        ai_summary_fn=AiEngineAdapter.generate_referral_summary,
    )
    lang = resolve_request_lang(request)
    if not deduplicated and ref_dto.get("assignedDoctorId"):
        token = extract_bearer_or_cookie_token(request)
        await NotificationAdapter.create_notification(
            db,
            recipient_id=ref_dto["assignedDoctorId"],
            sender_id=current_user.id,
            title=translate("REFERRAL_NEW_TITLE", lang, priority=ref_dto["priority"], mother=ref_dto.get("motherName") or "Mother"),
            message=ref_dto["triggerReason"],
            category=NotificationCategory.DOCTOR_APPOINTMENT,
            source=NotificationSource.ASHA,
            dedupe_key=f"ref-assigned-{ref_dto['id']}",
            forward_bearer_token=token,
        )

    status_code = 200 if deduplicated else 201
    return success_response(
        {"referral": ref_dto, "deduplicated": deduplicated},
        status_code=status_code,
        extra_meta={"languageCode": lang},
    )


@router.get("")
def list_referrals(
    status: str | None = Query(default=None),
    priority: str | None = Query(default=None),
    facilityId: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = ReferralService.list_referrals(
        db,
        current_user,
        status=status,
        priority=priority,
        facility_id=facilityId,
    )
    return success_response({"referrals": items, "total": len(items)})


@router.get("/{referral_id}")
def get_referral(
    referral_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    ref_dto = ReferralService.get_referral(db, referral_id, current_user)
    return success_response({"referral": ref_dto})


@router.patch("/{referral_id}")
async def update_referral(
    referral_id: str,
    payload: ReferralUpdateRequest,
    request: Request,
    current_user: User = Depends(
        require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
    db: Session = Depends(get_db),
) -> JSONResponse:
    updated = ReferralService.update_referral(db, referral_id, current_user, payload)
    token = extract_bearer_or_cookie_token(request)
    mother = db.get(Mother, updated["motherId"])
    if payload.careInstructionText and mother and mother.assigned_asha_id:
        await NotificationAdapter.create_notification(
            db,
            recipient_id=mother.assigned_asha_id,
            sender_id=current_user.id,
            title=f"Doctor Care Plan: {mother.full_name}",
            message=payload.careInstructionText,
            category=NotificationCategory.ASHA_TASK,
            source=NotificationSource.DOCTOR,
            dedupe_key=f"doc-plan-asha-{referral_id}-{len(updated.get('careInstructions', []))}",
            forward_bearer_token=token,
        )
    if payload.status in {"ACKNOWLEDGED", "ADMITTED", "RESOLVED"} and mother:
        fac_name = updated.get("targetFacilityName") or "PHC/Hospital"
        if mother.user_id and mother.user_id != current_user.id:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=mother.user_id,
                sender_id=current_user.id,
                title=f"Referral Update: {payload.status}",
                message=f"Your referral at {fac_name} is now {payload.status}.",
                category=NotificationCategory.MATERNAL_CHECKUP,
                source=NotificationSource.DOCTOR,
                dedupe_key=f"ref-status-mom-{referral_id}-{payload.status}",
                forward_bearer_token=token,
            )
        if mother.assigned_asha_id and mother.assigned_asha_id != current_user.id:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=mother.assigned_asha_id,
                sender_id=current_user.id,
                title=f"Referral {payload.status}: {mother.full_name}",
                message=f"Referral status updated to {payload.status} at {fac_name}.",
                category=NotificationCategory.ASHA_TASK,
                source=NotificationSource.DOCTOR,
                dedupe_key=f"ref-status-asha-{referral_id}-{payload.status}",
                forward_bearer_token=token,
            )
    return success_response({"referral": updated})


@router.post("/{referral_id}/instructions", status_code=201)
async def add_care_instruction(
    referral_id: str,
    payload: CareInstructionCreateRequest,
    request: Request,
    current_user: User = Depends(require_roles([UserRole.DOCTOR])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    inst = ReferralService.add_care_instruction(db, referral_id, current_user, payload)
    token = extract_bearer_or_cookie_token(request)
    mother = db.get(Mother, inst["motherId"])
    if mother:
        if mother.user_id:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=mother.user_id,
                sender_id=current_user.id,
                title="New Care Instruction from PHC Doctor",
                message=inst["instructionText"],
                category=NotificationCategory.MATERNAL_CHECKUP,
                source=NotificationSource.DOCTOR,
                dedupe_key=f"care-instr-mom-{inst['id']}",
                forward_bearer_token=token,
            )
        if mother.assigned_asha_id:
            await NotificationAdapter.create_notification(
                db,
                recipient_id=mother.assigned_asha_id,
                sender_id=current_user.id,
                title=f"PHC Care Plan for {mother.full_name}",
                message=inst["instructionText"],
                category=NotificationCategory.ASHA_TASK,
                source=NotificationSource.DOCTOR,
                dedupe_key=f"care-instr-asha-{inst['id']}",
                forward_bearer_token=token,
            )
    return success_response({"careInstruction": inst}, status_code=201)


@care_router.get("/api/mothers/{mother_id}/care-instructions")
def list_mother_care_instructions(
    mother_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = ReferralService.list_mother_care_instructions(db, mother_id, current_user)
    return success_response({"careInstructions": items, "total": len(items)})


@care_router.patch("/api/care-instructions/{instruction_id}/acknowledge")
def acknowledge_care_instruction(
    instruction_id: str,
    payload: CareInstructionAckRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = ReferralService.acknowledge_care_instruction(db, instruction_id, current_user, payload)
    return success_response({"careInstruction": item})
