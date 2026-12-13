"""Newborn and UIP Vaccination CRUD and schedule services."""

from __future__ import annotations

from datetime import date, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ApiError
from app.database.base import utc_now
from app.models.clinical import Newborn, VaccinationRecord, VaccinationStatus
from app.models.facility import HealthcareFacility
from app.models.mother import PregnancyRecord, PregnancyStatus
from app.models.user import User, UserRole
from app.schemas.clinical import (
    NewbornCreateRequest,
    NewbornUpdateRequest,
    VaccinationCreateRequest,
    VaccinationScheduleGenerateRequest,
    VaccinationUpdateRequest,
)
from app.services.mother_service import assert_mother_access

CLINICAL_WRITE_ROLES = {UserRole.ASHA.value, UserRole.DOCTOR.value, UserRole.ADMIN.value}


def _iso(dt: datetime | None) -> str | None:
    return dt.isoformat().replace("+00:00", "Z") if dt else None


def newborn_to_dict(n: Newborn) -> dict[str, Any]:
    return {
        "id": n.id,
        "motherId": n.mother_id,
        "pregnancyId": n.pregnancy_id,
        "name": n.name,
        "sex": n.sex,
        "dateOfBirth": n.date_of_birth.isoformat(),
        "birthWeightKg": n.birth_weight_kg,
        "deliveryFacilityId": n.delivery_facility_id,
        "deliveryFacilityName": n.delivery_facility.name if n.delivery_facility else None,
        "apgarScore": n.apgar_score,
        "notes": n.notes,
        "createdAt": _iso(n.created_at) or "",
        "updatedAt": _iso(n.updated_at) or "",
    }


def vaccination_to_dict(v: VaccinationRecord) -> dict[str, Any]:
    return {
        "id": v.id,
        "motherId": v.mother_id,
        "newbornId": v.newborn_id,
        "vaccineName": v.vaccine_name,
        "doseLabel": v.dose_label,
        "dueDate": v.due_date.isoformat(),
        "administeredAt": _iso(v.administered_at),
        "status": v.status,
        "facilityId": v.facility_id,
        "recordedByUserId": v.recorded_by_user_id,
        "batchNumber": v.batch_number,
        "notes": v.notes,
        "createdAt": _iso(v.created_at) or "",
        "updatedAt": _iso(v.updated_at) or "",
    }


def _require_clinical_writer(current_user: User) -> None:
    if current_user.role not in CLINICAL_WRITE_ROLES:
        raise ApiError(
            403,
            "FORBIDDEN",
            "Only ASHA workers, Doctors, or Administrators can record or update clinical entries.",
        )


def _validate_facility_if_set(db: Session, facility_id: str | None) -> None:
    if facility_id is not None and db.get(HealthcareFacility, facility_id) is None:
        raise ApiError(404, "FACILITY_NOT_FOUND", "Referenced healthcare facility was not found.")


class NewbornService:
    """Newborn delivery recording and retrieval with Mother RBAC."""

    @staticmethod
    def create_newborn(
        db: Session,
        current_user: User,
        payload: NewbornCreateRequest,
    ) -> dict[str, Any]:
        _require_clinical_writer(current_user)
        mother = assert_mother_access(db, payload.motherId, current_user)
        _validate_facility_if_set(db, payload.deliveryFacilityId)

        pregnancy: PregnancyRecord | None = None
        if payload.pregnancyId:
            pregnancy = db.get(PregnancyRecord, payload.pregnancyId)
            if pregnancy is None or pregnancy.mother_id != mother.id:
                raise ApiError(404, "PREGNANCY_NOT_FOUND", "Pregnancy record not found for mother.")
        else:
            pregnancy = next(
                (p for p in mother.pregnancies if p.status in {PregnancyStatus.ACTIVE.value, PregnancyStatus.HIGH_RISK.value}),
                mother.pregnancies[0] if mother.pregnancies else None,
            )

        newborn = Newborn(
            mother_id=mother.id,
            pregnancy_id=pregnancy.id if pregnancy else None,
            name=payload.name.strip(),
            sex=payload.sex,
            date_of_birth=payload.dateOfBirth,
            birth_weight_kg=payload.birthWeightKg,
            delivery_facility_id=payload.deliveryFacilityId,
            apgar_score=payload.apgarScore,
            notes=payload.notes,
        )
        db.add(newborn)
        if payload.markPregnancyDelivered and pregnancy is not None:
            pregnancy.status = PregnancyStatus.DELIVERED.value
        db.flush()

        loaded = (
            db.execute(
                select(Newborn)
                .options(selectinload(Newborn.delivery_facility))
                .where(Newborn.id == newborn.id)
            )
            .scalar_one()
        )
        return newborn_to_dict(loaded)

    @staticmethod
    def list_for_mother(db: Session, mother_id: str, current_user: User) -> list[dict[str, Any]]:
        assert_mother_access(db, mother_id, current_user)
        rows = (
            db.execute(
                select(Newborn)
                .options(selectinload(Newborn.delivery_facility))
                .where(Newborn.mother_id == mother_id)
                .order_by(Newborn.date_of_birth.desc())
            )
            .scalars()
            .all()
        )
        return [newborn_to_dict(n) for n in rows]

    @staticmethod
    def get_newborn(db: Session, newborn_id: str, current_user: User) -> dict[str, Any]:
        newborn = (
            db.execute(
                select(Newborn)
                .options(selectinload(Newborn.delivery_facility))
                .where(Newborn.id == newborn_id)
            )
            .scalar_one_or_none()
        )
        if newborn is None:
            raise ApiError(404, "NEWBORN_NOT_FOUND", "Newborn record was not found.")
        assert_mother_access(db, newborn.mother_id, current_user)
        return newborn_to_dict(newborn)

    @staticmethod
    def update_newborn(
        db: Session,
        newborn_id: str,
        current_user: User,
        payload: NewbornUpdateRequest,
    ) -> dict[str, Any]:
        _require_clinical_writer(current_user)
        newborn = (
            db.execute(
                select(Newborn)
                .options(selectinload(Newborn.delivery_facility))
                .where(Newborn.id == newborn_id)
            )
            .scalar_one_or_none()
        )
        if newborn is None:
            raise ApiError(404, "NEWBORN_NOT_FOUND", "Newborn record was not found.")
        assert_mother_access(db, newborn.mother_id, current_user)

        if payload.name is not None:
            newborn.name = payload.name.strip()
        if payload.sex is not None:
            newborn.sex = payload.sex
        if payload.birthWeightKg is not None:
            newborn.birth_weight_kg = payload.birthWeightKg
        if payload.apgarScore is not None:
            newborn.apgar_score = payload.apgarScore
        if payload.notes is not None:
            newborn.notes = payload.notes
        db.flush()
        return newborn_to_dict(newborn)


class VaccinationService:
    """Maternal & newborn immunization tracking with UIP schedule generator."""

    @staticmethod
    def create_vaccination(
        db: Session,
        current_user: User,
        payload: VaccinationCreateRequest,
    ) -> dict[str, Any]:
        _require_clinical_writer(current_user)
        mother = assert_mother_access(db, payload.motherId, current_user)
        _validate_facility_if_set(db, payload.facilityId)

        if payload.newbornId is not None:
            newborn = db.get(Newborn, payload.newbornId)
            if newborn is None or newborn.mother_id != mother.id:
                raise ApiError(404, "NEWBORN_NOT_FOUND", "Referenced newborn not found for mother.")

        admin_at = payload.administeredAt
        if payload.status == VaccinationStatus.COMPLETED.value and admin_at is None:
            admin_at = utc_now()

        rec = VaccinationRecord(
            mother_id=mother.id,
            newborn_id=payload.newbornId,
            vaccine_name=payload.vaccineName.strip(),
            dose_label=payload.doseLabel.strip(),
            due_date=payload.dueDate,
            administered_at=admin_at,
            status=payload.status,
            facility_id=payload.facilityId,
            recorded_by_user_id=current_user.id,
            batch_number=payload.batchNumber.strip() if payload.batchNumber else None,
            notes=payload.notes,
        )
        db.add(rec)
        db.flush()
        return vaccination_to_dict(rec)

    @staticmethod
    def list_for_mother(
        db: Session,
        mother_id: str,
        current_user: User,
        *,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        assert_mother_access(db, mother_id, current_user)
        stmt = select(VaccinationRecord).where(VaccinationRecord.mother_id == mother_id)
        if status:
            stmt = stmt.where(VaccinationRecord.status == status.strip().upper())
        rows = db.execute(stmt.order_by(VaccinationRecord.due_date.asc())).scalars().all()
        return [vaccination_to_dict(v) for v in rows]

    @staticmethod
    def list_for_newborn(
        db: Session,
        newborn_id: str,
        current_user: User,
        *,
        status: str | None = None,
    ) -> list[dict[str, Any]]:
        newborn = db.get(Newborn, newborn_id)
        if newborn is None:
            raise ApiError(404, "NEWBORN_NOT_FOUND", "Newborn record was not found.")
        assert_mother_access(db, newborn.mother_id, current_user)
        stmt = select(VaccinationRecord).where(VaccinationRecord.newborn_id == newborn_id)
        if status:
            stmt = stmt.where(VaccinationRecord.status == status.strip().upper())
        rows = db.execute(stmt.order_by(VaccinationRecord.due_date.asc())).scalars().all()
        return [vaccination_to_dict(v) for v in rows]

    @staticmethod
    def update_vaccination(
        db: Session,
        vaccination_id: str,
        current_user: User,
        payload: VaccinationUpdateRequest,
    ) -> dict[str, Any]:
        _require_clinical_writer(current_user)
        rec = db.get(VaccinationRecord, vaccination_id)
        if rec is None:
            raise ApiError(404, "VACCINATION_NOT_FOUND", "Vaccination record was not found.")
        assert_mother_access(db, rec.mother_id, current_user)
        _validate_facility_if_set(db, payload.facilityId)

        if payload.dueDate is not None:
            rec.due_date = payload.dueDate
        if payload.facilityId is not None:
            rec.facility_id = payload.facilityId
        if payload.batchNumber is not None:
            rec.batch_number = payload.batchNumber.strip()
        if payload.notes is not None:
            rec.notes = payload.notes
        if payload.administeredAt is not None:
            rec.administered_at = payload.administeredAt
        if payload.status is not None:
            rec.status = payload.status
            if payload.status == VaccinationStatus.COMPLETED.value and rec.administered_at is None:
                rec.administered_at = utc_now()
        rec.recorded_by_user_id = current_user.id
        db.flush()
        return vaccination_to_dict(rec)

    @staticmethod
    def generate_uip_schedule(
        db: Session,
        mother_id: str,
        current_user: User,
        payload: VaccinationScheduleGenerateRequest,
    ) -> dict[str, Any]:
        _require_clinical_writer(current_user)
        mother = assert_mother_access(db, mother_id, current_user)

        newborn: Newborn | None = None
        if payload.newbornId:
            newborn = db.get(Newborn, payload.newbornId)
            if newborn is None or newborn.mother_id != mother.id:
                raise ApiError(404, "NEWBORN_NOT_FOUND", "Referenced newborn not found for mother.")

        anchor = payload.anchorDate or (newborn.date_of_birth if newborn else date.today())
        if newborn is not None:
            milestones = [
                ("BCG", "Birth Dose", 0, "Administer within 24 hours or at first contact"),
                ("OPV-0", "Zero Dose", 0, "Oral Polio birth dose within 15 days"),
                ("Hepatitis-B", "Birth Dose", 0, "Administer within 24 hours of birth"),
                ("Pentavalent", "Dose 1 (6 Weeks)", 42, "UIP 6-week primary immunization"),
            ]
        else:
            milestones = [
                ("TT-1 / Td-1", "Antenatal Dose 1", 0, "First maternal tetanus/diphtheria dose"),
                ("TT-2 / Td-2", "Antenatal Dose 2", 28, "Second dose 4 weeks after Dose 1"),
            ]

        existing = (
            db.execute(
                select(VaccinationRecord).where(
                    VaccinationRecord.mother_id == mother.id,
                    VaccinationRecord.newborn_id == (newborn.id if newborn else None),
                )
            )
            .scalars()
            .all()
        )
        existing_keys = {(r.vaccine_name.lower(), r.dose_label.lower()) for r in existing}

        created: list[VaccinationRecord] = []
        for v_name, dose_lbl, offset_days, note in milestones:
            if (v_name.lower(), dose_lbl.lower()) in existing_keys:
                continue
            rec = VaccinationRecord(
                mother_id=mother.id,
                newborn_id=newborn.id if newborn else None,
                vaccine_name=v_name,
                dose_label=dose_lbl,
                due_date=anchor + timedelta(days=offset_days),
                status=VaccinationStatus.UPCOMING.value,
                recorded_by_user_id=current_user.id,
                notes=note,
            )
            db.add(rec)
            created.append(rec)

        db.flush()
        all_rows = [*existing, *created]
        all_rows.sort(key=lambda r: r.due_date)
        return {
            "vaccinations": [vaccination_to_dict(r) for r in all_rows],
            "createdCount": len(created),
        }
