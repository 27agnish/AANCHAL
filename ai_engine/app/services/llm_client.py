"""Optional LLM client (Gemini / OpenAI-compatible) with strict medical safety filtering."""

from __future__ import annotations

import logging
import httpx

from app.config import Settings
from app.constants import PROHIBITED_MEDICAL_PATTERNS

logger = logging.getLogger(__name__)


def contains_prohibited_medical_advice(text: str) -> bool:
    """Return True if generated text attempts a diagnosis or medication prescription."""
    if not text or not text.strip():
        return True
    return any(pattern.search(text) for pattern in PROHIBITED_MEDICAL_PATTERNS)


async def generate_safe_llm_text(
    *,
    system_prompt: str,
    user_prompt: str,
    settings: Settings,
    temperature: float = 0.2,
    max_tokens: int = 450,
) -> str | None:
    """
    Call configured Gemini or OpenAI-compatible endpoint if LLM_API_KEY is present.
    Returns None on missing credentials, network errors, timeouts, or safety-filter violations
    so callers cleanly fall back to deterministic offline rules.
    """
    if not settings.llm_enabled:
        return None

    provider = settings.llm_provider.strip().lower()
    timeout = httpx.Timeout(settings.llm_timeout_seconds)

    try:
        async with httpx.AsyncClient(timeout=timeout) as client:
            if provider == "gemini":
                base = (
                    settings.llm_base_url.strip().rstrip("/")
                    if settings.llm_base_url.strip()
                    else "https://generativelanguage.googleapis.com/v1beta"
                )
                url = f"{base}/models/{settings.llm_model}:generateContent"
                payload = {
                    "systemInstruction": {"parts": [{"text": system_prompt}]},
                    "contents": [{"role": "user", "parts": [{"text": user_prompt}]}],
                    "generationConfig": {
                        "temperature": temperature,
                        "maxOutputTokens": max_tokens,
                    },
                }
                response = await client.post(
                    url,
                    params={"key": settings.llm_api_key.strip()},
                    json=payload,
                )
                response.raise_for_status()
                data = response.json()
                candidates = data.get("candidates") or []
                if not candidates:
                    return None
                parts = candidates[0].get("content", {}).get("parts") or []
                text = "".join(part.get("text", "") for part in parts).strip()
            else:
                base = (
                    settings.llm_base_url.strip().rstrip("/")
                    if settings.llm_base_url.strip()
                    else "https://api.openai.com/v1"
                )
                url = f"{base}/chat/completions"
                payload = {
                    "model": settings.llm_model,
                    "temperature": temperature,
                    "max_tokens": max_tokens,
                    "messages": [
                        {"role": "system", "content": system_prompt},
                        {"role": "user", "content": user_prompt},
                    ],
                }
                headers = {"Authorization": f"Bearer {settings.llm_api_key.strip()}"}
                response = await client.post(url, headers=headers, json=payload)
                response.raise_for_status()
                data = response.json()
                choices = data.get("choices") or []
                if not choices:
                    return None
                text = (choices[0].get("message", {}).get("content") or "").strip()

        if not text or contains_prohibited_medical_advice(text):
            logger.warning("LLM output rejected by clinical safety post-filter.")
            return None
        return text
    except Exception as exc:
        logger.warning("Live LLM unavailable (%s); falling back to offline-rules.", type(exc).__name__)
        return None
