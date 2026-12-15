"""HTTP adapter integrating the existing MaaSathi Clinical AI Engine microservice."""

from __future__ import annotations

import logging
from typing import Any

import httpx

from app.core.config import get_settings
from app.core.exceptions import ApiError

logger = logging.getLogger("aanchal.ai_adapter")

CLINICAL_DISCLAIMER = (
    "Automated clinical decision-support screening pending doctor review. Not a medical diagnosis."
)

# Static metadata fallback matching AI_engine/app/constants.py (does not require external LLM keys)
SUPPORTED_LANGUAGES_FALLBACK: list[dict[str, str]] = [
    {"code": "en", "name": "English", "nativeName": "English"},
    {"code": "as", "name": "Assamese", "nativeName": "অসমীয়া"},
    {"code": "bn", "name": "Bengali", "nativeName": "বাংলা"},
    {"code": "brx", "name": "Bodo", "nativeName": "बड़ो"},
    {"code": "doi", "name": "Dogri", "nativeName": "डोगरी"},
    {"code": "gu", "name": "Gujarati", "nativeName": "ગુજરાતી"},
    {"code": "hi", "name": "Hindi", "nativeName": "हिन्दी"},
    {"code": "kn", "name": "Kannada", "nativeName": "ಕನ್ನಡ"},
    {"code": "ks", "name": "Kashmiri", "nativeName": "कॉशुर"},
    {"code": "kok", "name": "Konkani", "nativeName": "कोंकणी"},
    {"code": "mai", "name": "Maithili", "nativeName": "मैथिली"},
    {"code": "ml", "name": "Malayalam", "nativeName": "മലയാളം"},
    {"code": "mni", "name": "Manipuri", "nativeName": "মৈতৈলোন্"},
    {"code": "mr", "name": "Marathi", "nativeName": "मराठी"},
    {"code": "ne", "name": "Nepali", "nativeName": "नेपाली"},
    {"code": "or", "name": "Odia", "nativeName": "ଓଡ଼ିଆ"},
    {"code": "pa", "name": "Punjabi", "nativeName": "ਪੰਜਾਬੀ"},
    {"code": "sa", "name": "Sanskrit", "nativeName": "संस्कृतम्"},
    {"code": "sat", "name": "Santali", "nativeName": "ᱥᱟᱱᱛᱟᱲᱤ"},
    {"code": "sd", "name": "Sindhi", "nativeName": "सिन्धी"},
    {"code": "ta", "name": "Tamil", "nativeName": "தமிழ்"},
    {"code": "te", "name": "Telugu", "nativeName": "తెలుగు"},
    {"code": "ur", "name": "Urdu", "nativeName": "اردو"},
]


class AiEngineAdapter:
    """Client adapter for AI engine endpoints without duplicating AI logic."""

    @staticmethod
    def _base_url() -> str:
        return get_settings().ai_engine_url.strip().rstrip("/")

    @staticmethod
    async def health() -> dict[str, Any]:
        base = AiEngineAdapter._base_url()
        if not base:
            return {
                "status": "unconfigured",
                "service": "AI Engine",
                "mode": "unavailable",
                "clinicalDisclaimer": CLINICAL_DISCLAIMER,
            }
        settings = get_settings()
        url = f"{base}/api/v1/ai/health"
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                return resp.json()
        except Exception as exc:
            logger.warning("AI engine health check unavailable: %s", type(exc).__name__)
            return {
                "status": "unreachable",
                "service": "AI Engine",
                "mode": "unavailable",
                "clinicalDisclaimer": CLINICAL_DISCLAIMER,
            }

    @staticmethod
    async def list_languages() -> dict[str, Any]:
        """Fetch supported languages from AI Engine, with reliable static metadata fallback."""
        base = AiEngineAdapter._base_url()
        if not base:
            return {"languages": SUPPORTED_LANGUAGES_FALLBACK, "source": "backend-fallback"}
        settings = get_settings()
        url = f"{base}/api/v1/ai/languages"
        try:
            timeout = min(float(settings.service_timeout_seconds), 3.0)
            async with httpx.AsyncClient(timeout=timeout) as client:
                resp = await client.get(url)
                resp.raise_for_status()
                data = resp.json()
                if isinstance(data, dict) and data.get("languages"):
                    return data
        except Exception as exc:
            logger.warning(
                "AI engine languages lookup unavailable (%s); serving fallback language list.",
                type(exc).__name__,
            )
        return {"languages": SUPPORTED_LANGUAGES_FALLBACK, "source": "backend-fallback"}

    @staticmethod
    async def evaluate_risk_score(payload: dict[str, Any]) -> dict[str, Any] | None:
        """
        Call POST /api/v1/ai/risk-score on the existing AI engine.
        Returns None when AI engine is unreachable so callers can apply safe pending screening.
        """
        base = AiEngineAdapter._base_url()
        if not base:
            return None
        settings = get_settings()
        url = f"{base}/api/v1/ai/risk-score"
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(url, json=payload)
                if 400 <= resp.status_code < 500:
                    raise ApiError(
                        400,
                        "AI_VALIDATION_ERROR",
                        "Invalid clinical risk-score payload.",
                    )
                resp.raise_for_status()
                data = resp.json()
                data.setdefault("clinicalDisclaimer", CLINICAL_DISCLAIMER)
                return data
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("AI risk-score call failed (%s); using pending safety fallback.", type(exc).__name__)
            return None

    @staticmethod
    async def ask_assistant(payload: dict[str, Any]) -> dict[str, Any]:
        """Call POST /api/v1/ai/assistant with strict non-diagnostic safety framing."""
        base = AiEngineAdapter._base_url()
        if not base:
            raise ApiError(
                503,
                "AI_ENGINE_UNAVAILABLE",
                "Health assistant service is temporarily unavailable. If you have any danger signs, tap Emergency SOS or call 108 immediately.",
            )
        settings = get_settings()
        url = f"{base}/api/v1/ai/assistant"
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(url, json=payload)
                if 400 <= resp.status_code < 500:
                    raise ApiError(400, "AI_VALIDATION_ERROR", "Invalid health assistant request.")
                resp.raise_for_status()
                data = resp.json()
                data.setdefault("clinicalDisclaimer", CLINICAL_DISCLAIMER)
                return data
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("AI assistant call failed (%s).", type(exc).__name__)
            raise ApiError(
                503,
                "AI_ENGINE_UNAVAILABLE",
                "Health assistant service is temporarily unavailable. If you have any danger signs, tap Emergency SOS or call 108 immediately.",
            ) from exc

    @staticmethod
    async def generate_referral_summary(payload: dict[str, Any]) -> dict[str, Any] | None:
        """Call POST /api/v1/ai/referral-summary on the existing AI engine."""
        base = AiEngineAdapter._base_url()
        if not base:
            return None
        settings = get_settings()
        url = f"{base}/api/v1/ai/referral-summary"
        try:
            async with httpx.AsyncClient(timeout=settings.service_timeout_seconds) as client:
                resp = await client.post(url, json=payload)
                if 400 <= resp.status_code < 500:
                    raise ApiError(400, "AI_VALIDATION_ERROR", "Invalid referral summary payload.")
                resp.raise_for_status()
                data = resp.json()
                data.setdefault("clinicalDisclaimer", CLINICAL_DISCLAIMER)
                return data
        except ApiError:
            raise
        except Exception as exc:
            logger.warning("AI referral-summary call failed (%s); continuing without AI brief.", type(exc).__name__)
            return None
