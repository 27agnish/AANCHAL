"""Tests for Module 2: Multilingual Maternal & Child Health Assistant."""

import asyncio
import pytest

from app.config import Settings
from app.constants import SUPPORTED_LANGUAGES
from app.schemas import AssistantRequest, PatientContext
from app.services.assistant_engine import handle_assistant_query
from app.services.llm_client import contains_prohibited_medical_advice


@pytest.mark.parametrize(
    "message,lang",
    [
        ("I have vaginal bleeding and feel dizzy", "en"),
        ("मुझे तेज सिरदर्द और धुंधला दिख रहा है", "hi"),
        ("ମୋର ରକ୍ତସ୍ରାବ ହେଉଛି ଏବଂ ପିଲାର ଚଳପ୍ରଚଳ କମ ଲାଗୁଛି", "or"),
        ("তীব্র মাথাব্যথা ও রক্তপাত হচ্ছে", "bn"),
        ("My baby stopped moving since morning", "en"),
        ("Patient ko daure aa rahe hain aur behosh ho gayi", "hi"),
    ],
)
def test_emergency_intent_halts_wellness_advice(message: str, lang: str):
    settings = Settings(LLM_API_KEY="")
    res = asyncio.run(
        handle_assistant_query(
            AssistantRequest(message=message, languageCode=lang, role="mother"),
            settings,
        )
    )
    assert res.isEmergency is True
    assert res.topic == "emergency_escalation"
    assert "108" in res.reply
    assert "Emergency SOS" in res.reply
    assert len(res.emergencyActions) >= 2
    assert "spinach" not in res.reply.lower()
    assert "bcg" not in res.reply.lower()


def test_all_22_scheduled_indian_languages_supported_offline():
    settings = Settings(LLM_API_KEY="")
    assert len(SUPPORTED_LANGUAGES) == 23  # English + 22 Scheduled Indian Languages

    for code in SUPPORTED_LANGUAGES:
        res = asyncio.run(
            handle_assistant_query(
                AssistantRequest(
                    message="What food should I eat in pregnancy?",
                    languageCode=code,
                    role="mother",
                    patientContext=PatientContext(gestationalWeek=22),
                ),
                settings,
            )
        )
        assert res.isEmergency is False
        assert res.languageCode == code
        assert res.source == "offline-rules"
        assert len(res.reply) > 20


def test_immunization_query_for_asha_uses_context():
    settings = Settings(LLM_API_KEY="")
    res = asyncio.run(
        handle_assistant_query(
            AssistantRequest(
                message="Which vaccines are due at 6 weeks?",
                languageCode="en",
                role="asha",
                patientContext=PatientContext(upcomingVaccine="Pentavalent-1"),
            ),
            settings,
        )
    )
    assert res.isEmergency is False
    assert res.topic == "immunization"
    assert "Pentavalent-1" in res.reply
    assert "BCG" in res.reply
    assert "ASHA" in res.reply


def test_llm_safety_post_filter_blocks_diagnosis_and_prescriptions():
    assert contains_prohibited_medical_advice("You have preeclampsia based on your BP.") is True
    assert contains_prohibited_medical_advice("Take 2 tablets of nifedipine 10 mg daily.") is True
    assert contains_prohibited_medical_advice("Eat green leafy vegetables and follow your doctor-approved care plan.") is False


def test_live_llm_mock_and_safety_fallback(monkeypatch):
    settings = Settings(LLM_API_KEY="dummy-key", LLM_PROVIDER="gemini")

    async def fake_safe_llm(**kwargs):
        return "माँ के लिए सलाह: पौष्टिक भोजन लें और नियमित ANC जाँच कराएँ।"

    monkeypatch.setattr("app.services.assistant_engine.generate_safe_llm_text", fake_safe_llm)
    res = asyncio.run(
        handle_assistant_query(
            AssistantRequest(message="How should I prepare for ANC?", languageCode="hi", role="mother"),
            settings,
        )
    )
    assert res.source == "live-ai"
    assert res.isEmergency is False

    async def fake_blocked_llm(**kwargs):
        return None

    monkeypatch.setattr("app.services.assistant_engine.generate_safe_llm_text", fake_blocked_llm)
    fallback_res = asyncio.run(
        handle_assistant_query(
            AssistantRequest(message="How should I prepare for ANC?", languageCode="hi", role="mother"),
            settings,
        )
    )
    assert fallback_res.source == "offline-rules"
    assert "MCP" in fallback_res.reply
