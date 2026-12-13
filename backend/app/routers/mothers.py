"""Mothers CRUD router (/api/mothers*)."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import success_response
from app.database.session import get_db
from app.models.user import User, UserRole
from app.schemas.mother import (
    CareCardClaimRequest,
    MotherCreateRequest,
    MotherSelfCreateRequest,
    MotherUpdateRequest,
    PregnancyUpdateRequest,
)
from app.services.mother_service import MotherService, assert_mother_access, mother_to_dict

router = APIRouter(prefix="/api/mothers", tags=["Mothers"])


@router.get("")
def list_mothers(
    village: str | None = Query(default=None),
    search: str | None = Query(default=None),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    data = MotherService.list_mothers(
        db,
        current_user,
        village=village,
        search=search,
        page=page,
        limit=limit,
    )
    return success_response(data)


@router.get("/{mother_id}")
def get_mother(
    mother_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    mother = assert_mother_access(db, mother_id, current_user)
    return success_response({"mother": mother_to_dict(mother)})


@router.post("", status_code=201)
def create_mother(
    payload: MotherCreateRequest,
    current_user: User = Depends(
        require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])
    ),
    db: Session = Depends(get_db),
) -> JSONResponse:
    mother_dto, deduplicated = MotherService.create_mother(db, current_user, payload)
    status_code = 200 if deduplicated else 201
    return success_response(
        {"mother": mother_dto, "deduplicated": deduplicated},
        status_code=status_code,
    )


@router.put("/{mother_id}")
@router.patch("/{mother_id}")
def update_mother(
    mother_id: str,
    payload: MotherUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    updated = MotherService.update_mother(db, mother_id, current_user, payload)
    return success_response({"mother": updated})


@router.post("/self-profile", status_code=201)
def create_self_mother_profile(
    payload: MotherSelfCreateRequest,
    current_user: User = Depends(require_roles([UserRole.MOTHER])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    mother = MotherService.create_self_profile(db, current_user, payload)
    return success_response({"mother": mother}, status_code=201)


@router.post("/claim-care-card")
def claim_care_card(
    payload: CareCardClaimRequest,
    current_user: User = Depends(require_roles([UserRole.MOTHER])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    mother = MotherService.claim_care_card(db, current_user, payload)
    return success_response({"mother": mother, "linked": True})


@router.patch("/{mother_id}/pregnancy")
def update_mother_pregnancy(
    mother_id: str,
    payload: PregnancyUpdateRequest,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
    db: Session = Depends(get_db),
) -> JSONResponse:
    pregnancy = MotherService.update_pregnancy(db, mother_id, current_user, payload)
    return success_response({"pregnancy": pregnancy})
