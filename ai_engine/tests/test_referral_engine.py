"""Tests for Module 3: Automated Doctor Referral & Clinical Handoff Brief."""

import asyncio

from app.config import Settings
from app.constants import CLINICAL_DISCLAIMER
from app.schemas import (
    CurrentVitals,
    PatientDemographics,
    ReferralSummaryRequest,
    VisitRecord,
)
from app.services.referral_engine import generate_referral_summary


def test_referral_summary_generates_three_structured_bullets_without_diagnosis_or_rx():
    settings = Settings(LLM_API_KEY="")
    req = ReferralSummaryRequest(
        patientId="P-101",
        patientDemographics=PatientDemographics(
            ageYears=26,
            gravida=2,
            para=1,
            village="Sundargarh",
            block="Hemgir",
        ),
        gestationalWeeks=32,
        currentVitals=CurrentVitals(
            systolicBp=154,
            diastolicBp=98,
            hemoglobinGdl=8.1,
            weightKg=61.0,
        ),
        dangerSigns=["Severe headache"],
        ashaNotes="Mother reported persistent frontal headache since morning.",
        previousVisits=[
            VisitRecord(
                visitedAt="2026-11-12",
                gestationalWeeks=28,
                systolicBp=126,
                diastolicBp=80,
                hemoglobinGdl=9.4,
                weightKg=59.2,
            )
        ],
    )

    res = asyncio.run(generate_referral_summary(req, settings))
    assert res.riskLevel == "URGENT"
    assert res.riskScore == 86
    assert len(res.handoffBullets) == 3
    assert res.handoffBullets[0].section == "Primary Escalation Trigger"
    assert res.handoffBullets[1].section == "Longitudinal BP & Hemoglobin Trajectory"
    assert res.handoffBullets[2].section == "Pending Clinical Review Actions"
    assert "126/80 -> 154/98" in res.handoffBullets[1].summary
    assert "9.4 -> 8.1" in res.handoffBullets[1].summary
    assert res.clinicalDisclaimer == CLINICAL_DISCLAIMER

    combined = res.formattedBrief.lower()
    for banned in ("preeclampsia", "eclampsia", "nifedipine", "labetalol", "prescribe"):
        assert banned not in combined


def test_referral_summary_handles_no_previous_visits():
    settings = Settings(LLM_API_KEY="")
    req = ReferralSummaryRequest(
        patientId="P-NEW",
        gestationalWeeks=20,
        currentVitals=CurrentVitals(
            systolicBp=118,
            diastolicBp=76,
            hemoglobinGdl=11.4,
        ),
    )
    res = asyncio.run(generate_referral_summary(req, settings))
    assert res.riskLevel == "ROUTINE"
    assert len(res.handoffBullets) == 3
    assert "No prior visit history available" in res.handoffBullets[1].summary
