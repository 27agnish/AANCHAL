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

    prompts = {
        "nutrition": "What food should I eat in pregnancy?",
        "anc_prep": "How should I prepare for my ANC checkup?",
        "postpartum": "What postpartum care is needed after delivery?",
        "immunization": "Which vaccines are due at 6 weeks?",
        "general_care": "How can I stay comfortable and healthy at home?",
    }
    for code in SUPPORTED_LANGUAGES:
        for role in ("mother", "asha"):
            for topic, query in prompts.items():
                res = asyncio.run(
                    handle_assistant_query(
                        AssistantRequest(
                            message=query,
                            languageCode=code,
                            role=role,
                            patientContext=PatientContext(
                                gestationalWeek=22,
                                trimester=2,
                                upcomingVaccine="Pentavalent-1" if topic == "immunization" else None,
                            ),
                        ),
                        settings,
                    )
                )
                assert res.isEmergency is False
                assert res.languageCode == code
                assert res.source == "offline-rules"
                assert res.topic == topic
                assert len(res.reply) > 25
                assert not res.reply.startswith("["), f"Bilingual bracket fallback remains for {code}/{topic}: {res.reply[:60]}"
                if code != "en":
                    assert any(ord(ch) > 127 for ch in res.reply), f"Missing non-ASCII native script for {code}/{topic}"

        emg = asyncio.run(
            handle_assistant_query(
                AssistantRequest(
                    message="I have severe headache and blurred vision",
                    languageCode=code,
                    role="mother",
                ),
                settings,
            )
        )
        assert emg.isEmergency is True
        assert emg.topic == "emergency_escalation"
        assert "108" in emg.reply
        assert "Emergency SOS" in emg.reply
        assert not emg.reply.startswith("["), f"Emergency fallback bracket remains for {code}"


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
