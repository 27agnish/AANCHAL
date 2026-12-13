"""Newborn delivery record router (/api/newborns*, /api/mothers/{mother_id}/newborns)."""

from __future__ import annotations

from fastapi import APIRouter, Depends
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import success_response
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.clinical import NewbornCreateRequest, NewbornUpdateRequest
from app.services.clinical_service import NewbornService

router = APIRouter(tags=["Newborns"])


@router.post("/api/newborns", status_code=201)
def create_newborn(
    payload: NewbornCreateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = NewbornService.create_newborn(db, current_user, payload)
    return success_response({"newborn": item}, status_code=201)


@router.get("/api/mothers/{mother_id}/newborns")
def list_mother_newborns(
    mother_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    items = NewbornService.list_for_mother(db, mother_id, current_user)
    return success_response({"newborns": items, "total": len(items)})


@router.get("/api/newborns/{newborn_id}")
def get_newborn(
    newborn_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = NewbornService.get_newborn(db, newborn_id, current_user)
    return success_response({"newborn": item})


@router.patch("/api/newborns/{newborn_id}")
def update_newborn(
    newborn_id: str,
    payload: NewbornUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    item = NewbornService.update_newborn(db, newborn_id, current_user, payload)
    return success_response({"newborn": item})
