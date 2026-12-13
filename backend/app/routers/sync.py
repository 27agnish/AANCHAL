"""Offline batch synchronization router wired with AI Engine risk screening."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_user
from app.core.exceptions import success_response
from app.core.rate_limiter import rate_limiter, resolve_client_ip
from app.database.session import get_db
from app.models.user import User
from app.schemas.operations import SyncBatchRequest
from app.services.ai_adapter import AiEngineAdapter
from app.services.sync_service import SyncService

router = APIRouter(prefix="/api/sync", tags=["Offline Sync"])


@router.post("/batch")
async def sync_batch(
    payload: SyncBatchRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> JSONResponse:
    rate_limiter.check_and_record("sync_batch", f"{current_user.id}:{resolve_client_ip(request)}", limit=30, window_seconds=60)
    summary = await SyncService.process_batch(
        db,
        current_user,
        payload,
        ai_risk_evaluator=AiEngineAdapter.evaluate_risk_score,
    )
    return success_response(summary)
