"""Module 1: Hybrid Clinical Risk Scoring & Trend Engine."""

from __future__ import annotations

from datetime import datetime, timezone

from app.constants import CANONICAL_DANGER_SIGNS, CLINICAL_DISCLAIMER
from app.schemas import RiskScoreRequest, RiskScoreResponse, TrendAnalysis, VisitRecord

_IGNORED_SIGN_VALUES = {"none", "nil", "na", "n/a", "no", "null", "-"}


def normalize_danger_signs(raw_signs: list[str]) -> list[str]:
    """Canonicalize danger signs while preserving any unrecognized warning sign."""
    normalized: list[str] = []
    seen: set[str] = set()

    for raw in raw_signs:
        cleaned = " ".join(raw.strip().split())
        if not cleaned or cleaned.lower() in _IGNORED_SIGN_VALUES:
            continue

        lowered = cleaned.lower()
        canonical = CANONICAL_DANGER_SIGNS.get(lowered)
        if canonical is None:
            # Substring match for phrases like "mild/severe headache" or "face swelling"
            for alias, label in CANONICAL_DANGER_SIGNS.items():
                if alias in lowered:
                    canonical = label
                    break
        final_label = canonical or cleaned
        if final_label.lower() not in seen:
            seen.add(final_label.lower())
            normalized.append(final_label)

    return normalized


def _sort_visits_chronologically(visits: list[VisitRecord]) -> list[VisitRecord]:
    """Sort historical visits ascending by gestationalWeeks or visitedAt when available."""
    if len(visits) <= 1:
        return list(visits)

    has_dates = all(bool(v.visitedAt) for v in visits)
    if has_dates:
        return sorted(visits, key=lambda v: v.visitedAt or "")

    has_weeks = all(v.gestationalWeeks is not None for v in visits)
    if has_weeks:
        return sorted(visits, key=lambda v: v.gestationalWeeks or 0.0)

    return list(visits)


def _format_bp(systolic: float, diastolic: float) -> str:
    return f"{int(round(systolic))}/{int(round(diastolic))} mmHg"


def evaluate_clinical_risk(payload: RiskScoreRequest) -> RiskScoreResponse:
    """
    Evaluate maternal clinical risk using non-overridable Tier 1 guardrails,
    Tier 2 threshold + longitudinal trend rules, and Tier 3 routine care baseline.
    """
    active_danger_signs = normalize_danger_signs(payload.dangerSigns)
    ordered_visits = _sort_visits_chronologically(payload.previousVisits)

    triggered_factors: list[str] = []
    abnormal_trends: list[str] = []

    tier1_urgent = False
    tier2_monitor = False
    raw_score = 10

    # 1. Non-overridable danger signs (Tier 1)
    if active_danger_signs:
        tier1_urgent = True
        for sign in active_danger_signs:
            triggered_factors.append(f"Reported danger sign: {sign}")
        # First danger sign adds 40; additional signs add 8 each (capped reasonably)
        raw_score += 40 + max(0, len(active_danger_signs) - 1) * 8

    # 2. Blood pressure screening
    sbp = payload.systolicBp
    dbp = payload.diastolicBp
    bp_str = _format_bp(sbp, dbp)

    if sbp >= 160 or dbp >= 110:
        tier1_urgent = True
        triggered_factors.append(f"Severely elevated blood pressure ({bp_str})")
        raw_score += 45
    elif sbp >= 140 or dbp >= 90:
        if active_danger_signs:
            tier1_urgent = True
            triggered_factors.append(f"Elevated blood pressure ({bp_str})")
            raw_score += 20
        else:
            tier2_monitor = True
            triggered_factors.append(f"Moderately elevated blood pressure ({bp_str})")
            raw_score += 34

    # 3. Hemoglobin screening
    hb = payload.hemoglobinGdl
    if hb < 7.0:
        tier1_urgent = True
        triggered_factors.append(f"Critically low hemoglobin ({hb:.1f} g/dL)")
        raw_score += 42
    elif hb < 10.0:
        tier2_monitor = True
        triggered_factors.append(f"Low hemoglobin ({hb:.1f} g/dL)")
        raw_score += 16 if active_danger_signs else 30
    elif hb < 11.0:
        raw_score += 8

    # 4. Longitudinal trend analysis across previousVisits[]
    systolic_delta: float | None = None
    diastolic_delta: float | None = None
    hb_delta: float | None = None
    weight_delta: float | None = None
    weeks_between: float | None = None

    if ordered_visits:
        latest_bp_visit = next(
            (v for v in reversed(ordered_visits) if v.systolicBp is not None and v.diastolicBp is not None),
            None,
        )
        if latest_bp_visit is not None:
            systolic_delta = round(sbp - float(latest_bp_visit.systolicBp), 1)
            diastolic_delta = round(dbp - float(latest_bp_visit.diastolicBp), 1)
            if systolic_delta >= 15.0:
                tier2_monitor = True
                msg = (
                    f"Abnormal systolic BP trajectory (+{systolic_delta:.0f} mmHg "
                    f"from {int(round(float(latest_bp_visit.systolicBp)))} to {int(round(sbp))} mmHg)"
                )
                abnormal_trends.append(msg)
                triggered_factors.append(msg)
                raw_score += 18

        latest_hb_visit = next(
            (v for v in reversed(ordered_visits) if v.hemoglobinGdl is not None),
            None,
        )
        if latest_hb_visit is not None:
            hb_delta = round(hb - float(latest_hb_visit.hemoglobinGdl), 2)
            if hb_delta <= -1.0:
                tier2_monitor = True
                msg = (
                    f"Significant hemoglobin drop ({abs(hb_delta):.1f} g/dL decline "
                    f"from {float(latest_hb_visit.hemoglobinGdl):.1f} to {hb:.1f} g/dL)"
                )
                abnormal_trends.append(msg)
                triggered_factors.append(msg)
                raw_score += 16

        if payload.weightKg is not None:
            latest_wt_visit = next(
                (v for v in reversed(ordered_visits) if v.weightKg is not None),
                None,
            )
            if latest_wt_visit is not None:
                weight_delta = round(float(payload.weightKg) - float(latest_wt_visit.weightKg), 2)
                if latest_wt_visit.gestationalWeeks is not None:
                    diff_weeks = payload.gestationalWeeks - float(latest_wt_visit.gestationalWeeks)
                    if diff_weeks > 0:
                        weeks_between = round(diff_weeks, 1)

                # Third-trimester weight trajectory checks (>= 28 weeks)
                if payload.gestationalWeeks >= 28:
                    if weeks_between is not None and weeks_between >= 1.0:
                        rate_per_week = weight_delta / weeks_between
                        if weight_delta < 0 or (weeks_between >= 2.0 and rate_per_week < 0.1):
                            tier2_monitor = True
                            msg = (
                                f"Suboptimal third-trimester weight change "
                                f"({weight_delta:+.1f} kg over {weeks_between:.1f} weeks)"
                            )
                            abnormal_trends.append(msg)
                            triggered_factors.append(msg)
                            raw_score += 12
                        elif rate_per_week > 1.0:
                            tier2_monitor = True
                            msg = (
                                f"Rapid third-trimester weight gain "
                                f"({weight_delta:+.1f} kg over {weeks_between:.1f} weeks)"
                            )
                            abnormal_trends.append(msg)
                            triggered_factors.append(msg)
                            raw_score += 12
                    else:
                        if weight_delta <= -1.0:
                            tier2_monitor = True
                            msg = f"Third-trimester weight loss ({weight_delta:+.1f} kg since prior visit)"
                            abnormal_trends.append(msg)
                            triggered_factors.append(msg)
                            raw_score += 12
                        elif weight_delta >= 2.5:
                            tier2_monitor = True
                            msg = f"Rapid third-trimester weight increase ({weight_delta:+.1f} kg since prior visit)"
                            abnormal_trends.append(msg)
                            triggered_factors.append(msg)
                            raw_score += 12

    # 5. Final tier classification & invariant enforcement
    if tier1_urgent:
        risk_level = "URGENT"
        risk_tier_color = "RED"
        risk_score = max(78, min(100, int(round(raw_score))))
        recommended_next_step = (
            "Urgent PHC doctor evaluation required. Initiate one-tap referral and ensure "
            "immediate safe transport (call 108 if symptoms worsen)."
        )
    elif tier2_monitor:
        risk_level = "MONITOR"
        risk_tier_color = "AMBER"
        risk_score = max(42, min(74, int(round(raw_score))))
        recommended_next_step = (
            "Schedule priority PHC/ANM follow-up within 48 hours for repeat vitals check, "
            "dietary counseling, and clinician review of the active care plan."
        )
    else:
        risk_level = "ROUTINE"
        risk_tier_color = "GREEN"
        risk_score = max(5, min(35, int(round(raw_score))))
        if not triggered_factors:
            triggered_factors.append(
                f"Vitals within routine screening range ({bp_str}, Hb {hb:.1f} g/dL, no danger signs)"
            )
        recommended_next_step = (
            "Continue routine scheduled ANC visits, clinician-approved nutrition/supplement plan, "
            "and danger-sign awareness counseling."
        )

    return RiskScoreResponse(
        patientId=payload.patientId,
        riskLevel=risk_level,
        riskTierColor=risk_tier_color,
        riskScore=risk_score,
        triggeredFactors=triggered_factors,
        trendAnalysis=TrendAnalysis(
            systolicDeltaMmHg=systolic_delta,
            diastolicDeltaMmHg=diastolic_delta,
            hemoglobinDeltaGdl=hb_delta,
            weightDeltaKg=weight_delta,
            weeksBetweenVisits=weeks_between,
            abnormalTrends=abnormal_trends,
        ),
        recommendedNextStep=recommended_next_step,
        clinicalDisclaimer=CLINICAL_DISCLAIMER,
        source="offline-rules",
        evaluatedAt=datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    )
