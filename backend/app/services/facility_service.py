"""Healthcare facility search, hospital details, and bed management service."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.core.exceptions import ApiError
from app.models.facility import HealthcareFacility, Hospital, HospitalBed
from app.models.user import User, UserRole
from app.schemas.facility import (
    BedCreateRequest,
    BedUpdateRequest,
    FacilityCreateRequest,
    FacilityUpdateRequest,
    HospitalCreateRequest,
)
from app.utils.geo import haversine_km


def _iso(dt: datetime | None) -> str:
    return dt.isoformat().replace("+00:00", "Z") if dt else ""


def _safe_distance_km(
    origin_lat: float | None,
    origin_lng: float | None,
    dest_lat: float | None,
    dest_lng: float | None,
) -> float | None:
    if origin_lat is None or origin_lng is None or dest_lat is None or dest_lng is None:
        return None
    try:
        return haversine_km(origin_lat, origin_lng, dest_lat, dest_lng)
    except (TypeError, ValueError):
        return None


def bed_to_dict(bed: HospitalBed) -> dict[str, Any]:
    hospital = bed.hospital
    facility = hospital.facility if hospital else None
    return {
        "id": bed.id,
        "hospitalId": bed.hospital_id,
        "hospitalName": facility.name if facility else None,
        "facilityId": facility.id if facility else None,
        "wardName": bed.ward_name,
        "bedType": bed.bed_type,
        "totalBeds": bed.total_beds or 0,
        "availableBeds": bed.available_beds or 0,
        "occupiedBeds": bed.occupied_beds or 0,
        "updatedByUserId": bed.updated_by_user_id,
        "updatedAt": _iso(bed.updated_at),
    }


def facility_to_dict(
    fac: HealthcareFacility,
    *,
    origin_lat: float | None = None,
    origin_lng: float | None = None,
) -> dict[str, Any]:
    dist = _safe_distance_km(origin_lat, origin_lng, fac.latitude, fac.longitude)

    total_avail_beds: int | None = None
    hospital_id: str | None = None
    if fac.hospital is not None:
        hospital_id = fac.hospital.id
        total_avail_beds = sum((b.available_beds or 0) for b in (fac.hospital.beds or []))

    services = list(fac.services) if isinstance(fac.services, (list, tuple)) else []
    return {
        "id": fac.id,
        "name": fac.name,
        "facilityType": fac.facility_type,
        "address": fac.address or "",
        "villageOrCity": fac.village_or_city or "",
        "district": fac.district or "",
        "state": fac.state or "",
        "pincode": fac.pincode,
        "latitude": fac.latitude,
        "longitude": fac.longitude,
        "contactPhone": fac.contact_phone or "",
        "emergencyPhone": fac.emergency_phone,
        "services": services,
        "doctorsAvailableCount": int(fac.doctors_available_count or 0),
        "is24x7": bool(fac.is_24x7),
        "isEmergencyCapable": bool(fac.is_emergency_capable),
        "isActive": bool(fac.is_active),
        "distanceKm": dist,
        "totalAvailableBeds": total_avail_beds,
        "hospitalId": hospital_id,
    }


def hospital_to_dict(
    hosp: Hospital,
    *,
    origin_lat: float | None = None,
    origin_lng: float | None = None,
) -> dict[str, Any]:
    fac = hosp.facility
    dist = (
        _safe_distance_km(origin_lat, origin_lng, fac.latitude, fac.longitude)
        if fac is not None
        else None
    )

    beds = [bed_to_dict(b) for b in (hosp.beds or [])]
    specialists = list(hosp.on_duty_specialists) if isinstance(hosp.on_duty_specialists, (list, tuple)) else []
    return {
        "id": hosp.id,
        "facilityId": hosp.facility_id,
        "hospitalCode": hosp.hospital_code,
        "registrationNumber": hosp.registration_number,
        "name": fac.name if fac else hosp.hospital_code,
        "facilityType": fac.facility_type if fac else "GOV_HOSPITAL",
        "address": fac.address if fac else "",
        "district": fac.district if fac else "",
        "latitude": fac.latitude if fac else 0.0,
        "longitude": fac.longitude if fac else 0.0,
        "contactPhone": fac.contact_phone if fac else "",
        "emergencyPhone": fac.emergency_phone if fac else None,
        "maternityWardCount": hosp.maternity_ward_count or 0,
        "nicuIncubatorCount": hosp.nicu_incubator_count or 0,
        "bloodBankUnits": hosp.blood_bank_units or 0,
        "ambulancesReady": hosp.ambulances_ready or 0,
        "onDutySpecialists": specialists,
        "beds": beds,
        "totalAvailableBeds": sum((b.available_beds or 0) for b in (hosp.beds or [])),
        "distanceKm": dist,
    }


class FacilityService:
    """Queries for healthcare facilities, hospitals, and bed capacity management."""

    @staticmethod
    def list_facilities(
        db: Session,
        *,
        facility_type: str | None = None,
        search: str | None = None,
        lat: float | None = None,
        lng: float | None = None,
        radius_km: float | None = None,
        only_emergency: bool = False,
        only_with_doctors: bool = False,
    ) -> list[dict[str, Any]]:
        stmt = (
            select(HealthcareFacility)
            .options(selectinload(HealthcareFacility.hospital).selectinload(Hospital.beds))
            .where(HealthcareFacility.is_active.is_(True))
        )
        if facility_type:
            stmt = stmt.where(HealthcareFacility.facility_type == facility_type.strip().upper())
        if only_emergency:
            stmt = stmt.where(HealthcareFacility.is_emergency_capable.is_(True))
        if only_with_doctors:
            stmt = stmt.where(HealthcareFacility.doctors_available_count > 0)

        rows = db.execute(stmt.order_by(HealthcareFacility.name.asc())).scalars().all()

        results: list[dict[str, Any]] = []
        search_lower = search.strip().lower() if search else None
        for fac in rows:
            if search_lower:
                haystack = " ".join(
                    str(part)
                    for part in [
                        fac.name,
                        fac.address,
                        fac.village_or_city,
                        fac.district,
                        *list(fac.services or []),
                    ]
                    if part
                ).lower()
                if search_lower not in haystack:
                    continue

            dto = facility_to_dict(fac, origin_lat=lat, origin_lng=lng)
            if radius_km is not None and dto["distanceKm"] is not None and dto["distanceKm"] > radius_km:
                continue
            results.append(dto)

        if lat is not None and lng is not None:
            results.sort(key=lambda item: (item["distanceKm"] is None, item["distanceKm"] or 0.0))
        return results

    @staticmethod
    def get_facility(
        db: Session,
        facility_id: str,
        *,
        lat: float | None = None,
        lng: float | None = None,
    ) -> dict[str, Any]:
        fac = (
            db.execute(
                select(HealthcareFacility)
                .options(selectinload(HealthcareFacility.hospital).selectinload(Hospital.beds))
                .where(HealthcareFacility.id == facility_id)
            )
            .scalar_one_or_none()
        )
        if fac is None:
            raise ApiError(404, "FACILITY_NOT_FOUND", "Healthcare facility not found.")
        return facility_to_dict(fac, origin_lat=lat, origin_lng=lng)

    @staticmethod
    def list_hospitals(
        db: Session,
        *,
        lat: float | None = None,
        lng: float | None = None,
    ) -> list[dict[str, Any]]:
        rows = (
            db.execute(
                select(Hospital).options(
                    selectinload(Hospital.facility),
                    selectinload(Hospital.beds).selectinload(HospitalBed.hospital).selectinload(Hospital.facility),
                )
            )
            .scalars()
            .all()
        )
        items = [hospital_to_dict(h, origin_lat=lat, origin_lng=lng) for h in rows]
        if lat is not None and lng is not None:
            items.sort(key=lambda h: (h["distanceKm"] is None, h["distanceKm"] or 0.0))
        return items

    @staticmethod
    def get_hospital(
        db: Session,
        hospital_id: str,
        *,
        lat: float | None = None,
        lng: float | None = None,
    ) -> dict[str, Any]:
        hosp = (
            db.execute(
                select(Hospital)
                .options(
                    selectinload(Hospital.facility),
                    selectinload(Hospital.beds).selectinload(HospitalBed.hospital).selectinload(Hospital.facility),
                )
                .where(Hospital.id == hospital_id)
            )
            .scalar_one_or_none()
        )
        if hosp is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", "Hospital not found.")
        return hospital_to_dict(hosp, origin_lat=lat, origin_lng=lng)

    @staticmethod
    def list_beds(db: Session, hospital_id: str | None = None) -> list[dict[str, Any]]:
        stmt = select(HospitalBed).options(
            selectinload(HospitalBed.hospital).selectinload(Hospital.facility)
        )
        if hospital_id is not None:
            if db.get(Hospital, hospital_id) is None:
                raise ApiError(404, "HOSPITAL_NOT_FOUND", "Hospital not found.")
            stmt = stmt.where(HospitalBed.hospital_id == hospital_id)
        rows = db.execute(stmt.order_by(HospitalBed.ward_name.asc())).scalars().all()
        return [bed_to_dict(b) for b in rows]

    @staticmethod
    def update_bed(
        db: Session,
        bed_id: str,
        current_user: User,
        payload: BedUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(
                403,
                "FORBIDDEN",
                "Only Hospital Administrators can update hospital bed capacity.",
            )
        bed = (
            db.execute(
                select(HospitalBed)
                .options(selectinload(HospitalBed.hospital).selectinload(Hospital.facility))
                .where(HospitalBed.id == bed_id)
            )
            .scalar_one_or_none()
        )
        if bed is None:
            raise ApiError(404, "BED_WARD_NOT_FOUND", "Hospital bed ward not found.")
        if bed.hospital and bed.hospital.admin_user_id and bed.hospital.admin_user_id != current_user.id:
            raise ApiError(403, "FORBIDDEN", "You can only update bed capacity for your assigned hospital.")

        total = payload.totalBeds if payload.totalBeds is not None else bed.total_beds
        avail = payload.availableBeds if payload.availableBeds is not None else bed.available_beds
        occ = payload.occupiedBeds if payload.occupiedBeds is not None else bed.occupied_beds

        # Auto-balance occupied/available if only one changed
        if payload.availableBeds is not None and payload.occupiedBeds is None:
            occ = max(0, total - avail)
        elif payload.occupiedBeds is not None and payload.availableBeds is None:
            avail = max(0, total - occ)

        if avail < 0 or occ < 0 or total < 0 or (avail + occ) > total:
            raise ApiError(
                400,
                "INVALID_BED_COUNTS",
                "Bed counts must be non-negative and available + occupied cannot exceed total beds.",
            )

        bed.total_beds = total
        bed.available_beds = avail
        bed.occupied_beds = occ
        if payload.wardName is not None:
            bed.ward_name = payload.wardName.strip()
        bed.updated_by_user_id = current_user.id
        db.flush()
        return bed_to_dict(bed)

    @staticmethod
    def create_facility(
        db: Session,
        current_user: User,
        payload: FacilityCreateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can register healthcare facilities.")
        fac = HealthcareFacility(
            name=payload.name.strip(),
            facility_type=payload.facilityType,
            address=payload.address.strip(),
            village_or_city=payload.villageOrCity.strip(),
            district=payload.district.strip(),
            state=payload.state.strip(),
            pincode=payload.pincode.strip() if payload.pincode else None,
            latitude=payload.latitude,
            longitude=payload.longitude,
            contact_phone=payload.contactPhone.strip(),
            emergency_phone=payload.emergencyPhone.strip() if payload.emergencyPhone else None,
            services=[s.strip() for s in payload.services if s and s.strip()],
            doctors_available_count=payload.doctorsAvailableCount,
            is_24x7=payload.is24x7,
            is_emergency_capable=payload.isEmergencyCapable,
            is_active=True,
        )
        db.add(fac)
        db.flush()
        loaded = (
            db.execute(
                select(HealthcareFacility)
                .options(selectinload(HealthcareFacility.hospital).selectinload(Hospital.beds))
                .where(HealthcareFacility.id == fac.id)
            )
            .scalar_one()
        )
        return facility_to_dict(loaded)

    @staticmethod
    def update_facility(
        db: Session,
        facility_id: str,
        current_user: User,
        payload: FacilityUpdateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can update healthcare facilities.")
        fac = (
            db.execute(
                select(HealthcareFacility)
                .options(selectinload(HealthcareFacility.hospital).selectinload(Hospital.beds))
                .where(HealthcareFacility.id == facility_id)
            )
            .scalar_one_or_none()
        )
        if fac is None:
            raise ApiError(404, "FACILITY_NOT_FOUND", "Healthcare facility not found.")
        if payload.name is not None:
            fac.name = payload.name.strip()
        if payload.address is not None:
            fac.address = payload.address.strip()
        if payload.contactPhone is not None:
            fac.contact_phone = payload.contactPhone.strip()
        if payload.emergencyPhone is not None:
            fac.emergency_phone = payload.emergencyPhone.strip()
        if payload.services is not None:
            fac.services = [s.strip() for s in payload.services if s and s.strip()]
        if payload.doctorsAvailableCount is not None:
            fac.doctors_available_count = payload.doctorsAvailableCount
        if payload.is24x7 is not None:
            fac.is_24x7 = payload.is24x7
        if payload.isEmergencyCapable is not None:
            fac.is_emergency_capable = payload.isEmergencyCapable
        if payload.isActive is not None:
            fac.is_active = payload.isActive
        db.flush()
        return facility_to_dict(fac)

    @staticmethod
    def create_hospital(
        db: Session,
        current_user: User,
        payload: HospitalCreateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Administrators can register hospitals.")
        fac = db.get(HealthcareFacility, payload.facilityId)
        if fac is None:
            raise ApiError(404, "FACILITY_NOT_FOUND", "Parent healthcare facility not found.")
        existing_fac_hosp = db.execute(
            select(Hospital).where(Hospital.facility_id == fac.id)
        ).scalar_one_or_none()
        if existing_fac_hosp is not None:
            raise ApiError(409, "HOSPITAL_ALREADY_LINKED", "This facility already has a hospital record.")
        dup_code = db.execute(
            select(Hospital).where(Hospital.hospital_code == payload.hospitalCode.strip())
        ).scalar_one_or_none()
        if dup_code is not None:
            raise ApiError(409, "HOSPITAL_CODE_EXISTS", "Hospital code already exists.")

        hosp = Hospital(
            facility_id=fac.id,
            hospital_code=payload.hospitalCode.strip(),
            registration_number=payload.registrationNumber.strip() if payload.registrationNumber else None,
            maternity_ward_count=payload.maternityWardCount,
            nicu_incubator_count=payload.nicuIncubatorCount,
            blood_bank_units=payload.bloodBankUnits,
            ambulances_ready=payload.ambulancesReady,
            on_duty_specialists=payload.onDutySpecialists,
            admin_user_id=payload.adminUserId or current_user.id,
        )
        db.add(hosp)
        db.flush()
        loaded = (
            db.execute(
                select(Hospital)
                .options(
                    selectinload(Hospital.facility),
                    selectinload(Hospital.beds).selectinload(HospitalBed.hospital).selectinload(Hospital.facility),
                )
                .where(Hospital.id == hosp.id)
            )
            .scalar_one()
        )
        return hospital_to_dict(loaded)

    @staticmethod
    def create_bed(
        db: Session,
        current_user: User,
        payload: BedCreateRequest,
    ) -> dict[str, Any]:
        if current_user.role != UserRole.ADMIN.value:
            raise ApiError(403, "FORBIDDEN", "Only Hospital Administrators can create hospital bed wards.")
        hosp = db.get(Hospital, payload.hospitalId)
        if hosp is None:
            raise ApiError(404, "HOSPITAL_NOT_FOUND", "Hospital not found.")
        if hosp.admin_user_id and hosp.admin_user_id != current_user.id:
            raise ApiError(403, "FORBIDDEN", "You can only create bed wards for your assigned hospital.")

        occ = payload.occupiedBeds if payload.occupiedBeds is not None else max(0, payload.totalBeds - payload.availableBeds)
        if payload.availableBeds < 0 or occ < 0 or (payload.availableBeds + occ) > payload.totalBeds:
            raise ApiError(
                400,
                "INVALID_BED_COUNTS",
                "Bed counts must be non-negative and available + occupied cannot exceed total beds.",
            )

        bed = HospitalBed(
            hospital_id=hosp.id,
            ward_name=payload.wardName.strip(),
            bed_type=payload.bedType,
            total_beds=payload.totalBeds,
            available_beds=payload.availableBeds,
            occupied_beds=occ,
            updated_by_user_id=current_user.id,
        )
        db.add(bed)
        db.flush()
        loaded = (
            db.execute(
                select(HospitalBed)
                .options(selectinload(HospitalBed.hospital).selectinload(Hospital.facility))
                .where(HospitalBed.id == bed.id)
            )
            .scalar_one()
        )
        return bed_to_dict(loaded)
