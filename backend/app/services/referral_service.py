"""Referral management, AI handoff summary adapter hook, and Doctor care instructions."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Awaitable, Callable

from sqlalchemy import case, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ApiError
from app.database.base import utc_now
from app.models.clinical import AncCheckup
from app.models.facility import HealthcareFacility
from app.models.mother import Mother
from app.models.referral import DoctorCareInstruction, Referral, ReferralStatus
from app.models.user import User, UserRole
from app.schemas.referral import (
    CareInstructionAckRequest,
    CareInstructionCreateRequest,
    ReferralCreateRequest,
    ReferralUpdateRequest,
)
from app.services.mother_service import assert_mother_access
from app.utils.geo import haversine_km

ReferralSummaryFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any] | None]]


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def instruction_to_dict(inst: DoctorCareInstruction) -> dict[str, Any]:
    return {
        "id": inst.id,
        "referralId": inst.referral_id,
        "motherId": inst.mother_id,
        "doctorId": inst.doctor_id,
        "instructionText": inst.instruction_text,
        "followUpWithinHours": inst.follow_up_within_hours,
        "approvedByClinician": inst.approved_by_clinician,
        "acknowledgedByAshaAt": _iso(inst.acknowledged_by_asha_at),
        "acknowledgedByMotherAt": _iso(inst.acknowledged_by_mother_at),
        "createdAt": _iso(inst.created_at) or "",
        "updatedAt": _iso(inst.updated_at) or "",
    }


def referral_to_dict(ref: Referral) -> dict[str, Any]:
    return {
        "id": ref.id,
        "motherId": ref.mother_id,
        "motherName": ref.mother.full_name if ref.mother else None,
        "checkupId": ref.checkup_id,
        "referredByUserId": ref.referred_by_user_id,
        "assignedDoctorId": ref.assigned_doctor_id,
        "targetFacilityId": ref.target_facility_id,
        "targetFacilityName": ref.target_facility.name if ref.target_facility else None,
        "priority": ref.priority,
        "status": ref.status,
        "triggerReason": ref.trigger_reason,
        "aiRiskScore": ref.ai_risk_score,
        "aiHandoffBullets": ref.ai_handoff_bullets,
        "aiFormattedBrief": ref.ai_formatted_brief,
        "aiSource": ref.ai_source,
        "aiClinicalDisclaimer": ref.ai_clinical_disclaimer,
        "ashaNotes": ref.asha_notes,
        "distanceKm": ref.distance_km,
        "acknowledgedAt": _iso(ref.acknowledged_at),
        "resolvedAt": _iso(ref.resolved_at),
        "careInstructions": [instruction_to_dict(i) for i in (ref.care_instructions or [])],
        "createdAt": _iso(ref.created_at) or "",
        "updatedAt": _iso(ref.updated_at) or "",
    }


class ReferralService:
    """Manages clinical referrals and clinician-only care instructions."""

    @staticmethod
    async def create_referral(
        db: Session,
        current_user: User,
        payload: ReferralCreateRequest,
        *,
        ai_summary_fn: ReferralSummaryFn | None = None,
    ) -> tuple[dict[str, Any], bool]:
        if current_user.role not in {
            UserRole.ASHA.value,
            UserRole.DOCTOR.value,
            UserRole.ADMIN.value,
        }:
            raise ApiError(403, "FORBIDDEN", "Only ASHA workers, doctors, or admins can create referrals.")

        mother = assert_mother_access(db, payload.motherId, current_user)

        if payload.idempotencyKey:
            existing = (
                db.execute(
                    select(Referral)
                    .options(
                        selectinload(Referral.mother),
                        selectinload(Referral.target_facility),
                        selectinload(Referral.care_instructions),
                    )
                    .where(Referral.idempotency_key == payload.idempotencyKey)
                )
                .scalar_one_or_none()
            )
            if existing is not None:
                return referral_to_dict(existing), True

        facility: HealthcareFacility | None = None
        target_facility_id = payload.targetFacilityId
        if target_facility_id:
            facility = db.get(HealthcareFacility, target_facility_id)
            if facility is None:
                raise ApiError(404, "FACILITY_NOT_FOUND", "Target healthcare facility not found.")
        elif mother.latitude is not None and mother.longitude is not None:
            active_facs = (
                db.execute(
                    select(HealthcareFacility).where(HealthcareFacility.is_active.is_(True))
                )
                .scalars()
                .all()
            )
            emergency_only = [f for f in active_facs if f.is_emergency_capable]
            pool = emergency_only or active_facs
            if pool:
                facility = min(
                    pool,
                    key=lambda f: haversine_km(
                        mother.latitude,  # type: ignore[arg-type]
                        mother.longitude,  # type: ignore[arg-type]
                        f.latitude,
                        f.longitude,
                    ),
                )
                target_facility_id = facility.id

        distance_km: float | None = None
        if (
            facility is not None
            and mother.latitude is not None
            and mother.longitude is not None
        ):
            distance_km = haversine_km(
                mother.latitude,
                mother.longitude,
                facility.latitude,
                facility.longitude,
            )

        checkup: AncCheckup | None = None
        if payload.checkupId:
            checkup = db.get(AncCheckup, payload.checkupId)
            if checkup is None or checkup.mother_id != mother.id:
                raise ApiError(404, "CHECKUP_NOT_FOUND", "Referenced checkup not found for mother.")
        else:
            checkup = (
                db.execute(
                    select(AncCheckup)
                    .where(AncCheckup.mother_id == mother.id)
                    .order_by(AncCheckup.visited_at.desc())
                    .limit(1)
                )
                .scalar_one_or_none()
            )

        ai_summary: dict[str, Any] | None = None
        if ai_summary_fn is not None and checkup is not None:
            prior_visits = (
                db.execute(
                    select(AncCheckup)
                    .where(AncCheckup.mother_id == mother.id, AncCheckup.id != checkup.id)
                    .order_by(AncCheckup.visited_at.asc())
                )
                .scalars()
                .all()
            )
            active_preg = mother.pregnancies[0] if mother.pregnancies else None
            ai_summary = await ai_summary_fn(
                {
                    "patientId": mother.id,
                    "patientDemographics": {
                        "ageYears": mother.age_years,
                        "gravida": active_preg.gravida if active_preg else None,
                        "para": active_preg.para if active_preg else None,
                        "village": mother.village,
                        "block": mother.block,
                        "preferredLanguage": mother.preferred_language,
                    },
                    "gestationalWeeks": checkup.gestational_weeks,
                    "currentVitals": {
                        "systolicBp": checkup.systolic_bp,
                        "diastolicBp": checkup.diastolic_bp,
                        "hemoglobinGdl": checkup.hemoglobin_gdl,
                        "weightKg": checkup.weight_kg,
                        "heartRateBpm": checkup.heart_rate_bpm,
                    },
                    "dangerSigns": list(checkup.danger_signs or []),
                    "ashaNotes": payload.ashaNotes or checkup.asha_notes,
                    "previousVisits": [
                        {
                            "visitedAt": _iso(v.visited_at),
                            "gestationalWeeks": v.gestational_weeks,
                            "systolicBp": v.systolic_bp,
                            "diastolicBp": v.diastolic_bp,
                            "hemoglobinGdl": v.hemoglobin_gdl,
                            "weightKg": v.weight_kg,
                            "dangerSigns": list(v.danger_signs or []),
                        }
                        for v in prior_visits
                    ],
                }
            )

        priority = payload.priority or (
            str(ai_summary.get("riskLevel"))
            if ai_summary and ai_summary.get("riskLevel")
            else (checkup.ai_risk_level if checkup else "MONITOR")
        )
        # Never downgrade URGENT danger-sign checkup priority
        if checkup and checkup.ai_risk_level == "URGENT":
            priority = "URGENT"

        ref = Referral(
            mother_id=mother.id,
            checkup_id=checkup.id if checkup else None,
            referred_by_user_id=current_user.id,
            assigned_doctor_id=payload.assignedDoctorId,
            target_facility_id=target_facility_id,
            priority=priority,
            status=ReferralStatus.PENDING.value,
            trigger_reason=payload.triggerReason.strip(),
            ai_risk_score=(ai_summary.get("riskScore") if ai_summary else (checkup.ai_risk_score if checkup else None)),
            ai_handoff_bullets=ai_summary.get("handoffBullets") if ai_summary else None,
            ai_formatted_brief=ai_summary.get("formattedBrief") if ai_summary else None,
            ai_source=str(ai_summary.get("source")) if ai_summary else (checkup.ai_source if checkup else "manual"),
            ai_clinical_disclaimer=ai_summary.get("clinicalDisclaimer") if ai_summary else (checkup.ai_clinical_disclaimer if checkup else None),
            asha_notes=payload.ashaNotes,
            distance_km=distance_km,
            idempotency_key=payload.idempotencyKey,
        )
        db.add(ref)
        db.flush()

        loaded = (
            db.execute(
                select(Referral)
                .options(
                    selectinload(Referral.mother),
                    selectinload(Referral.target_facility),
                    selectinload(Referral.care_instructions),
                )
                .where(Referral.id == ref.id)
            )
            .scalar_one()
        )
        return referral_to_dict(loaded), False

    @staticmethod
    def list_referrals(
        db: Session,
        current_user: User,
        *,
        status: str | None = None,
        priority: str | None = None,
        facility_id: str | None = None,
    ) -> list[dict[str, Any]]:
        stmt = select(Referral).options(
            selectinload(Referral.mother),
            selectinload(Referral.target_facility),
            selectinload(Referral.care_instructions),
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
                    Referral.referred_by_user_id == current_user.id,
                    Mother.assigned_asha_id == current_user.id,
                )
            )

        if status:
            stmt = stmt.where(Referral.status == status.upper())
        if priority:
            stmt = stmt.where(Referral.priority == priority.upper())
        if facility_id:
            stmt = stmt.where(Referral.target_facility_id == facility_id)

        priority_order = case(
            (Referral.priority == "URGENT", 0),
            (Referral.priority == "MONITOR", 1),
            else_=2,
        )
        rows = (
            db.execute(stmt.order_by(priority_order, Referral.created_at.desc()))
            .scalars()
            .all()
        )
        return [referral_to_dict(r) for r in rows]

    @staticmethod
    def get_referral(db: Session, referral_id: str, current_user: User) -> dict[str, Any]:
        ref = (
            db.execute(
                select(Referral)
                .options(
                    selectinload(Referral.mother),
                    selectinload(Referral.target_facility),
                    selectinload(Referral.care_instructions),
                )
                .where(Referral.id == referral_id)
            )
            .scalar_one_or_none()
        )
        if ref is None:
            raise ApiError(404, "REFERRAL_NOT_FOUND", "Referral record was not found.")
        assert_mother_access(db, ref.mother_id, current_user)
        return referral_to_dict(ref)

    @staticmethod
    def update_referral(
        db: Session,
        referral_id: str,
        current_user: User,
        payload: ReferralUpdateRequest,
    ) -> dict[str, Any]:
        ref = (
            db.execute(
                select(Referral)
                .options(
                    selectinload(Referral.mother),
                    selectinload(Referral.target_facility),
                    selectinload(Referral.care_instructions),
                )
                .where(Referral.id == referral_id)
            )
            .scalar_one_or_none()
        )
        if ref is None:
            raise ApiError(404, "REFERRAL_NOT_FOUND", "Referral record was not found.")

        if current_user.role == UserRole.MOTHER.value:
            raise ApiError(403, "FORBIDDEN", "Mothers cannot modify clinical referral status.")

        if current_user.role == UserRole.ASHA.value:
            assert_mother_access(db, ref.mother_id, current_user)
            if payload.careInstructionText is not None:
                raise ApiError(
                    403,
                    "CLINICIAN_ONLY_ACTION",
                    "Only authorized PHC Doctors can issue or approve clinical care instructions.",
                )
            if payload.status and payload.status not in {ReferralStatus.IN_TRANSIT.value}:
                raise ApiError(
                    403,
                    "FORBIDDEN",
                    "ASHA workers can only mark an active referral as IN_TRANSIT.",
                )

        if payload.careInstructionText is not None:
            if current_user.role != UserRole.DOCTOR.value:
                raise ApiError(
                    403,
                    "CLINICIAN_ONLY_ACTION",
                    "Only authorized PHC Doctors can approve clinical care instructions.",
                )
            db.add(
                DoctorCareInstruction(
                    referral_id=ref.id,
                    mother_id=ref.mother_id,
                    doctor_id=current_user.id,
                    instruction_text=payload.careInstructionText.strip(),
                    follow_up_within_hours=payload.followUpWithinHours,
                    approved_by_clinician=True,
                )
            )
            if payload.status is None and ref.status == ReferralStatus.PENDING.value:
                ref.status = ReferralStatus.ACKNOWLEDGED.value
                ref.acknowledged_at = utc_now()

        if payload.assignedDoctorId is not None and current_user.role in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            ref.assigned_doctor_id = payload.assignedDoctorId
        if payload.targetFacilityId is not None and current_user.role in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            ref.target_facility_id = payload.targetFacilityId

        if payload.status is not None:
            ref.status = payload.status
            if payload.status == ReferralStatus.ACKNOWLEDGED.value and ref.acknowledged_at is None:
                ref.acknowledged_at = utc_now()
            if payload.status == ReferralStatus.RESOLVED.value and ref.resolved_at is None:
                ref.resolved_at = utc_now()

        db.flush()
        loaded = (
            db.execute(
                select(Referral)
                .options(
                    selectinload(Referral.mother),
                    selectinload(Referral.target_facility),
                    selectinload(Referral.care_instructions),
                )
                .where(Referral.id == ref.id)
            )
            .scalar_one()
        )
        return referral_to_dict(loaded)

    @staticmethod
    def add_care_instruction(
        db: Session,
        referral_id: str,
        current_user: User,
        payload: CareInstructionCreateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.DOCTOR.value:
            raise ApiError(
                403,
                "CLINICIAN_ONLY_ACTION",
                "Only authorized PHC Doctors can approve clinical care instructions.",
            )
        ref = db.get(Referral, referral_id)
        if ref is None:
            raise ApiError(404, "REFERRAL_NOT_FOUND", "Referral record was not found.")

        inst = DoctorCareInstruction(
            referral_id=ref.id,
            mother_id=ref.mother_id,
            doctor_id=current_user.id,
            instruction_text=payload.instructionText.strip(),
            follow_up_within_hours=payload.followUpWithinHours,
            approved_by_clinician=True,
        )
        db.add(inst)
        if ref.status == ReferralStatus.PENDING.value:
            ref.status = ReferralStatus.ACKNOWLEDGED.value
            ref.acknowledged_at = utc_now()
            if ref.assigned_doctor_id is None:
                ref.assigned_doctor_id = current_user.id
        db.flush()
        return instruction_to_dict(inst)

    @staticmethod
    def list_mother_care_instructions(
        db: Session,
        mother_id: str,
        current_user: User,
    ) -> list[dict[str, Any]]:
        assert_mother_access(db, mother_id, current_user)
        rows = (
            db.execute(
                select(DoctorCareInstruction)
                .where(DoctorCareInstruction.mother_id == mother_id)
                .order_by(DoctorCareInstruction.created_at.desc())
            )
            .scalars()
            .all()
        )
        return [instruction_to_dict(i) for i in rows]

    @staticmethod
    def acknowledge_care_instruction(
        db: Session,
        instruction_id: str,
        current_user: User,
        payload: CareInstructionAckRequest,
    ) -> dict[str, Any]:
        inst = db.get(DoctorCareInstruction, instruction_id)
        if inst is None:
            raise ApiError(404, "CARE_INSTRUCTION_NOT_FOUND", "Care instruction was not found.")
        assert_mother_access(db, inst.mother_id, current_user)

        now = utc_now()
        if current_user.role == UserRole.MOTHER.value:
            if inst.acknowledged_by_mother_at is None:
                inst.acknowledged_by_mother_at = now
        elif current_user.role == UserRole.ASHA.value:
            if inst.acknowledged_by_asha_at is None:
                inst.acknowledged_by_asha_at = now
        else:
            raise ApiError(
                403,
                "FORBIDDEN",
                "Only Mothers or ASHA workers can acknowledge care instructions.",
            )
        _ = payload.acknowledgementNote
        db.flush()
        return instruction_to_dict(inst)
