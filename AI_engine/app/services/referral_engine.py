"""Module 3: Automated Doctor Referral & Clinical Handoff Brief."""

from __future__ import annotations

from datetime import datetime, timezone
import json

from app.config import Settings
from app.constants import CLINICAL_DISCLAIMER
from app.schemas import (
    HandoffBullet,
    ReferralSummaryRequest,
    ReferralSummaryResponse,
    RiskScoreRequest,
    RiskScoreResponse,
    VisitRecord,
)
from app.services.llm_client import generate_safe_llm_text
from app.services.risk_engine import _sort_visits_chronologically, evaluate_clinical_risk


def _format_demographics(req: ReferralSummaryRequest) -> str:
    demo = req.patientDemographics
    bits: list[str] = []
    if demo.ageYears is not None:
        bits.append(f"{demo.ageYears}y")
    if demo.gravida is not None or demo.para is not None:
        g = demo.gravida if demo.gravida is not None else "?"
        p = demo.para if demo.para is not None else "?"
        bits.append(f"G{g}P{p}")
    bits.append(f"{req.gestationalWeeks:.0f}w gestation")
    location = ", ".join(x for x in [demo.village, demo.block] if x)
    if location:
        bits.append(location)
    return " | ".join(bits)


def _build_trajectory_summary(
    req: ReferralSummaryRequest,
    risk_result: RiskScoreResponse,
) -> str:
    ordered_visits: list[VisitRecord] = _sort_visits_chronologically(req.previousVisits)
    curr = req.currentVitals
    curr_bp = f"{int(round(curr.systolicBp))}/{int(round(curr.diastolicBp))} mmHg"
    curr_hb = f"{curr.hemoglobinGdl:.1f} g/dL"

    if not ordered_visits:
        wt_part = f", Weight {curr.weightKg:.1f} kg" if curr.weightKg is not None else ""
        return (
            f"Current snapshot: BP {curr_bp}, Hb {curr_hb}{wt_part}. "
            "No prior visit history available for longitudinal trajectory comparison."
        )

    bp_points = [
        f"{int(round(v.systolicBp))}/{int(round(v.diastolicBp))}"
        for v in ordered_visits
        if v.systolicBp is not None and v.diastolicBp is not None
    ]
    bp_points.append(f"{int(round(curr.systolicBp))}/{int(round(curr.diastolicBp))}")

    hb_points = [
        f"{v.hemoglobinGdl:.1f}"
        for v in ordered_visits
        if v.hemoglobinGdl is not None
    ]
    hb_points.append(f"{curr.hemoglobinGdl:.1f}")

    trend = risk_result.trendAnalysis
    bp_delta_str = (
        f" (delta {trend.systolicDeltaMmHg:+.0f}/{trend.diastolicDeltaMmHg:+.0f} mmHg vs last visit)"
        if trend.systolicDeltaMmHg is not None and trend.diastolicDeltaMmHg is not None
        else ""
    )
    hb_delta_str = (
        f" (delta {trend.hemoglobinDeltaGdl:+.1f} g/dL vs last visit)"
        if trend.hemoglobinDeltaGdl is not None
        else ""
    )

    segments = [
        f"BP trend across {len(bp_points)} visit(s): {' -> '.join(bp_points)} mmHg{bp_delta_str}",
        f"Hb trend across {len(hb_points)} visit(s): {' -> '.join(hb_points)} g/dL{hb_delta_str}",
    ]
    if trend.weightDeltaKg is not None:
        segments.append(f"Weight change since prior visit: {trend.weightDeltaKg:+.1f} kg")
    if trend.abnormalTrends:
        segments.append("Flagged trajectory: " + "; ".join(trend.abnormalTrends))

    return ". ".join(segments) + "."


def _build_pending_actions(risk_result: RiskScoreResponse) -> str:
    level = risk_result.riskLevel
    factors_text = " ".join(risk_result.triggeredFactors).lower()
    actions: list[str] = []

    if level == "URGENT":
        actions.append("Prioritize immediate in-person PHC medical officer assessment")
    elif level == "MONITOR":
        actions.append("Conduct priority PHC/ANM clinical review within 48 hours")
    else:
        actions.append("Continue routine scheduled ANC follow-up and MCP card documentation")

    if "blood pressure" in factors_text or "hypertension" in factors_text or "systolic" in factors_text:
        actions.append("repeat resting BP check and order urine protein/dipstick screening as clinically indicated")
    if "hemoglobin" in factors_text or "anemia" in factors_text:
        actions.append("verify hemoglobin/CBC lab status and review clinician-approved nutrition/supplement adherence")
    if "danger sign" in factors_text:
        actions.append("perform targeted maternal and fetal well-being examination for reported danger sign(s)")

    actions.append("finalize physician-approved care plan and follow-up cadence (no automated orders or prescriptions issued)")
    return "; ".join(actions).capitalize() + "."


def _build_deterministic_bullets(
    req: ReferralSummaryRequest,
    risk_result: RiskScoreResponse,
) -> list[HandoffBullet]:
    demo_str = _format_demographics(req)
    triggers = "; ".join(risk_result.triggeredFactors)
    notes_clean = " ".join(req.ashaNotes.strip().split())
    notes_part = f" ASHA field note: \"{notes_clean}\"." if notes_clean else ""

    bullet_1 = (
        f"[{risk_result.riskLevel} | Score {risk_result.riskScore}/100] "
        f"Patient ({demo_str}): {triggers}.{notes_part}"
    )
    bullet_2 = _build_trajectory_summary(req, risk_result)
    bullet_3 = _build_pending_actions(risk_result)

    return [
        HandoffBullet(section="Primary Escalation Trigger", summary=bullet_1),
        HandoffBullet(section="Longitudinal BP & Hemoglobin Trajectory", summary=bullet_2),
        HandoffBullet(section="Pending Clinical Review Actions", summary=bullet_3),
    ]


async def _try_polish_bullets_with_llm(
    *,
    req: ReferralSummaryRequest,
    risk_result: RiskScoreResponse,
    baseline_bullets: list[HandoffBullet],
    settings: Settings,
) -> list[HandoffBullet] | None:
    system_prompt = (
        "You are a clinical handoff summarizer for PHC doctors in India. "
        "Rewrite the provided 3 clinical handoff bullets into crisp, neutral medical handoff phrasing. "
        "STRICT RULES: "
        "1. Return ONLY a JSON object with keys 'trigger', 'trajectory', 'actions'. "
        "2. Preserve all exact numbers (BP, Hb, gestational weeks, deltas, score) accurately. "
        "3. NEVER diagnose any condition (do not write preeclampsia, eclampsia, gestational diabetes, etc.). "
        "4. NEVER prescribe or suggest medication names or dosages. "
        "5. Keep each bullet under 55 words."
    )
    user_prompt = json.dumps(
        {
            "riskLevel": risk_result.riskLevel,
            "riskScore": risk_result.riskScore,
            "demographics": _format_demographics(req),
            "baseline": {b.section: b.summary for b in baseline_bullets},
        }
    )

    raw = await generate_safe_llm_text(
        system_prompt=system_prompt,
        user_prompt=user_prompt,
        settings=settings,
        temperature=0.1,
        max_tokens=350,
    )
    if not raw:
        return None

    try:
        cleaned = raw.strip()
        if cleaned.startswith("```"):
            cleaned = cleaned.strip("`")
            if cleaned.lower().startswith("json"):
                cleaned = cleaned[4:].strip()
        parsed = json.loads(cleaned)
        trigger = str(parsed.get("trigger", "")).strip()
        trajectory = str(parsed.get("trajectory", "")).strip()
        actions = str(parsed.get("actions", "")).strip()
        if not (trigger and trajectory and actions):
            return None
        return [
            HandoffBullet(section="Primary Escalation Trigger", summary=trigger),
            HandoffBullet(section="Longitudinal BP & Hemoglobin Trajectory", summary=trajectory),
            HandoffBullet(section="Pending Clinical Review Actions", summary=actions),
        ]
    except Exception:
        return None


async def generate_referral_summary(
    request: ReferralSummaryRequest,
    settings: Settings,
) -> ReferralSummaryResponse:
    """Generate a structured 3-bullet clinical handoff brief for the PHC Doctor drawer."""
    risk_request = RiskScoreRequest(
        patientId=request.patientId,
        gestationalWeeks=request.gestationalWeeks,
        systolicBp=request.currentVitals.systolicBp,
        diastolicBp=request.currentVitals.diastolicBp,
        hemoglobinGdl=request.currentVitals.hemoglobinGdl,
        weightKg=request.currentVitals.weightKg,
        dangerSigns=request.dangerSigns,
        previousVisits=request.previousVisits,
    )
    risk_result = evaluate_clinical_risk(risk_request)
    bullets = _build_deterministic_bullets(request, risk_result)
    source = "offline-rules"

    if settings.llm_enabled:
        polished = await _try_polish_bullets_with_llm(
            req=request,
            risk_result=risk_result,
            baseline_bullets=bullets,
            settings=settings,
        )
        if polished is not None:
            bullets = polished
            source = "live-ai"

    formatted_brief = "\n".join(
        f"- **{bullet.section}:** {bullet.summary}" for bullet in bullets
    )

    return ReferralSummaryResponse(
        patientId=request.patientId,
        riskLevel=risk_result.riskLevel,
        riskTierColor=risk_result.riskTierColor,
        riskScore=risk_result.riskScore,
        handoffBullets=bullets,
        formattedBrief=formatted_brief,
        clinicalDisclaimer=CLINICAL_DISCLAIMER,
        source=source,
        generatedAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
