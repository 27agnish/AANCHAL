/**
 * Reference Frontend Integration Service for MaaSathi (`frontend/src/services/aiService.js`)
 *
 * Connects `/mother`, `/asha`, and `/doctor` workflows to the MaaSathi FastAPI AI Engine
 * (`VITE_AI_API_URL=http://localhost:8000/api/v1`) with deterministic offline fallback parity
 * (`source: 'live-ai' | 'offline-rules'`).
 */

const API_BASE_URL =
  (typeof import.meta !== 'undefined' && import.meta.env?.VITE_AI_API_URL) ||
  'http://localhost:8000/api/v1';

export const CLINICAL_DISCLAIMER =
  'Automated clinical decision-support screening pending doctor review. Not a medical diagnosis.';

const EMERGENCY_KEYWORDS = [
  'bleeding',
  'severe headache',
  'blurred vision',
  'blurry vision',
  'seizure',
  'seizures',
  'convulsion',
  'fits',
  'unconscious',
  'fainting',
  'reduced fetal movement',
  'no fetal movement',
  'baby not moving',
  'severe abdominal pain',
  'खून',
  'रक्तस्राव',
  'तेज सिरदर्द',
  'धुंधला',
  'दौरे',
  'बेहोश',
  'बच्चा हिल नहीं',
  'ରକ୍ତସ୍ରାବ',
  'ପ୍ରବଳ ମୁଣ୍ଡବିନ୍ଧା',
  'ଝାପସା',
  'ବାତ',
  'ଅଚେତ',
  'ପିଲାର ଚଳପ୍ରଚଳ',
  'রক্তপাত',
  'তীব্র মাথাব্যথা',
  'ঝাপসা',
  'খিঁচুনি',
  'অজ্ঞান',
  'বাচ্চার নড়াচড়া',
];

export function evaluateRiskOffline(payload) {
  const activeDangerSigns = (payload.dangerSigns || [])
    .map((s) => String(s || '').trim())
    .filter((s) => s && !['none', 'nil', 'na', 'n/a', 'no', 'null', '-'].includes(s.toLowerCase()));

  const triggeredFactors = [];
  const abnormalTrends = [];
  let tier1 = false;
  let tier2 = false;
  let rawScore = 10;

  if (activeDangerSigns.length > 0) {
    tier1 = true;
    activeDangerSigns.forEach((sign) => triggeredFactors.push(`Reported danger sign: ${sign}`));
    rawScore += 40 + Math.max(0, activeDangerSigns.length - 1) * 8;
  }

  const sbp = Number(payload.systolicBp);
  const dbp = Number(payload.diastolicBp);
  const hb = Number(payload.hemoglobinGdl);
  const bpStr = `${Math.round(sbp)}/${Math.round(dbp)} mmHg`;

  if (sbp >= 160 || dbp >= 110) {
    tier1 = true;
    triggeredFactors.push(`Severely elevated blood pressure (${bpStr})`);
    rawScore += 45;
  } else if (sbp >= 140 || dbp >= 90) {
    if (activeDangerSigns.length > 0) {
      tier1 = true;
      triggeredFactors.push(`Elevated blood pressure (${bpStr})`);
      rawScore += 20;
    } else {
      tier2 = true;
      triggeredFactors.push(`Moderately elevated blood pressure (${bpStr})`);
      rawScore += 34;
    }
  }

  if (hb < 7.0) {
    tier1 = true;
    triggeredFactors.push(`Critically low hemoglobin (${hb.toFixed(1)} g/dL)`);
    rawScore += 42;
  } else if (hb < 10.0) {
    tier2 = true;
    triggeredFactors.push(`Low hemoglobin (${hb.toFixed(1)} g/dL)`);
    rawScore += activeDangerSigns.length > 0 ? 16 : 30;
  } else if (hb < 11.0) {
    rawScore += 8;
  }

  const visits = Array.isArray(payload.previousVisits) ? payload.previousVisits : [];
  let systolicDeltaMmHg = null;
  let hemoglobinDeltaGdl = null;
  let weightDeltaKg = null;

  if (visits.length > 0) {
    const prevBp = [...visits].reverse().find((v) => v.systolicBp != null && v.diastolicBp != null);
    if (prevBp) {
      systolicDeltaMmHg = Number((sbp - Number(prevBp.systolicBp)).toFixed(1));
      if (systolicDeltaMmHg >= 15) {
        tier2 = true;
        const msg = `Abnormal systolic BP trajectory (+${Math.round(systolicDeltaMmHg)} mmHg)`;
        abnormalTrends.push(msg);
        triggeredFactors.push(msg);
        rawScore += 18;
      }
    }

    const prevHb = [...visits].reverse().find((v) => v.hemoglobinGdl != null);
    if (prevHb) {
      hemoglobinDeltaGdl = Number((hb - Number(prevHb.hemoglobinGdl)).toFixed(2));
      if (hemoglobinDeltaGdl <= -1.0) {
        tier2 = true;
        const msg = `Significant hemoglobin drop (${Math.abs(hemoglobinDeltaGdl).toFixed(1)} g/dL decline)`;
        abnormalTrends.push(msg);
        triggeredFactors.push(msg);
        rawScore += 16;
      }
    }

    if (payload.weightKg != null) {
      const prevWt = [...visits].reverse().find((v) => v.weightKg != null);
      if (prevWt) {
        weightDeltaKg = Number((Number(payload.weightKg) - Number(prevWt.weightKg)).toFixed(2));
        if (Number(payload.gestationalWeeks) >= 28 && (weightDeltaKg <= -1.0 || weightDeltaKg >= 2.5)) {
          tier2 = true;
          const msg = `Abnormal third-trimester weight change (${weightDeltaKg > 0 ? '+' : ''}${weightDeltaKg.toFixed(1)} kg)`;
          abnormalTrends.push(msg);
          triggeredFactors.push(msg);
          rawScore += 12;
        }
      }
    }
  }

  let riskLevel = 'ROUTINE';
  let riskTierColor = 'GREEN';
  let riskScore = Math.max(5, Math.min(35, Math.round(rawScore)));
  let recommendedNextStep =
    'Continue routine scheduled ANC visits, clinician-approved nutrition/supplement plan, and danger-sign awareness counseling.';

  if (tier1) {
    riskLevel = 'URGENT';
    riskTierColor = 'RED';
    riskScore = Math.max(78, Math.min(100, Math.round(rawScore)));
    recommendedNextStep =
      'Urgent PHC doctor evaluation required. Initiate one-tap referral and ensure immediate safe transport (call 108 if symptoms worsen).';
  } else if (tier2) {
    riskLevel = 'MONITOR';
    riskTierColor = 'AMBER';
    riskScore = Math.max(42, Math.min(74, Math.round(rawScore)));
    recommendedNextStep =
      'Schedule priority PHC/ANM follow-up within 48 hours for repeat vitals check and clinician review of the active care plan.';
  } else if (triggeredFactors.length === 0) {
    triggeredFactors.push(`Vitals within routine screening range (${bpStr}, Hb ${hb.toFixed(1)} g/dL, no danger signs)`);
  }

  return {
    patientId: payload.patientId,
    riskLevel,
    riskTierColor,
    riskScore,
    triggeredFactors,
    trendAnalysis: {
      systolicDeltaMmHg,
      hemoglobinDeltaGdl,
      weightDeltaKg,
      abnormalTrends,
    },
    recommendedNextStep,
    clinicalDisclaimer: CLINICAL_DISCLAIMER,
    source: 'offline-rules',
    evaluatedAt: new Date().toISOString(),
  };
}

export async function evaluateRisk(payload) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/risk-score`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    return { ...data, source: data.source || 'offline-rules' };
  } catch {
    return evaluateRiskOffline(payload);
  }
}

export async function askHealthAssistant(payload) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/assistant`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch {
    const lowered = String(payload.message || '').toLowerCase();
    const isEmergency = EMERGENCY_KEYWORDS.some((kw) => lowered.includes(kw));
    if (isEmergency) {
      return {
        reply:
          "URGENT WARNING: The symptoms you mentioned may be a serious maternal danger sign. Stop normal home activities and seek immediate medical evaluation at the nearest PHC/hospital. Tap 'Emergency SOS' or call 108 ambulance right now.",
        languageCode: payload.languageCode || 'en',
        role: payload.role || 'mother',
        isEmergency: true,
        emergencyActions: ['Trigger Emergency SOS', 'Call 108 Ambulance'],
        topic: 'emergency_escalation',
        clinicalDisclaimer: CLINICAL_DISCLAIMER,
        source: 'offline-rules',
        respondedAt: new Date().toISOString(),
      };
    }

    return {
      reply:
        'Offline Guidance: Eat iron- and protein-rich meals, carry your MCP card for scheduled ANC/immunization visits, follow your doctor/ANM-approved care plan, and contact 108/PHC immediately if any danger sign occurs.',
      languageCode: payload.languageCode || 'en',
      role: payload.role || 'mother',
      isEmergency: false,
      emergencyActions: [],
      topic: 'general_care',
      clinicalDisclaimer: CLINICAL_DISCLAIMER,
      source: 'offline-rules',
      respondedAt: new Date().toISOString(),
    };
  }
}

export async function generateReferralSummary(payload) {
  try {
    const res = await fetch(`${API_BASE_URL}/ai/referral-summary`, {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify(payload),
    });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } catch {
    const risk = evaluateRiskOffline({
      patientId: payload.patientId,
      gestationalWeeks: payload.gestationalWeeks,
      systolicBp: payload.currentVitals?.systolicBp,
      diastolicBp: payload.currentVitals?.diastolicBp,
      hemoglobinGdl: payload.currentVitals?.hemoglobinGdl,
      weightKg: payload.currentVitals?.weightKg,
      dangerSigns: payload.dangerSigns,
      previousVisits: payload.previousVisits,
    });
    const handoffBullets = [
      {
        section: 'Primary Escalation Trigger',
        summary: `[${risk.riskLevel} | Score ${risk.riskScore}/100] ${risk.triggeredFactors.join('; ')}.`,
      },
      {
        section: 'Longitudinal BP & Hemoglobin Trajectory',
        summary:
          risk.trendAnalysis.abnormalTrends.length > 0
            ? risk.trendAnalysis.abnormalTrends.join('; ')
            : `Current vitals: BP ${payload.currentVitals?.systolicBp}/${payload.currentVitals?.diastolicBp} mmHg, Hb ${payload.currentVitals?.hemoglobinGdl} g/dL.`,
      },
      {
        section: 'Pending Clinical Review Actions',
        summary: `${risk.recommendedNextStep} (No automated prescriptions issued.)`,
      },
    ];
    return {
      patientId: payload.patientId,
      riskLevel: risk.riskLevel,
      riskTierColor: risk.riskTierColor,
      riskScore: risk.riskScore,
      handoffBullets,
      formattedBrief: handoffBullets.map((b) => `- **${b.section}:** ${b.summary}`).join('\n'),
      clinicalDisclaimer: CLINICAL_DISCLAIMER,
      source: 'offline-rules',
      generatedAt: new Date().toISOString(),
    };
  }
}
