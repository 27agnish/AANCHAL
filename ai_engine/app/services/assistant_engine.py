"""Module 2: Multilingual Maternal & Child Health Assistant."""

from __future__ import annotations

from datetime import datetime, timezone

from app.config import Settings
from app.constants import (
    CLINICAL_DISCLAIMER,
    EMERGENCY_KEYWORDS,
    IMMUNIZATION_MILESTONES,
    LANGUAGE_ALIASES,
    SUPPORTED_LANGUAGES,
)
from app.data.multilingual_templates import (
    EMERGENCY_TEMPLATES,
    ROLE_PREFACES,
    TOPIC_TEMPLATES,
)
from app.schemas import AssistantRequest, AssistantResponse, PatientContext
from app.services.llm_client import generate_safe_llm_text

EMERGENCY_ACTIONS = [
    "Trigger Emergency SOS",
    "Call 108 Ambulance",
    "Visit nearest PHC/CHC emergency unit immediately",
]

_TOPIC_KEYWORDS: dict[str, tuple[str, ...]] = {
    "immunization": (
        "vaccine",
        "vaccination",
        "immunization",
        "immunisation",
        "tika",
        "tikakaran",
        "teeka",
        "bcg",
        "opv",
        "pentavalent",
        "mr-1",
        "mr1",
        "polio",
        "rotavirus",
        "rvv",
        "pcv",
        "ipv",
        "vitamin a",
        "टीका",
        "ଟିକା",
        "টিকা",
        "టీకా",
        "தடுப்பூசி",
        "लसीकरण",
    ),
    "nutrition": (
        "food",
        "eat",
        "diet",
        "nutrition",
        "iron",
        "ifa",
        "hemoglobin",
        "haemoglobin",
        "hb",
        "anemia",
        "anaemia",
        "calcium",
        "protein",
        "water",
        "meal",
        "khana",
        "bhojan",
        "aahar",
        "खाना",
        "भोजन",
        "आहार",
        "ଆହାର",
        "ଖାଦ୍ୟ",
        "খাবার",
        "পুষ্টি",
        "ఆహారం",
        "உணவு",
    ),
    "anc_prep": (
        "anc",
        "checkup",
        "check-up",
        "visit",
        "clinic",
        "hospital",
        "phc",
        "bp",
        "blood pressure",
        "ultrasound",
        "scan",
        "mcp",
        "mamta",
        "weight",
        "जांच",
        "जाँच",
        "चेकअप",
        "ପରୀକ୍ଷା",
        "চেকআপ",
        "పరీక్ష",
        "பரிசோதனை",
    ),
    "postpartum": (
        "postpartum",
        "delivery",
        "after birth",
        "newborn",
        "breastfeed",
        "breastfeeding",
        "milk",
        "pnc",
        "stitches",
        "prasav",
        "doodh",
        "प्रसव",
        "स्तनपान",
        "प्रसूति",
        "ପ୍ରସବ",
        "ସ୍ତନ୍ୟପାନ",
        "প্রসব",
        "স্তন্যপান",
    ),
}


def resolve_language(raw_code: str) -> tuple[str, str, str]:
    """Resolve ISO code, locale string, or language name to (code, english_name, native_name)."""
    cleaned = raw_code.strip().lower().replace("_", "-")
    base_code = cleaned.split("-")[0] if "-" in cleaned else cleaned

    if cleaned in SUPPORTED_LANGUAGES:
        meta = SUPPORTED_LANGUAGES[cleaned]
        return cleaned, meta["name"], meta["nativeName"]
    if base_code in SUPPORTED_LANGUAGES:
        meta = SUPPORTED_LANGUAGES[base_code]
        return base_code, meta["name"], meta["nativeName"]
    if cleaned in LANGUAGE_ALIASES:
        code = LANGUAGE_ALIASES[cleaned]
        meta = SUPPORTED_LANGUAGES[code]
        return code, meta["name"], meta["nativeName"]

    meta = SUPPORTED_LANGUAGES["en"]
    return "en", meta["name"], meta["nativeName"]


def detect_emergency_intent(message: str) -> bool:
    """Return True if the message mentions any maternal/newborn emergency symptom."""
    lowered = message.lower()
    return any(keyword.lower() in lowered for keyword in EMERGENCY_KEYWORDS)


def detect_topic(message: str, ctx: PatientContext | None) -> str:
    """Classify the health assistant topic deterministically."""
    lowered = message.lower()
    for topic, keywords in _TOPIC_KEYWORDS.items():
        if any(kw in lowered for kw in keywords):
            return topic
    if ctx and ctx.upcomingVaccine:
        return "immunization"
    return "general_care"


def _build_emergency_reply(lang_code: str, lang_name: str, native_name: str) -> str:
    if lang_code in EMERGENCY_TEMPLATES:
        return EMERGENCY_TEMPLATES[lang_code]
    # Scheduled Indian languages without a dedicated script block get native label + clear bilingual alert
    return (
        f"[{native_name} / {lang_name}] "
        f"{EMERGENCY_TEMPLATES['en']} "
        f"({EMERGENCY_TEMPLATES['hi']})"
    )


def _format_context_snippet(lang_code: str, ctx: PatientContext | None, topic: str) -> str:
    if ctx is None:
        return ""

    parts: list[str] = []
    if ctx.gestationalWeek is not None:
        weeks = int(round(ctx.gestationalWeek))
        if lang_code == "hi":
            parts.append(f"संदर्भ: गर्भावस्था सप्ताह {weeks} (तिमाही {ctx.trimester or '-'})।")
        elif lang_code == "or":
            parts.append(f"ସନ୍ଦର୍ଭ: ଗର୍ଭାବସ୍ଥା ସପ୍ତାହ {weeks} (ତ୍ରୈମାସିକ {ctx.trimester or '-'})।")
        elif lang_code == "bn":
            parts.append(f"প্রেক্ষাপট: গর্ভাবস্থার {weeks} সপ্তাহ (ত্রৈমাসিক {ctx.trimester or '-'})।")
        else:
            parts.append(f"Context: Gestational week {weeks} (Trimester {ctx.trimester or '-'}).")

    if ctx.upcomingVaccine and topic in {"immunization", "general_care", "postpartum"}:
        if lang_code == "hi":
            parts.append(f"अगला निर्धारित टीका: {ctx.upcomingVaccine} (कृपया MCP कार्ड साथ लाएँ)।")
        elif lang_code == "or":
            parts.append(f"ପରବର୍ତ୍ତୀ ଟିକା: {ctx.upcomingVaccine} (ଦୟାକରି MCP କାର୍ଡ ସାଙ୍ଗରେ ଆଣନ୍ତୁ)।")
        elif lang_code == "bn":
            parts.append(f"আসন্ন টিকা: {ctx.upcomingVaccine} (অনুগ্রহ করে MCP কার্ড সাথে আনুন)।")
        else:
            parts.append(f"Upcoming vaccine milestone: {ctx.upcomingVaccine} (bring your MCP card).")

    return " ".join(parts)


def _build_deterministic_reply(
    *,
    lang_code: str,
    lang_name: str,
    native_name: str,
    role: str,
    topic: str,
    ctx: PatientContext | None,
) -> str:
    topic_map = TOPIC_TEMPLATES.get(topic, TOPIC_TEMPLATES["general_care"])
    preface_map = ROLE_PREFACES.get(role, ROLE_PREFACES["mother"])

    if lang_code in topic_map:
        body = topic_map[lang_code]
        preface = preface_map.get(lang_code, preface_map["en"])
    elif lang_code in {"hi", "brx", "doi", "ks", "kok", "mai", "mr", "ne", "sa", "sd"} and "hi" in topic_map:
        # Devanagari/allied scheduled languages receive native tag + accessible Hindi & English guidance
        preface = f"[{native_name} / {lang_name}]"
        body = f"{topic_map['hi']}\n\n({topic_map['en']})"
    else:
        preface = f"[{native_name} / {lang_name}]"
        body = topic_map["en"]

    context_note = _format_context_snippet(lang_code, ctx, topic)
    role_tip = ""
    if role == "asha":
        if lang_code == "hi":
            role_tip = "ASHA नोट: परिवार को सरल भाषा में समझाएँ, MCP कार्ड अपडेट करें और किसी भी खतरे के लक्षण पर तुरंत PHC रेफरल दर्ज करें।"
        elif lang_code == "or":
            role_tip = "ASHA ନୋଟ୍: ପରିବାରକୁ ସରଳ ଭାଷାରେ ବୁଝାନ୍ତୁ, MCP କାର୍ଡ ଅପଡେଟ୍ କରନ୍ତୁ ଏବଂ ବିପଦ ସଙ୍କେତ ଦେଖିଲେ PHC ରେଫରାଲ୍ କରନ୍ତୁ।"
        else:
            role_tip = "ASHA Action: Counsel the family in plain language, update the MCP card, and escalate immediately to the PHC doctor if any danger sign appears."

    vaccine_detail = ""
    if topic == "immunization" and lang_code == "en":
        next_due = ctx.upcomingVaccine if ctx and ctx.upcomingVaccine else None
        if next_due:
            matched = next(
                (m for m in IMMUNIZATION_MILESTONES if next_due.lower() in m["vaccines"].lower()),
                None,
            )
            if matched:
                vaccine_detail = f"Schedule note ({matched['age']}): {matched['note']}"

    sections = [s for s in [preface, context_note, body, vaccine_detail, role_tip] if s]
    return "\n\n".join(sections)


def _build_llm_prompts(
    *,
    request: AssistantRequest,
    lang_code: str,
    lang_name: str,
    native_name: str,
    topic: str,
) -> tuple[str, str]:
    audience = (
        "a pregnant mother or family caregiver using simple, warm, low-literacy-friendly wording"
        if request.role == "mother"
        else "an ASHA community health worker conducting home visits"
    )
    system_prompt = (
        "You are MaaSathi, a maternal and child health decision-support assistant for India. "
        f"Respond strictly in {lang_name} ({native_name}, code: {lang_code}). "
        f"Your audience is {audience}. "
        "STRICT MEDICAL SAFETY RULES: "
        "1. NEVER diagnose any condition (do not say the user has preeclampsia, eclampsia, gestational diabetes, etc.). "
        "2. NEVER prescribe medications or alter Iron-Folic Acid (IFA), calcium, or antihypertensive dosages; "
        "always refer medication questions to the PHC doctor or ANM-approved care plan. "
        "3. Keep guidance concise (under 150 words), practical, and aligned with Indian MoHFW ANC/PNC and UIP immunization guidelines. "
        "4. Remind the user to seek immediate hospital care / Emergency SOS / 108 if danger signs occur."
    )

    ctx = request.patientContext
    safe_ctx_parts: list[str] = []
    if ctx:
        if ctx.gestationalWeek is not None:
            safe_ctx_parts.append(f"gestationalWeek={ctx.gestationalWeek}")
        if ctx.trimester is not None:
            safe_ctx_parts.append(f"trimester={ctx.trimester}")
        if ctx.upcomingVaccine:
            safe_ctx_parts.append(f"upcomingVaccine={ctx.upcomingVaccine}")
        if ctx.postpartumWeeks is not None:
            safe_ctx_parts.append(f"postpartumWeeks={ctx.postpartumWeeks}")

    ctx_str = ", ".join(safe_ctx_parts) if safe_ctx_parts else "none provided"
    user_prompt = (
        f"Topic hint: {topic}\n"
        f"Safe patient context: {ctx_str}\n"
        f"User question: {request.message}"
    )
    return system_prompt, user_prompt


async def handle_assistant_query(
    request: AssistantRequest,
    settings: Settings,
) -> AssistantResponse:
    """
    Process a multilingual maternal/child health query with mandatory emergency
    intent interception and offline deterministic fallback.
    """
    lang_code, lang_name, native_name = resolve_language(request.languageCode)
    now_iso = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")

    # Non-negotiable Emergency Intent Guardrail (halts general wellness tips)
    if detect_emergency_intent(request.message):
        return AssistantResponse(
            reply=_build_emergency_reply(lang_code, lang_name, native_name),
            languageCode=lang_code,
            languageName=lang_name,
            languageNativeName=native_name,
            role=request.role,
            isEmergency=True,
            emergencyActions=list(EMERGENCY_ACTIONS),
            topic="emergency_escalation",
            clinicalDisclaimer=CLINICAL_DISCLAIMER,
            source="offline-rules",
            respondedAt=now_iso,
        )

    topic = detect_topic(request.message, request.patientContext)

    # Optional live LLM path (strictly guarded by medical safety post-filter)
    if settings.llm_enabled:
        system_prompt, user_prompt = _build_llm_prompts(
            request=request,
            lang_code=lang_code,
            lang_name=lang_name,
            native_name=native_name,
            topic=topic,
        )
        llm_reply = await generate_safe_llm_text(
            system_prompt=system_prompt,
            user_prompt=user_prompt,
            settings=settings,
        )
        if llm_reply:
            return AssistantResponse(
                reply=llm_reply,
                languageCode=lang_code,
                languageName=lang_name,
                languageNativeName=native_name,
                role=request.role,
                isEmergency=False,
                emergencyActions=[],
                topic=topic,
                clinicalDisclaimer=CLINICAL_DISCLAIMER,
                source="live-ai",
                respondedAt=now_iso,
            )

    # Deterministic offline multilingual fallback
    offline_reply = _build_deterministic_reply(
        lang_code=lang_code,
        lang_name=lang_name,
        native_name=native_name,
        role=request.role,
        topic=topic,
        ctx=request.patientContext,
    )
    return AssistantResponse(
        reply=offline_reply,
        languageCode=lang_code,
        languageName=lang_name,
        languageNativeName=native_name,
        role=request.role,
        isEmergency=False,
        emergencyActions=[],
        topic=topic,
        clinicalDisclaimer=CLINICAL_DISCLAIMER,
        source="offline-rules",
        respondedAt=now_iso,
    )
