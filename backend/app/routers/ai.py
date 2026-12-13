"""Authenticated gateway router for the existing MaaSathi Clinical AI Engine."""

from __future__ import annotations

from typing import Any, Literal

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse
from pydantic import BaseModel, Field

from app.core.dependencies import get_current_user, require_roles
from app.core.exceptions import success_response
from app.core.rate_limiter import rate_limiter, resolve_client_ip
from app.models.user import User, UserRole
from app.services.ai_adapter import AiEngineAdapter

router = APIRouter(prefix="/api/ai", tags=["Clinical AI Adapter"])


class AssistantGatewayRequest(BaseModel):
    message: str = Field(..., min_length=1, max_length=2000)
    languageCode: str = Field(default="en", min_length=2, max_length=32)
    role: Literal["mother", "asha"] = "mother"
    patientContext: dict[str, Any] | None = None


@router.get("/health")
async def ai_health() -> JSONResponse:
    data = await AiEngineAdapter.health()
    return success_response(data)


@router.get("/languages")
async def ai_languages() -> JSONResponse:
    data = await AiEngineAdapter.list_languages()
    return success_response(data)


@router.post("/risk-score")
async def ai_risk_score(
    payload: dict[str, Any],
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
) -> JSONResponse:
    rate_limiter.check_and_record("ai_risk", f"{current_user.id}:{resolve_client_ip(request)}", limit=60, window_seconds=60)
    data = await AiEngineAdapter.evaluate_risk_score(payload)
    if data is None:
        return success_response(
            {
                "available": False,
                "message": "AI risk engine unreachable; use /api/checkups for safe pending-review screening.",
            },
            status_code=503,
        )
    return success_response(data)


@router.post("/assistant")
async def ai_assistant(
    payload: AssistantGatewayRequest,
    request: Request,
    current_user: User = Depends(get_current_user),
) -> JSONResponse:
    rate_limiter.check_and_record("ai_assistant", f"{current_user.id}:{resolve_client_ip(request)}", limit=40, window_seconds=60)
    # Never trust frontend role if user is a MOTHER
    effective_role = "mother" if current_user.role == UserRole.MOTHER.value else payload.role
    data = await AiEngineAdapter.ask_assistant(
        {
            "message": payload.message,
            "languageCode": payload.languageCode,
            "role": effective_role,
            "patientContext": payload.patientContext,
        }
    )
    return success_response(data)


@router.post("/referral-summary")
async def ai_referral_summary(
    payload: dict[str, Any],
    request: Request,
    current_user: User = Depends(require_roles([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
) -> JSONResponse:
    rate_limiter.check_and_record("ai_referral", f"{current_user.id}:{resolve_client_ip(request)}", limit=40, window_seconds=60)
    data = await AiEngineAdapter.generate_referral_summary(payload)
    if data is None:
        return success_response(
            {"available": False, "message": "AI referral summary service is currently unavailable."},
            status_code=503,
        )
    return success_response(data)
