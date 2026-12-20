"""Healthcare facilities and hospitals router (/api/facilities*, /api/hospitals*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.exceptions import ApiError, success_response
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.facility import FacilityCreateRequest, FacilityUpdateRequest, HospitalCreateRequest
from app.services.facility_service import FacilityService
from app.utils.geo import validate_coordinates

router = APIRouter(tags=["Facilities & Hospitals"])


def _validate_coord_pair(lat: float | None, lng: float | None) -> tuple[float | None, float | None]:
    if (lat is None) ^ (lng is None):
        raise ApiError(
            422,
            "VALIDATION_ERROR",
            "Both lat and lng query parameters must be provided together.",
        )
    if lat is not None and lng is not None:
        try:
            return validate_coordinates(lat, lng)
        except ValueError as exc:
            raise ApiError(422, "VALIDATION_ERROR", str(exc)) from exc
    return None, None


@router.get("/api/facilities")
def list_facilities(
    facilityType: str | None = Query(default=None),
    search: str | None = Query(default=None),
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    radiusKm: float | None = Query(default=None, gt=0, le=500),
    onlyEmergency: bool = Query(default=False),
    onlyWithDoctors: bool = Query(default=False),
    db: Session = Depends(get_db),
) -> JSONResponse:
    valid_lat, valid_lng = _validate_coord_pair(lat, lng)
    items = FacilityService.list_facilities(
        db,
        facility_type=facilityType,
        search=search,
        lat=valid_lat,
        lng=valid_lng,
        radius_km=radiusKm,
        only_emergency=onlyEmergency,
        only_with_doctors=onlyWithDoctors,
    )
    return success_response({"facilities": items, "total": len(items)})


@router.get("/api/facilities/{facility_id}")
def get_facility(
    facility_id: str,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    db: Session = Depends(get_db),
) -> JSONResponse:
    valid_lat, valid_lng = _validate_coord_pair(lat, lng)
    item = FacilityService.get_facility(db, facility_id, lat=valid_lat, lng=valid_lng)
    return success_response({"facility": item})


@router.get("/api/hospitals")
def list_hospitals(
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    db: Session = Depends(get_db),
) -> JSONResponse:
    valid_lat, valid_lng = _validate_coord_pair(lat, lng)
    items = FacilityService.list_hospitals(db, lat=valid_lat, lng=valid_lng)
    return success_response({"hospitals": items, "total": len(items)})


@router.get("/api/hospitals/{hospital_id}")
def get_hospital(
    hospital_id: str,
    lat: float | None = Query(default=None, ge=-90, le=90),
    lng: float | None = Query(default=None, ge=-180, le=180),
    db: Session = Depends(get_db),
) -> JSONResponse:
    valid_lat, valid_lng = _validate_coord_pair(lat, lng)
    item = FacilityService.get_hospital(db, hospital_id, lat=valid_lat, lng=valid_lng)
    return success_response({"hospital": item})


@router.post("/api/facilities", status_code=201)
def create_facility(
    payload: FacilityCreateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = FacilityService.create_facility(db, current_user, payload)
    return success_response({"facility": item}, status_code=201)


@router.patch("/api/facilities/{facility_id}")
def update_facility(
    facility_id: str,
    payload: FacilityUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = FacilityService.update_facility(db, facility_id, current_user, payload)
    return success_response({"facility": item})


@router.post("/api/hospitals", status_code=201)
def create_hospital(
    payload: HospitalCreateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = FacilityService.create_hospital(db, current_user, payload)
    return success_response({"hospital": item}, status_code=201)
