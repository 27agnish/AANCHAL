"""FastAPI entrypoint for the MaaSathi Clinical AI Engine microservice."""

from __future__ import annotations

from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import Settings, get_settings
from app.constants import CLINICAL_DISCLAIMER, SUPPORTED_LANGUAGES
from app.schemas import (
    AssistantRequest,
    AssistantResponse,
    ReferralSummaryRequest,
    ReferralSummaryResponse,
    RiskScoreRequest,
    RiskScoreResponse,
)
from app.services.assistant_engine import handle_assistant_query
from app.services.referral_engine import generate_referral_summary
from app.services.risk_engine import evaluate_clinical_risk


def create_app(settings: Settings | None = None) -> FastAPI:
    """Create and configure the MaaSathi Clinical AI Engine FastAPI application."""
    cfg = settings or get_settings()

    app = FastAPI(
        title=cfg.app_name,
        version="1.0.0",
        description=(
            "Clinical decision-support risk scoring, multilingual maternal/child health assistant, "
            "and automated PHC doctor referral summarization service for MaaSathi."
        ),
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=cfg.cors_origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "OPTIONS"],
        allow_headers=["*"],
    )

    def _get_cfg() -> Settings:
        return cfg

    @app.get("/health", tags=["Health"])
    @app.get("/api/v1/ai/health", tags=["Health"])
    async def health_check(active_cfg: Settings = Depends(_get_cfg)) -> dict[str, object]:
        return {
            "status": "ok",
            "service": active_cfg.app_name,
            "mode": "live-ai-with-offline-fallback" if active_cfg.llm_enabled else "offline-rules",
            "llmConfigured": active_cfg.llm_enabled,
            "supportedLanguagesCount": len(SUPPORTED_LANGUAGES),
            "clinicalDisclaimer": CLINICAL_DISCLAIMER,
        }

    @app.get("/api/v1/ai/languages", tags=["Metadata"])
    async def list_supported_languages() -> dict[str, object]:
        return {
            "languages": [
                {
                    "code": code,
                    "name": meta["name"],
                    "nativeName": meta["nativeName"],
                }
                for code, meta in SUPPORTED_LANGUAGES.items()
            ]
        }

    @app.post("/api/v1/ai/risk-score", response_model=RiskScoreResponse, tags=["Module 1: Risk Engine"])
    async def score_clinical_risk(payload: RiskScoreRequest) -> RiskScoreResponse:
        return evaluate_clinical_risk(payload)

    @app.post("/api/v1/ai/assistant", response_model=AssistantResponse, tags=["Module 2: Health Assistant"])
    async def health_assistant(
        payload: AssistantRequest,
        active_cfg: Settings = Depends(_get_cfg),
    ) -> AssistantResponse:
        return await handle_assistant_query(payload, active_cfg)

    @app.post(
        "/api/v1/ai/referral-summary",
        response_model=ReferralSummaryResponse,
        tags=["Module 3: Referral Summary"],
    )
    async def referral_summary(
        payload: ReferralSummaryRequest,
        active_cfg: Settings = Depends(_get_cfg),
    ) -> ReferralSummaryResponse:
        return await generate_referral_summary(payload, active_cfg)

    return app


app = create_app()
