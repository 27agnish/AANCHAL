"""ANC checkup storage, longitudinal history, and AI risk screening orchestration."""

from __future__ import annotations

from datetime import datetime
from typing import Any, Awaitable, Callable

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.exceptions import ApiError
from app.database.base import utc_now
from app.models.clinical import AncCheckup
from app.models.mother import Mother, PregnancyRecord, PregnancyStatus, RiskLevel
from app.models.referral import Referral, ReferralStatus
from app.models.user import User, UserRole
from app.schemas.checkup import CheckupCreateRequest
from app.services.mother_service import assert_mother_access

CLINICAL_DISCLAIMER = (
    "Automated clinical decision-support screening pending doctor review. Not a medical diagnosis."
)


def _iso(dt: datetime | None) -> str:
    return dt.isoformat().replace("+00:00", "Z") if dt else ""


def checkup_to_dict(c: AncCheckup) -> dict[str, Any]:
    return {
        "id": c.id,
        "motherId": c.mother_id,
        "pregnancyId": c.pregnancy_id,
        "recordedByUserId": c.recorded_by_user_id,
        "visitedAt": _iso(c.visited_at),
        "gestationalWeeks": c.gestational_weeks,
        "systolicBp": c.systolic_bp,
        "diastolicBp": c.diastolic_bp,
        "hemoglobinGdl": c.hemoglobin_gdl,
        "weightKg": c.weight_kg,
        "heartRateBpm": c.heart_rate_bpm,
        "dangerSigns": list(c.danger_signs or []),
        "ashaNotes": c.asha_notes,
        "aiRiskLevel": c.ai_risk_level,
        "aiRiskTierColor": c.ai_risk_tier_color,
        "aiRiskScore": c.ai_risk_score,
        "aiTriggeredFactors": list(c.ai_triggered_factors or []),
        "aiTrendAnalysis": c.ai_trend_analysis,
        "aiRecommendedNextStep": c.ai_recommended_next_step,
        "aiSource": c.ai_source,
        "aiClinicalDisclaimer": c.ai_clinical_disclaimer,
        "syncedFromOffline": c.synced_from_offline,
        "idempotencyKey": c.idempotency_key,
        "createdAt": _iso(c.created_at),
        "updatedAt": _iso(c.updated_at),
    }


def _baseline_safety_screening(payload: CheckupCreateRequest) -> dict[str, Any]:
    """
    Minimal non-downgradable clinical safety check used ONLY when the external AI engine
    is unreachable. Never diagnoses or prescribes; flags danger signs/severe vitals for review.
    """
    active_signs = [
        s.strip()
        for s in payload.dangerSigns
        if s and s.strip().lower() not in {"none", "nil", "na", "n/a", "no", "null", "-"}
    ]
    if active_signs or payload.systolicBp >= 160 or payload.diastolicBp >= 110 or payload.hemoglobinGdl < 7.0:
        return {
            "riskLevel": "URGENT",
            "riskTierColor": "RED",
            "riskScore": 85,
            "triggeredFactors": active_signs or ["Critical vitals threshold exceeded (pending AI/doctor review)"],
            "trendAnalysis": None,
            "recommendedNextStep": "Urgent PHC doctor evaluation required; AI engine unreachable during recording.",
            "clinicalDisclaimer": CLINICAL_DISCLAIMER,
            "source": "pending-ai-review",
        }
    if payload.systolicBp >= 140 or payload.diastolicBp >= 90 or payload.hemoglobinGdl < 10.0:
        return {
            "riskLevel": "MONITOR",
            "riskTierColor": "AMBER",
            "riskScore": 55,
            "triggeredFactors": ["Elevated vitals threshold pending AI/doctor review"],
            "trendAnalysis": None,
            "recommendedNextStep": "Schedule PHC/ANM follow-up within 48 hours.",
            "clinicalDisclaimer": CLINICAL_DISCLAIMER,
            "source": "pending-ai-review",
        }
    return {
        "riskLevel": "ROUTINE",
        "riskTierColor": "GREEN",
        "riskScore": 15,
        "triggeredFactors": ["Routine screening range pending AI sync"],
        "trendAnalysis": None,
        "recommendedNextStep": "Continue routine ANC schedule.",
        "clinicalDisclaimer": CLINICAL_DISCLAIMER,
        "source": "pending-ai-review",
    }


RiskEvaluatorFn = Callable[[dict[str, Any]], Awaitable[dict[str, Any] | None]]


class CheckupService:
    """Persists ANC checkups, invokes AI risk adapter, and updates pregnancy/referrals."""

    @staticmethod
    async def create_checkup(
        db: Session,
        current_user: User,
        payload: CheckupCreateRequest,
        *,
        ai_risk_evaluator: RiskEvaluatorFn | None = None,
    ) -> tuple[dict[str, Any], bool, str | None]:
        if current_user.role not in {
            UserRole.ASHA.value,
            UserRole.DOCTOR.value,
            UserRole.ADMIN.value,
        }:
            raise ApiError(403, "FORBIDDEN", "Only ASHA workers, doctors, or admins can record checkups.")

        mother: Mother = assert_mother_access(db, payload.motherId, current_user)

        if payload.idempotencyKey:
            existing = db.execute(
                select(AncCheckup).where(AncCheckup.idempotency_key == payload.idempotencyKey)
            ).scalar_one_or_none()
            if existing is not None:
                return checkup_to_dict(existing), True, None

        prior_visits = (
            db.execute(
                select(AncCheckup)
                .where(AncCheckup.mother_id == mother.id)
                .order_by(AncCheckup.visited_at.asc())
            )
            .scalars()
            .all()
        )

        ai_payload = {
            "patientId": mother.id,
            "gestationalWeeks": payload.gestationalWeeks,
            "systolicBp": payload.systolicBp,
            "diastolicBp": payload.diastolicBp,
            "hemoglobinGdl": payload.hemoglobinGdl,
            "weightKg": payload.weightKg,
            "dangerSigns": payload.dangerSigns,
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

        ai_result: dict[str, Any] | None = None
        if ai_risk_evaluator is not None:
            ai_result = await ai_risk_evaluator(ai_payload)
        if ai_result is None:
            ai_result = _baseline_safety_screening(payload)

        # Medical safety: never downgrade active danger signs below URGENT
        active_signs = [
            s.strip()
            for s in payload.dangerSigns
            if s and s.strip().lower() not in {"none", "nil", "na", "n/a", "no", "null", "-"}
        ]
        risk_level = str(ai_result.get("riskLevel", "ROUTINE")).upper()
        tier_color = str(ai_result.get("riskTierColor", "GREEN")).upper()
        if active_signs and risk_level != "URGENT":
            risk_level = "URGENT"
            tier_color = "RED"

        pregnancy_id = payload.pregnancyId
        active_preg = next(
            (p for p in mother.pregnancies if p.status in {PregnancyStatus.ACTIVE.value, PregnancyStatus.HIGH_RISK.value}),
            None,
        )
        if pregnancy_id is None and active_preg is not None:
            pregnancy_id = active_preg.id

        checkup = AncCheckup(
            mother_id=mother.id,
            pregnancy_id=pregnancy_id,
            recorded_by_user_id=current_user.id,
            visited_at=payload.visitedAt or utc_now(),
            gestational_weeks=payload.gestationalWeeks,
            systolic_bp=payload.systolicBp,
            diastolic_bp=payload.diastolicBp,
            hemoglobin_gdl=payload.hemoglobinGdl,
            weight_kg=payload.weightKg,
            heart_rate_bpm=payload.heartRateBpm,
            danger_signs=active_signs,
            asha_notes=payload.ashaNotes,
            ai_risk_level=risk_level,
            ai_risk_tier_color=tier_color,
            ai_risk_score=ai_result.get("riskScore"),
            ai_triggered_factors=list(ai_result.get("triggeredFactors") or []),
            ai_trend_analysis=ai_result.get("trendAnalysis"),
            ai_recommended_next_step=ai_result.get("recommendedNextStep"),
            ai_source=str(ai_result.get("source", "offline-rules")),
            ai_clinical_disclaimer=ai_result.get("clinicalDisclaimer") or CLINICAL_DISCLAIMER,
            synced_from_offline=payload.syncedFromOffline,
            idempotency_key=payload.idempotencyKey,
        )
        db.add(checkup)
        db.flush()

        # Sync active pregnancy status
        if pregnancy_id:
            preg = db.get(PregnancyRecord, pregnancy_id)
            if preg is not None:
                preg.gestational_weeks = payload.gestationalWeeks
                preg.current_risk_level = risk_level
                preg.current_risk_score = ai_result.get("riskScore")
                if risk_level == RiskLevel.URGENT.value:
                    preg.status = PregnancyStatus.HIGH_RISK.value

        auto_referral_id: str | None = None
        if risk_level == "URGENT" and payload.autoCreateReferralOnUrgent:
            factors = ", ".join(checkup.ai_triggered_factors) or "Urgent clinical screening alert"
            ref = Referral(
                mother_id=mother.id,
                checkup_id=checkup.id,
                referred_by_user_id=current_user.id,
                target_facility_id=payload.targetFacilityId,
                priority="URGENT",
                status=ReferralStatus.PENDING.value,
                trigger_reason=factors,
                ai_risk_score=checkup.ai_risk_score,
                ai_source=checkup.ai_source,
                ai_clinical_disclaimer=checkup.ai_clinical_disclaimer,
                asha_notes=payload.ashaNotes,
                idempotency_key=(
                    f"auto-ref:{payload.idempotencyKey}" if payload.idempotencyKey else None
                ),
            )
            db.add(ref)
            db.flush()
            auto_referral_id = ref.id

        return checkup_to_dict(checkup), False, auto_referral_id

    @staticmethod
    def list_checkups(
        db: Session,
        mother_id: str,
        current_user: User,
        *,
        limit: int = 20,
    ) -> list[dict[str, Any]]:
        assert_mother_access(db, mother_id, current_user)
        rows = (
            db.execute(
                select(AncCheckup)
                .where(AncCheckup.mother_id == mother_id)
                .order_by(AncCheckup.visited_at.desc())
                .limit(limit)
            )
            .scalars()
            .all()
        )
        return [checkup_to_dict(c) for c in rows]

    @staticmethod
    def get_checkup_history(
        db: Session,
        mother_id: str,
        current_user: User,
    ) -> dict[str, Any]:
        mother = assert_mother_access(db, mother_id, current_user)
        rows = (
            db.execute(
                select(AncCheckup)
                .where(AncCheckup.mother_id == mother_id)
                .order_by(AncCheckup.visited_at.asc())
            )
            .scalars()
            .all()
        )
        points = [
            {
                "checkupId": c.id,
                "visitedAt": _iso(c.visited_at),
                "gestationalWeeks": c.gestational_weeks,
                "systolicBp": c.systolic_bp,
                "diastolicBp": c.diastolic_bp,
                "hemoglobinGdl": c.hemoglobin_gdl,
                "weightKg": c.weight_kg,
                "riskLevel": c.ai_risk_level,
                "riskScore": c.ai_risk_score,
            }
            for c in rows
        ]
        return {
            "motherId": mother.id,
            "motherName": mother.full_name,
            "totalVisits": len(points),
            "history": points,
        }
