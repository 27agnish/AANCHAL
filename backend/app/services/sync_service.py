"""Offline batch synchronization service with deduplication and conflict detection."""

from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.models.clinical import AncCheckup, Newborn, VaccinationRecord
from app.models.mother import Mother
from app.models.operations import AppointmentBooking, SyncIdempotencyLog
from app.models.referral import DoctorCareInstruction
from app.models.user import User
from app.schemas.checkup import CheckupCreateRequest
from app.schemas.clinical import (
    NewbornCreateRequest,
    NewbornUpdateRequest,
    VaccinationCreateRequest,
    VaccinationUpdateRequest,
)
from app.schemas.mother import MotherCreateRequest
from app.schemas.operations import BookingCreateRequest, SosCreateRequest, SyncBatchItem, SyncBatchRequest
from app.schemas.referral import CareInstructionAckRequest
from app.services.booking_sos_service import BookingService, SosService
from app.services.checkup_service import CheckupService, RiskEvaluatorFn
from app.services.clinical_service import NewbornService, VaccinationService
from app.services.mother_service import MotherService
from app.services.referral_service import ReferralService


def _ensure_utc(dt: datetime) -> datetime:
    return dt if dt.tzinfo is not None else dt.replace(tzinfo=timezone.utc)


def _check_server_conflict(
    db: Session,
    model_cls: type[Any],
    item: SyncBatchItem,
    label: str,
) -> dict[str, Any] | None:
    target_id = item.payload.get("id") or item.payload.get(f"{label}Id")
    if not target_id or item.clientUpdatedAt is None:
        return None
    existing = db.get(model_cls, str(target_id))
    if existing is None:
        return None
    server_ts = _ensure_utc(existing.updated_at)
    client_ts = _ensure_utc(item.clientUpdatedAt)
    if server_ts > client_ts:
        return {
            "clientMutationId": item.clientMutationId,
            "entityType": item.entityType,
            "status": "CONFLICT",
            "entityId": existing.id,
            "detail": f"Server {label} record is newer than offline client mutation.",
            "serverRecord": {"id": existing.id, "updatedAt": server_ts.isoformat()},
        }
    return None


class SyncService:
    """Processes queued offline mutations idempotently with explicit conflict reporting."""

    @staticmethod
    async def process_batch(
        db: Session,
        current_user: User,
        batch: SyncBatchRequest,
        *,
        ai_risk_evaluator: RiskEvaluatorFn | None = None,
    ) -> dict[str, Any]:
        results: list[dict[str, Any]] = []
        applied = 0
        duplicates = 0
        conflicts = 0
        rejected = 0

        for item in batch.items:
            existing_log = db.execute(
                select(SyncIdempotencyLog).where(
                    SyncIdempotencyLog.user_id == current_user.id,
                    SyncIdempotencyLog.client_mutation_id == item.clientMutationId,
                )
            ).scalar_one_or_none()

            if existing_log is not None:
                duplicates += 1
                results.append(
                    {
                        "clientMutationId": item.clientMutationId,
                        "entityType": item.entityType,
                        "status": "DUPLICATE",
                        "entityId": existing_log.entity_id,
                        "detail": "Mutation already synchronized earlier (idempotent replay).",
                        "serverRecord": existing_log.response_snapshot,
                    }
                )
                continue

            try:
                if item.entityType == "mother":
                    conflict = _check_server_conflict(db, Mother, item, "mother")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue

                    req = MotherCreateRequest.model_validate(
                        {**item.payload, "clientRecordId": item.payload.get("clientRecordId") or item.clientMutationId}
                    )
                    mother_dto, was_dup = MotherService.create_mother(db, current_user, req)
                    status = "DUPLICATE" if was_dup else "APPLIED"
                    entity_id = mother_dto["id"]
                    snapshot = mother_dto

                elif item.entityType == "checkup":
                    conflict = _check_server_conflict(db, AncCheckup, item, "checkup")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue

                    req = CheckupCreateRequest.model_validate(
                        {
                            **item.payload,
                            "syncedFromOffline": True,
                            "idempotencyKey": item.payload.get("idempotencyKey") or item.clientMutationId,
                        }
                    )
                    checkup_dto, was_dup, auto_ref_id = await CheckupService.create_checkup(
                        db,
                        current_user,
                        req,
                        ai_risk_evaluator=ai_risk_evaluator,
                    )
                    status = "DUPLICATE" if was_dup else "APPLIED"
                    entity_id = checkup_dto["id"]
                    snapshot = {**checkup_dto, "autoReferralId": auto_ref_id}

                elif item.entityType == "sos":
                    req = SosCreateRequest.model_validate(item.payload)
                    sos_dto = SosService.create_sos(db, current_user, req)
                    status = "APPLIED"
                    entity_id = sos_dto["id"]
                    snapshot = sos_dto

                elif item.entityType == "booking":
                    conflict = _check_server_conflict(db, AppointmentBooking, item, "booking")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue
                    req = BookingCreateRequest.model_validate(item.payload)
                    booking_dto = BookingService.create_booking(db, current_user, req)
                    status = "APPLIED"
                    entity_id = booking_dto["id"]
                    snapshot = booking_dto

                elif item.entityType == "newborn":
                    conflict = _check_server_conflict(db, Newborn, item, "newborn")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue
                    target_id = item.payload.get("id") or item.payload.get("newbornId")
                    if target_id:
                        req_upd = NewbornUpdateRequest.model_validate(item.payload)
                        nb_dto = NewbornService.update_newborn(db, str(target_id), current_user, req_upd)
                    else:
                        req_new = NewbornCreateRequest.model_validate(item.payload)
                        nb_dto = NewbornService.create_newborn(db, current_user, req_new)
                    status = "APPLIED"
                    entity_id = nb_dto["id"]
                    snapshot = nb_dto

                elif item.entityType == "vaccination":
                    conflict = _check_server_conflict(db, VaccinationRecord, item, "vaccination")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue
                    target_id = item.payload.get("id") or item.payload.get("vaccinationId")
                    if target_id:
                        req_upd = VaccinationUpdateRequest.model_validate(item.payload)
                        vax_dto = VaccinationService.update_vaccination(db, str(target_id), current_user, req_upd)
                    else:
                        req_new = VaccinationCreateRequest.model_validate(item.payload)
                        vax_dto = VaccinationService.create_vaccination(db, current_user, req_new)
                    status = "APPLIED"
                    entity_id = vax_dto["id"]
                    snapshot = vax_dto

                elif item.entityType == "care_instruction_ack":
                    conflict = _check_server_conflict(db, DoctorCareInstruction, item, "instruction")
                    if conflict is not None:
                        conflicts += 1
                        results.append(conflict)
                        continue
                    inst_id = item.payload.get("instructionId") or item.payload.get("id")
                    if not inst_id:
                        raise ApiError(400, "MISSING_INSTRUCTION_ID", "instructionId is required.")
                    req_ack = CareInstructionAckRequest.model_validate(item.payload)
                    inst_dto = ReferralService.acknowledge_care_instruction(db, str(inst_id), current_user, req_ack)
                    status = "APPLIED"
                    entity_id = inst_dto["id"]
                    snapshot = inst_dto

                else:
                    raise ApiError(400, "UNSUPPORTED_ENTITY", f"Unsupported entityType: {item.entityType}")

                db.add(
                    SyncIdempotencyLog(
                        user_id=current_user.id,
                        client_mutation_id=item.clientMutationId,
                        entity_type=item.entityType,
                        entity_id=entity_id,
                        status=status,
                        response_snapshot=snapshot,
                    )
                )
                db.flush()

                if status == "DUPLICATE":
                    duplicates += 1
                else:
                    applied += 1

                results.append(
                    {
                        "clientMutationId": item.clientMutationId,
                        "entityType": item.entityType,
                        "status": status,
                        "entityId": entity_id,
                        "detail": "Synchronized successfully." if status == "APPLIED" else "Duplicate skipped.",
                        "serverRecord": snapshot,
                    }
                )
            except ApiError as exc:
                rejected += 1
                results.append(
                    {
                        "clientMutationId": item.clientMutationId,
                        "entityType": item.entityType,
                        "status": "REJECTED",
                        "entityId": None,
                        "detail": exc.message,
                        "serverRecord": None,
                    }
                )
            except Exception:
                rejected += 1
                results.append(
                    {
                        "clientMutationId": item.clientMutationId,
                        "entityType": item.entityType,
                        "status": "REJECTED",
                        "entityId": None,
                        "detail": "Invalid offline payload structure.",
                        "serverRecord": None,
                    }
                )

        return {
            "total": len(batch.items),
            "applied": applied,
            "duplicates": duplicates,
            "conflicts": conflicts,
            "rejected": rejected,
            "results": results,
        }


# Reference kept for static inspection
_MOTHER_REF = Mother
