"""Pydantic v2 request and response schemas for MaaSathi AI Engine modules."""

from typing import Literal
from pydantic import BaseModel, ConfigDict, Field, model_validator


class VisitRecord(BaseModel):
    """Historical antenatal visit vitals for longitudinal trajectory analysis."""

    model_config = ConfigDict(extra="ignore")

    visitedAt: str | None = Field(default=None, description="ISO timestamp or YYYY-MM-DD visit date")
    gestationalWeeks: float | None = Field(default=None, ge=0, le=45)
    systolicBp: float | None = Field(default=None, ge=40, le=300)
    diastolicBp: float | None = Field(default=None, ge=20, le=200)
    hemoglobinGdl: float | None = Field(default=None, ge=1.0, le=25.0)
    weightKg: float | None = Field(default=None, ge=20.0, le=250.0)
    dangerSigns: list[str] = Field(default_factory=list)


# ---------------------------------------------------------------------------
# Module 1: Hybrid Clinical Risk Scoring & Trend Engine
# ---------------------------------------------------------------------------


class RiskScoreRequest(BaseModel):
    """Request payload for POST /api/v1/ai/risk-score."""

    model_config = ConfigDict(extra="ignore")

    patientId: str = Field(..., min_length=1, max_length=128)
    gestationalWeeks: float = Field(..., ge=0, le=45)
    systolicBp: float = Field(..., ge=40, le=300)
    diastolicBp: float = Field(..., ge=20, le=200)
    hemoglobinGdl: float = Field(..., ge=1.0, le=25.0)
    weightKg: float | None = Field(default=None, ge=20.0, le=250.0)
    dangerSigns: list[str] = Field(default_factory=list)
    previousVisits: list[VisitRecord] = Field(default_factory=list)


class TrendAnalysis(BaseModel):
    """Longitudinal vitals deltas compared to prior recorded visit."""

    systolicDeltaMmHg: float | None = None
    diastolicDeltaMmHg: float | None = None
    hemoglobinDeltaGdl: float | None = None
    weightDeltaKg: float | None = None
    weeksBetweenVisits: float | None = None
    abnormalTrends: list[str] = Field(default_factory=list)


class RiskScoreResponse(BaseModel):
    """Structured clinical decision-support screening output."""

    patientId: str
    riskLevel: Literal["URGENT", "MONITOR", "ROUTINE"]
    riskTierColor: Literal["RED", "AMBER", "GREEN"]
    riskScore: int = Field(..., ge=0, le=100)
    triggeredFactors: list[str]
    trendAnalysis: TrendAnalysis
    recommendedNextStep: str
    clinicalDisclaimer: str
    source: Literal["live-ai", "offline-rules"] = "offline-rules"
    evaluatedAt: str


# ---------------------------------------------------------------------------
# Module 2: Multilingual Maternal & Child Health Assistant
# ---------------------------------------------------------------------------


class PatientContext(BaseModel):
    """Safe, non-diagnostic clinical context passed to the health assistant."""

    model_config = ConfigDict(extra="ignore")

    gestationalWeek: float | None = Field(default=None, ge=0, le=45)
    gestationalWeeks: float | None = Field(default=None, ge=0, le=45)
    trimester: int | None = Field(default=None, ge=1, le=3)
    upcomingVaccine: str | None = Field(default=None, max_length=120)
    postpartumWeeks: float | None = Field(default=None, ge=0, le=52)

    @model_validator(mode="after")
    def sync_gestational_fields(self) -> "PatientContext":
        if self.gestationalWeek is None and self.gestationalWeeks is not None:
            self.gestationalWeek = self.gestationalWeeks
        if self.trimester is None and self.gestationalWeek is not None:
            if self.gestationalWeek < 13:
                self.trimester = 1
            elif self.gestationalWeek < 28:
                self.trimester = 2
            else:
                self.trimester = 3
        return self


class AssistantRequest(BaseModel):
    """Request payload for POST /api/v1/ai/assistant."""

    model_config = ConfigDict(extra="ignore")

    message: str = Field(..., min_length=1, max_length=2000)
    languageCode: str = Field(default="en", min_length=2, max_length=32)
    role: Literal["mother", "asha"] = "mother"
    patientContext: PatientContext | None = None


class AssistantResponse(BaseModel):
    """Multilingual maternal & child health assistant response."""

    reply: str
    languageCode: str
    languageName: str
    languageNativeName: str
    role: Literal["mother", "asha"]
    isEmergency: bool
    emergencyActions: list[str] = Field(default_factory=list)
    topic: str
    clinicalDisclaimer: str
    source: Literal["live-ai", "offline-rules"]
    respondedAt: str


# ---------------------------------------------------------------------------
# Module 3: Automated Doctor Referral & Clinical Handoff Brief
# ---------------------------------------------------------------------------


class PatientDemographics(BaseModel):
    """Non-sensitive demographic context for PHC doctor handoff brief."""

    model_config = ConfigDict(extra="ignore")

    ageYears: int | None = Field(default=None, ge=12, le=60)
    gravida: int | None = Field(default=None, ge=0, le=20)
    para: int | None = Field(default=None, ge=0, le=20)
    village: str | None = Field(default=None, max_length=120)
    block: str | None = Field(default=None, max_length=120)
    preferredLanguage: str | None = Field(default=None, max_length=32)


class CurrentVitals(BaseModel):
    """Current visit vitals snapshot for referral handoff."""

    model_config = ConfigDict(extra="ignore")

    systolicBp: float = Field(..., ge=40, le=300)
    diastolicBp: float = Field(..., ge=20, le=200)
    hemoglobinGdl: float = Field(..., ge=1.0, le=25.0)
    weightKg: float | None = Field(default=None, ge=20.0, le=250.0)
    heartRateBpm: float | None = Field(default=None, ge=30, le=220)


class ReferralSummaryRequest(BaseModel):
    """Request payload for POST /api/v1/ai/referral-summary."""

    model_config = ConfigDict(extra="ignore")

    patientId: str = Field(..., min_length=1, max_length=128)
    patientDemographics: PatientDemographics = Field(default_factory=PatientDemographics)
    gestationalWeeks: float = Field(..., ge=0, le=45)
    currentVitals: CurrentVitals
    dangerSigns: list[str] = Field(default_factory=list)
    ashaNotes: str = Field(default="", max_length=2000)
    previousVisits: list[VisitRecord] = Field(default_factory=list)


class HandoffBullet(BaseModel):
    """Structured clinical handoff bullet for the PHC Doctor drawer."""

    section: Literal[
        "Primary Escalation Trigger",
        "Longitudinal BP & Hemoglobin Trajectory",
        "Pending Clinical Review Actions",
    ]
    summary: str


class ReferralSummaryResponse(BaseModel):
    """Structured 3-bullet PHC clinical handoff brief."""

    patientId: str
    riskLevel: Literal["URGENT", "MONITOR", "ROUTINE"]
    riskTierColor: Literal["RED", "AMBER", "GREEN"]
    riskScore: int = Field(..., ge=0, le=100)
    handoffBullets: list[HandoffBullet] = Field(..., min_length=3, max_length=3)
    formattedBrief: str
    clinicalDisclaimer: str
    source: Literal["live-ai", "offline-rules"]
    generatedAt: str
