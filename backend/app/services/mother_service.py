"""Mother profile & pregnancy service with strict backend RBAC caseload enforcement."""

from __future__ import annotations

import secrets
from datetime import datetime
from typing import Any

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ApiError
from app.models.mother import Mother, PregnancyRecord, PregnancyStatus, RiskLevel
from app.models.user import User, UserRole
from app.schemas.mother import (
    CareCardClaimRequest,
    MotherCreateRequest,
    MotherSelfCreateRequest,
    MotherUpdateRequest,
    PregnancyUpdateRequest,
)


def _iso(dt: datetime | None) -> str:
    return dt.isoformat().replace("+00:00", "Z") if dt else ""


def pregnancy_to_dict(preg: PregnancyRecord | None) -> dict[str, Any] | None:
    if preg is None:
        return None
    return {
        "id": preg.id,
        "motherId": preg.mother_id,
        "gravida": preg.gravida,
        "para": preg.para,
        "lmpDate": preg.lmp_date.isoformat() if preg.lmp_date else None,
        "eddDate": preg.edd_date.isoformat() if preg.edd_date else None,
        "gestationalWeeks": preg.gestational_weeks,
        "status": preg.status,
        "currentRiskLevel": preg.current_risk_level,
        "currentRiskScore": preg.current_risk_score,
    }


def mother_to_dict(mother: Mother) -> dict[str, Any]:
    active_preg = next(
        (p for p in mother.pregnancies if p.status in {PregnancyStatus.ACTIVE.value, PregnancyStatus.HIGH_RISK.value}),
        mother.pregnancies[0] if mother.pregnancies else None,
    )
    return {
        "id": mother.id,
        "userId": mother.user_id,
        "careCardId": mother.care_card_id,
        "abhaId": mother.abha_id,
        "fullName": mother.full_name,
        "ageYears": mother.age_years,
        "mobileNumber": mother.mobile_number,
        "village": mother.village,
        "block": mother.block,
        "district": mother.district,
        "latitude": mother.latitude,
        "longitude": mother.longitude,
        "bloodGroup": mother.blood_group,
        "preferredLanguage": mother.preferred_language,
        "assignedAshaId": mother.assigned_asha_id,
        "emergencyContactName": mother.emergency_contact_name,
        "emergencyContactPhone": mother.emergency_contact_phone,
        "notes": mother.notes,
        "activePregnancy": pregnancy_to_dict(active_preg),
        "createdAt": _iso(mother.created_at),
        "updatedAt": _iso(mother.updated_at),
    }


def assert_mother_access(db: Session, mother_id: str, current_user: User) -> Mother:
    """Load mother and enforce RBAC ownership/caseload visibility."""
    stmt = (
        select(Mother)
        .options(selectinload(Mother.pregnancies))
        .where(Mother.id == mother_id)
    )
    mother = db.execute(stmt).scalar_one_or_none()
    if mother is None:
        raise ApiError(404, "MOTHER_NOT_FOUND", "Mother profile was not found.")

    role = current_user.role
    if role in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
        return mother

    if role == UserRole.MOTHER.value:
        if mother.user_id != current_user.id and mother.mobile_number != current_user.mobile_number:
            raise ApiError(403, "FORBIDDEN", "You can only access your own maternal health profile.")
        return mother

    if role == UserRole.ASHA.value:
        same_village = mother.village.strip().lower() in current_user.village_or_location.strip().lower()
        assigned_or_created = (
            mother.assigned_asha_id == current_user.id
            or mother.created_by_user_id == current_user.id
        )
        if not (assigned_or_created or same_village):
            raise ApiError(
                403,
                "OUTSIDE_ASHA_CASELOAD",
                "ASHA workers can only access mothers in their assigned caseload or village.",
            )
        return mother

    raise ApiError(403, "FORBIDDEN", "Access denied.")


class MotherService:
    """CRUD and caseload queries for Mother profiles."""

    @staticmethod
    def list_mothers(
        db: Session,
        current_user: User,
        *,
        village: str | None = None,
        search: str | None = None,
        page: int = 1,
        limit: int = 20,
    ) -> dict[str, Any]:
        stmt = select(Mother).options(selectinload(Mother.pregnancies))

        if current_user.role == UserRole.MOTHER.value:
            stmt = stmt.where(
                or_(
                    Mother.user_id == current_user.id,
                    Mother.mobile_number == current_user.mobile_number,
                )
            )
        elif current_user.role == UserRole.ASHA.value:
            village_token = current_user.village_or_location.split(",")[0].strip().lower()
            stmt = stmt.where(
                or_(
                    Mother.assigned_asha_id == current_user.id,
                    Mother.created_by_user_id == current_user.id,
                    func.lower(Mother.village).contains(village_token),
                )
            )

        if village:
            stmt = stmt.where(func.lower(Mother.village).contains(village.strip().lower()))
        if search:
            term = search.strip().lower()
            stmt = stmt.where(
                or_(
                    func.lower(Mother.full_name).contains(term),
                    func.lower(Mother.care_card_id).contains(term),
                    Mother.mobile_number.contains(term),
                )
            )

        count_stmt = select(func.count()).select_from(stmt.subquery())
        total = int(db.execute(count_stmt).scalar_one() or 0)
        rows = (
            db.execute(
                stmt.order_by(Mother.updated_at.desc())
                .offset((page - 1) * limit)
                .limit(limit)
            )
            .scalars()
            .all()
        )
        return {
            "mothers": [mother_to_dict(m) for m in rows],
            "pagination": {
                "page": page,
                "limit": limit,
                "total": total,
                "totalPages": max(1, (total + limit - 1) // limit),
            },
        }

    @staticmethod
    def create_mother(
        db: Session,
        current_user: User,
        payload: MotherCreateRequest,
    ) -> tuple[dict[str, Any], bool]:
        if current_user.role not in {
            UserRole.ASHA.value,
            UserRole.DOCTOR.value,
            UserRole.ADMIN.value,
        }:
            raise ApiError(403, "FORBIDDEN", "Only ASHA workers, doctors, or admins can register mothers.")

        if payload.clientRecordId:
            existing_sync = (
                db.execute(
                    select(Mother)
                    .options(selectinload(Mother.pregnancies))
                    .where(Mother.client_record_id == payload.clientRecordId)
                )
                .scalar_one_or_none()
            )
            if existing_sync is not None:
                return mother_to_dict(existing_sync), True

        care_card_id = (
            payload.careCardId.strip()
            if payload.careCardId and payload.careCardId.strip()
            else f"ANC-2026-{secrets.randbelow(9000) + 1000}"
        )
        dup_card = db.execute(
            select(Mother).where(Mother.care_card_id == care_card_id)
        ).scalar_one_or_none()
        if dup_card is not None:
            raise ApiError(409, "CARE_CARD_EXISTS", "A mother with this Care Card ID already exists.")

        assigned_asha = payload.assignedAshaId
        if assigned_asha is None and current_user.role == UserRole.ASHA.value:
            assigned_asha = current_user.id

        mother = Mother(
            user_id=payload.userId,
            care_card_id=care_card_id,
            abha_id=payload.abhaId,
            full_name=payload.fullName.strip(),
            age_years=payload.ageYears,
            mobile_number=payload.mobileNumber,
            village=payload.village.strip(),
            block=payload.block.strip() if payload.block else None,
            district=payload.district.strip() if payload.district else None,
            latitude=payload.latitude,
            longitude=payload.longitude,
            blood_group=payload.bloodGroup,
            preferred_language=payload.preferredLanguage,
            assigned_asha_id=assigned_asha,
            created_by_user_id=current_user.id,
            emergency_contact_name=payload.emergencyContactName,
            emergency_contact_phone=payload.emergencyContactPhone,
            notes=payload.notes,
            client_record_id=payload.clientRecordId,
        )
        db.add(mother)
        db.flush()

        pregnancy = PregnancyRecord(
            mother_id=mother.id,
            gravida=payload.gravida,
            para=payload.para,
            lmp_date=payload.lmpDate,
            edd_date=payload.eddDate,
            gestational_weeks=payload.gestationalWeeks,
            status=PregnancyStatus.ACTIVE.value,
            current_risk_level=RiskLevel.ROUTINE.value,
        )
        db.add(pregnancy)
        db.flush()

        db.refresh(mother)
        stmt = select(Mother).options(selectinload(Mother.pregnancies)).where(Mother.id == mother.id)
        loaded = db.execute(stmt).scalar_one()
        return mother_to_dict(loaded), False

    @staticmethod
    def update_mother(
        db: Session,
        mother_id: str,
        current_user: User,
        payload: MotherUpdateRequest,
    ) -> dict[str, Any]:
        mother = assert_mother_access(db, mother_id, current_user)
        fields = payload.model_fields_set

        if current_user.role == UserRole.MOTHER.value:
            allowed_self = {"preferredLanguage", "emergencyContactName", "emergencyContactPhone"}
            disallowed = fields - allowed_self
            if disallowed:
                raise ApiError(
                    403,
                    "FORBIDDEN",
                    "Mothers can only update language and emergency contact details.",
                )

        if "fullName" in fields and payload.fullName is not None:
            mother.full_name = payload.fullName.strip()
        if "ageYears" in fields and payload.ageYears is not None:
            mother.age_years = payload.ageYears
        if "mobileNumber" in fields and payload.mobileNumber is not None:
            mother.mobile_number = payload.mobileNumber
        if "village" in fields and payload.village is not None:
            mother.village = payload.village.strip()
        if "block" in fields:
            mother.block = payload.block.strip() if payload.block else None
        if "district" in fields:
            mother.district = payload.district.strip() if payload.district else None
        if "latitude" in fields:
            mother.latitude = payload.latitude
        if "longitude" in fields:
            mother.longitude = payload.longitude
        if "bloodGroup" in fields:
            mother.blood_group = payload.bloodGroup
        if "preferredLanguage" in fields and payload.preferredLanguage is not None:
            mother.preferred_language = payload.preferredLanguage
        if "assignedAshaId" in fields and current_user.role in {UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            mother.assigned_asha_id = payload.assignedAshaId
        if "emergencyContactName" in fields:
            mother.emergency_contact_name = payload.emergencyContactName
        if "emergencyContactPhone" in fields:
            mother.emergency_contact_phone = payload.emergencyContactPhone
        if "notes" in fields:
            mother.notes = payload.notes

        if mother.pregnancies and ("gestationalWeeks" in fields or "eddDate" in fields):
            preg = mother.pregnancies[0]
            if "gestationalWeeks" in fields and payload.gestationalWeeks is not None:
                preg.gestational_weeks = payload.gestationalWeeks
            if "eddDate" in fields:
                preg.edd_date = payload.eddDate

        db.flush()
        stmt = select(Mother).options(selectinload(Mother.pregnancies)).where(Mother.id == mother.id)
        loaded = db.execute(stmt).scalar_one()
        return mother_to_dict(loaded)

    @staticmethod
    def create_self_profile(
        db: Session,
        current_user: User,
        payload: MotherSelfCreateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.MOTHER.value:
            raise ApiError(403, "FORBIDDEN", "Only MOTHER accounts can use self-profile onboarding.")

        existing = (
            db.execute(
                select(Mother).where(
                    or_(
                        Mother.user_id == current_user.id,
                        Mother.mobile_number == current_user.mobile_number,
                    )
                )
            )
            .scalars()
            .first()
        )
        if existing is not None:
            if existing.user_id == current_user.id:
                raise ApiError(409, "MOTHER_PROFILE_EXISTS", "Mother profile is already linked to this account.")
            raise ApiError(
                409,
                "CARE_CARD_CLAIM_REQUIRED",
                "An ASHA-registered profile matches your mobile number. Use claim-care-card to link it.",
                {"careCardId": existing.care_card_id},
            )

        mother = Mother(
            user_id=current_user.id,
            care_card_id=f"ANC-SELF-{secrets.randbelow(9000) + 1000}",
            full_name=current_user.full_name,
            age_years=payload.ageYears,
            mobile_number=current_user.mobile_number,
            village=payload.village.strip(),
            block=payload.block.strip() if payload.block else None,
            district=payload.district.strip() if payload.district else None,
            latitude=payload.latitude,
            longitude=payload.longitude,
            blood_group=payload.bloodGroup,
            preferred_language=payload.preferredLanguage,
            assigned_asha_id=current_user.assigned_asha_id,
            created_by_user_id=current_user.id,
            emergency_contact_name=payload.emergencyContactName,
            emergency_contact_phone=payload.emergencyContactPhone,
        )
        db.add(mother)
        db.flush()

        db.add(
            PregnancyRecord(
                mother_id=mother.id,
                gravida=payload.gravida,
                para=payload.para,
                lmp_date=payload.lmpDate,
                edd_date=payload.eddDate,
                gestational_weeks=payload.gestationalWeeks,
                status=PregnancyStatus.ACTIVE.value,
                current_risk_level=RiskLevel.ROUTINE.value,
            )
        )
        db.flush()
        stmt = select(Mother).options(selectinload(Mother.pregnancies)).where(Mother.id == mother.id)
        return mother_to_dict(db.execute(stmt).scalar_one())

    @staticmethod
    def claim_care_card(
        db: Session,
        current_user: User,
        payload: CareCardClaimRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.MOTHER.value:
            raise ApiError(403, "FORBIDDEN", "Only MOTHER accounts can claim a Care Card profile.")

        already_linked = db.execute(
            select(Mother).where(Mother.user_id == current_user.id)
        ).scalar_one_or_none()
        if already_linked is not None and already_linked.care_card_id != payload.careCardId.strip():
            raise ApiError(409, "MOTHER_ALREADY_LINKED", "This account is already linked to a Mother profile.")

        mother = (
            db.execute(
                select(Mother)
                .options(selectinload(Mother.pregnancies))
                .where(Mother.care_card_id == payload.careCardId.strip())
            )
            .scalar_one_or_none()
        )
        if mother is None:
            raise ApiError(404, "CARE_CARD_NOT_FOUND", "No maternal record matched that Care Card ID.")

        if mother.user_id is not None and mother.user_id != current_user.id:
            raise ApiError(409, "CARE_CARD_ALREADY_CLAIMED", "Care Card is already linked to another user account.")

        mobile_matches = mother.mobile_number == current_user.mobile_number
        last_four_matches = bool(
            payload.mobileLastFour and mother.mobile_number.endswith(payload.mobileLastFour)
        )
        if not (mobile_matches or last_four_matches):
            raise ApiError(
                403,
                "CARE_CARD_VERIFICATION_FAILED",
                "Registered mobile number verification failed for this Care Card.",
            )

        mother.user_id = current_user.id
        db.flush()
        return mother_to_dict(mother)

    @staticmethod
    def update_pregnancy(
        db: Session,
        mother_id: str,
        current_user: User,
        payload: PregnancyUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role not in {UserRole.ASHA.value, UserRole.DOCTOR.value, UserRole.ADMIN.value}:
            raise ApiError(403, "FORBIDDEN", "Only ASHA workers, Doctors, or Admins can update pregnancy records.")
        mother = assert_mother_access(db, mother_id, current_user)
        preg = next(
            (p for p in mother.pregnancies if p.status in {PregnancyStatus.ACTIVE.value, PregnancyStatus.HIGH_RISK.value}),
            mother.pregnancies[0] if mother.pregnancies else None,
        )
        if preg is None:
            preg = PregnancyRecord(
                mother_id=mother.id,
                gravida=payload.gravida if payload.gravida is not None else 1,
                para=payload.para if payload.para is not None else 0,
                lmp_date=payload.lmpDate,
                edd_date=payload.eddDate,
                gestational_weeks=payload.gestationalWeeks or 0.0,
                status=payload.status or PregnancyStatus.ACTIVE.value,
                current_risk_level=payload.currentRiskLevel or RiskLevel.ROUTINE.value,
            )
            db.add(preg)
        else:
            if payload.status is not None:
                preg.status = payload.status
            if payload.gravida is not None:
                preg.gravida = payload.gravida
            if payload.para is not None:
                preg.para = payload.para
            if payload.lmpDate is not None:
                preg.lmp_date = payload.lmpDate
            if payload.eddDate is not None:
                preg.edd_date = payload.eddDate
            if payload.gestationalWeeks is not None:
                preg.gestational_weeks = payload.gestationalWeeks
            if payload.currentRiskLevel is not None:
                preg.current_risk_level = payload.currentRiskLevel
        db.flush()
        return pregnancy_to_dict(preg) or {}
