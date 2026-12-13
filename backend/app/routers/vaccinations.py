"""Maternal & newborn immunization router (/api/vaccinations*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import success_response
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.clinical import (
    VaccinationCreateRequest,
    VaccinationScheduleGenerateRequest,
    VaccinationUpdateRequest,
)
from app.services.clinical_service import VaccinationService

router = APIRouter(prefix="/api/vaccinations", tags=["Vaccinations"])


@router.post("", status_code=201)
def create_vaccination(
    payload: VaccinationCreateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = VaccinationService.create_vaccination(db, current_user, payload)
    return success_response({"vaccination": item}, status_code=201)


@router.get("/mother/{mother_id}")
def list_mother_vaccinations(
    mother_id: str,
    status: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = VaccinationService.list_for_mother(db, mother_id, current_user, status=status)
    return success_response({"vaccinations": items, "total": len(items)})


@router.get("/newborn/{newborn_id}")
def list_newborn_vaccinations(
    newborn_id: str,
    status: str | None = Query(default=None),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = VaccinationService.list_for_newborn(db, newborn_id, current_user, status=status)
    return success_response({"vaccinations": items, "total": len(items)})


@router.patch("/{vaccination_id}")
def update_vaccination(
    vaccination_id: str,
    payload: VaccinationUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = VaccinationService.update_vaccination(db, vaccination_id, current_user, payload)
    return success_response({"vaccination": item})


@router.post("/mother/{mother_id}/generate-schedule", status_code=201)
def generate_uip_schedule(
    mother_id: str,
    payload: VaccinationScheduleGenerateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    result = VaccinationService.generate_uip_schedule(db, mother_id, current_user, payload)
    return success_response(result, status_code=201)
