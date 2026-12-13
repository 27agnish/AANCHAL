"""Hospital beds capacity router (/api/beds*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.core.exceptions import success_response
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.facility import BedCreateRequest, BedUpdateRequest
from app.services.facility_service import FacilityService

router = APIRouter(prefix="/api/beds", tags=["Hospital Beds"])


@router.get("")
def list_all_beds(db: Session = Depends(get_db)) -> JSONResponse:
    beds = FacilityService.list_beds(db)
    return success_response({"beds": beds, "total": len(beds)})


@router.get("/{hospital_id}")
def list_hospital_beds(
    hospital_id: str,
    db: Session = Depends(get_db),
) -> JSONResponse:
    beds = FacilityService.list_beds(db, hospital_id=hospital_id)
    return success_response({"beds": beds, "total": len(beds)})


@router.post("", status_code=201)
def create_bed(
    payload: BedCreateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    created = FacilityService.create_bed(db, current_user, payload)
    return success_response({"bed": created}, status_code=201)


@router.patch("/{bed_id}")
def update_bed(
    bed_id: str,
    payload: BedUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    updated = FacilityService.update_bed(db, bed_id, current_user, payload)
    return success_response({"bed": updated})
