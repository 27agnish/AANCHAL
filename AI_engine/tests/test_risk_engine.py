"""Tests for Module 1: Hybrid Clinical Risk Scoring & Trend Engine."""

from app.constants import CLINICAL_DISCLAIMER
from app.schemas import RiskScoreRequest, VisitRecord
from app.services.risk_engine import evaluate_clinical_risk


def test_danger_sign_is_never_downgraded_by_normal_vitals():
    for danger_sign in [
        "Severe headache",
        "Blurred vision",
        "Face/hand swelling",
        "Vaginal bleeding",
        "Severe abdominal pain",
        "Reduced fetal movement",
    ]:
        res = evaluate_clinical_risk(
            RiskScoreRequest(
                patientId="P-DANGER",
                gestationalWeeks=32,
                systolicBp=114,
                diastolicBp=74,
                hemoglobinGdl=12.1,
                weightKg=60.0,
                dangerSigns=[danger_sign],
            )
        )
        assert res.riskLevel == "URGENT"
        assert res.riskTierColor == "RED"
        assert res.riskScore >= 78
        assert res.clinicalDisclaimer == CLINICAL_DISCLAIMER
        assert any("Reported danger sign:" in factor for factor in res.triggeredFactors)


def test_severe_hypertension_and_severe_anemia_trigger_urgent():
    htn = evaluate_clinical_risk(
        RiskScoreRequest(
            patientId="P-HTN",
            gestationalWeeks=34,
            systolicBp=164,
            diastolicBp=112,
            hemoglobinGdl=11.5,
        )
    )
    assert htn.riskLevel == "URGENT"
    assert htn.riskTierColor == "RED"

    anemia = evaluate_clinical_risk(
        RiskScoreRequest(
            patientId="P-HB",
            gestationalWeeks=26,
            systolicBp=116,
            diastolicBp=76,
            hemoglobinGdl=6.6,
        )
    )
    assert anemia.riskLevel == "URGENT"
    assert anemia.riskTierColor == "RED"


def test_moderate_thresholds_trigger_monitor():
    res = evaluate_clinical_risk(
        RiskScoreRequest(
            patientId="P-MOD",
            gestationalWeeks=28,
            systolicBp=146,
            diastolicBp=94,
            hemoglobinGdl=8.9,
            dangerSigns=["none"],
        )
    )
    assert res.riskLevel == "MONITOR"
    assert res.riskTierColor == "AMBER"
    assert 42 <= res.riskScore <= 74


def test_longitudinal_systolic_jump_and_hb_drop_trigger_monitor():
    res = evaluate_clinical_risk(
        RiskScoreRequest(
            patientId="P-TREND",
            gestationalWeeks=32,
            systolicBp=132,
            diastolicBp=84,
            hemoglobinGdl=10.1,
            weightKg=61.0,
            previousVisits=[
                VisitRecord(
                    visitedAt="2026-11-10",
                    gestationalWeeks=28,
                    systolicBp=112,
                    diastolicBp=72,
                    hemoglobinGdl=11.4,
                    weightKg=62.5,
                )
            ],
        )
    )
    assert res.riskLevel == "MONITOR"
    assert res.trendAnalysis.systolicDeltaMmHg == 20.0
    assert res.trendAnalysis.hemoglobinDeltaGdl == -1.3
    assert len(res.trendAnalysis.abnormalTrends) == 3  # BP jump, Hb drop, 3rd-trimester weight loss


def test_routine_case_is_green():
    res = evaluate_clinical_risk(
        RiskScoreRequest(
            patientId="P-ROUTINE",
            gestationalWeeks=24,
            systolicBp=116,
            diastolicBp=74,
            hemoglobinGdl=11.8,
            weightKg=56.4,
            dangerSigns=[],
            previousVisits=[
                VisitRecord(
                    visitedAt="2026-11-01",
                    gestationalWeeks=20,
                    systolicBp=112,
                    diastolicBp=72,
                    hemoglobinGdl=11.9,
                    weightKg=54.8,
                )
            ],
        )
    )
    assert res.riskLevel == "ROUTINE"
    assert res.riskTierColor == "GREEN"
    assert res.riskScore < 40
    assert "preeclampsia" not in res.recommendedNextStep.lower()
