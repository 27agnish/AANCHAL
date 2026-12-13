/** Mother Dashboard migrated from mother/code.html and wired to :8020 & :8000 adapters. */

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { BpTrajectoryChart } from '../components/BpTrajectoryChart';
import { SosModal } from '@maps/components/SosModal';
import { useGeolocation } from '@maps/hooks/useGeolocation';
import {
  acknowledgeCareInstruction,
  askAiAssistant,
  claimCareCard,
  createSelfMotherProfile,
  fetchAiLanguages,
  fetchBookings,
  fetchCheckupHistory,
  fetchMotherCareInstructions,
  fetchMothers,
  fetchMotherVaccinations,
  fetchReferrals,
} from '../services/aanchalApi';
import type { BookingResult, SosResult } from '@maps/types/maps';
import type {
  AuthUser,
  CareInstructionItem,
  CheckupRecord,
  MotherProfile,
  PortalRoute,
  ReferralItem,
  VaccinationItem,
} from '../types/portal';

const DIET_BY_MONTH: Record<number, { trimester: string; focus: string; meals: string[] }> = {
  1: { trimester: 'Trimester 1', focus: 'Folate, B6 & Hydration', meals: ['Morning: Warm water, soaked almonds & banana', 'Lunch: Moong dal khichdi, curd & steamed greens', 'Evening: Roasted makhana & lemon water'] },
  2: { trimester: 'Trimester 1', focus: 'Small Frequent Meals & Ginger', meals: ['Morning: Dry toast, soaked raisins & milk', 'Lunch: Soft roti, turai/lauki sabzi & dal', 'Evening: Boiled egg or paneer cubes with fruit'] },
  3: { trimester: 'Trimester 1', focus: 'Calcium, Folate & Iron Prep', meals: ['Morning: Dalia with milk & pomegranate', 'Lunch: Spinach dal, brown rice & buttermilk', 'Evening: Chana chaat with tomato & coriander'] },
  4: { trimester: 'Trimester 2', focus: 'Iron & Tissue Growth Protein', meals: ['Morning: Poha with peanuts & orange juice', 'Lunch: 2 rotis, rajma/chana curry & green salad', 'Evening: Sesame laddoo or curd with jaggery'] },
  5: { trimester: 'Trimester 2', focus: 'Calcium & Vitamin D Support', meals: ['Morning: Ragi porridge + boiled egg/paneer', 'Lunch: Bhindi/methi sabzi, dal, curd & 2 rotis', 'Evening: Roasted peanuts, dates & fruit'] },
  6: { trimester: 'Trimester 2', focus: 'Hemoglobin Boost (Iron + Vit C)', meals: ['Morning: Sprouts + amla/lemon + porridge', 'Lunch: Palak paneer/dal, bajra roti & salad', 'Evening: Buttermilk, walnuts & fig'] },
  7: { trimester: 'Trimester 3', focus: 'Iron, Protein & Low-Salt Hydration', meals: ['Morning: Ragi or moong dal chilla + egg/paneer + amla', 'Lunch: 2 rotis, palak dal, curd & roasted chana (low salt)', 'Evening: Soaked almonds, dates & warm milk'] },
  8: { trimester: 'Trimester 3', focus: 'Brain DHA & Controlled Sodium', meals: ['Morning: Vegetable upma + flaxseed + milk', 'Lunch: Khichdi with vegetables, curd & tofu/egg', 'Evening: Steamed corn, coconut water & fruit'] },
  9: { trimester: 'Trimester 3', focus: 'Energy Reserves & Easy Digestion', meals: ['Morning: Oats/dalia with dates & nuts', 'Lunch: Soft chapati, moong dal, bottle gourd & curd', 'Evening: Warm milk & light fruit bowl'] },
};

export interface MotherDashboardPageProps {
  user: AuthUser | null;
  token: string | null;
  isOffline: boolean;
  onNavigate: (route: PortalRoute) => void;
  onOpenAuth: () => void;
}

export function MotherDashboardPage({
  user,
  token,
  isOffline,
  onNavigate,
  onOpenAuth,
}: MotherDashboardPageProps) {
  const [mother, setMother] = useState<MotherProfile | null>(null);
  const [visits, setVisits] = useState<CheckupRecord[]>([]);
  const [instructions, setInstructions] = useState<CareInstructionItem[]>([]);
  const [vaccines, setVaccines] = useState<VaccinationItem[]>([]);
  const [referrals, setReferrals] = useState<ReferralItem[]>([]);
  const [bookings, setBookings] = useState<BookingResult[]>([]);
  const [activeTab, setActiveTab] = useState<'journey' | 'vitals' | 'vaccines'>('journey');
  const [dietMonth, setDietMonth] = useState<number>(7);

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [actionMsg, setActionMsg] = useState<string | null>(null);

  // Onboarding / Claim Care Card state
  const [careCardInput, setCareCardInput] = useState('');
  const [mobileLastFour, setMobileLastFour] = useState('');
  const [selfAge, setSelfAge] = useState('25');
  const [selfVillage, setSelfVillage] = useState(user?.villageOrLocation || 'Rampur');
  const [selfWeeks, setSelfWeeks] = useState('20');

  // SOS & AI Assistant modals
  const [sosOpen, setSosOpen] = useState(false);
  const [aiOpen, setAiOpen] = useState(false);
  const [aiMessage, setAiMessage] = useState('');
  const [aiLang, setAiLang] = useState('en');
  const [languages, setLanguages] = useState<Array<{ code: string; name: string; nativeName?: string }>>([
    { code: 'en', name: 'English' },
    { code: 'hi', name: 'Hindi', nativeName: 'हिन्दी' },
    { code: 'or', name: 'Odia', nativeName: 'ଓଡ଼ିଆ' },
  ]);
  const [aiReply, setAiReply] = useState<{
    reply: string;
    isEmergency: boolean;
    clinicalDisclaimer: string;
  } | null>(null);
  const [aiLoading, setAiLoading] = useState(false);

  const { location } = useGeolocation();

  useEffect(() => {
    void fetchAiLanguages()
      .then((res) => {
        if (res.languages?.length) setLanguages(res.languages);
      })
      .catch(() => {
        // Keep baseline language choices gracefully when offline
      });
  }, []);

  const loadMotherData = useCallback(async () => {
    if (!token) {
      setMother(null);
      return;
    }
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const mRes = await fetchMothers(token);
      const primary = mRes.mothers?.[0] ?? null;
      setMother(primary);
      if (!primary) return;

      const [histRes, instRes, vaxRes, refRes, bkgRes] = await Promise.all([
        fetchCheckupHistory(primary.id, token),
        fetchMotherCareInstructions(primary.id, token),
        fetchMotherVaccinations(primary.id, token),
        fetchReferrals(token),
        fetchBookings(token),
      ]);
      setVisits(histRes.visits || []);
      setInstructions(instRes.careInstructions || []);
      setVaccines(vaxRes.vaccinations || []);
      setReferrals(refRes.referrals || []);
      setBookings(bkgRes.bookings || []);
      const wk = primary.activePregnancy?.gestationalWeeks || 28;
      setDietMonth(Math.min(9, Math.max(1, Math.ceil(wk / 4))));
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to load maternal dashboard.');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadMotherData();
  }, [loadMotherData]);

  const handleAckInstruction = async (instId: string) => {
    if (!token) return;
    try {
      await acknowledgeCareInstruction(instId, token);
      setActionMsg('Care instruction acknowledged.');
      await loadMotherData();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to acknowledge instruction.');
    }
  };

  const handleClaimCareCard = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setErrorMsg(null);
    try {
      await claimCareCard(careCardInput.trim(), mobileLastFour.trim(), token);
      setActionMsg('Care Card linked successfully.');
      await loadMotherData();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Care Card linking failed.');
    }
  };

  const handleSelfOnboard = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setErrorMsg(null);
    try {
      await createSelfMotherProfile(
        {
          ageYears: Number(selfAge),
          village: selfVillage.trim(),
          gestationalWeeks: Number(selfWeeks),
        },
        token
      );
      setActionMsg('Mother profile created.');
      await loadMotherData();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Profile creation failed.');
    }
  };

  const handleAskAi = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !aiMessage.trim()) return;
    setAiLoading(true);
    try {
      const res = await askAiAssistant(
        {
          message: aiMessage.trim(),
          languageCode: aiLang,
          role: 'mother',
          patientContext: mother
            ? {
                gestationalWeek: mother.activePregnancy?.gestationalWeeks,
                riskLevel: mother.activePregnancy?.currentRiskLevel,
              }
            : undefined,
        },
        token
      );
      setAiReply(res);
    } catch (err) {
      setAiReply({
        reply: (err as Error)?.message || 'AI assistant is currently unreachable.',
        isEmergency: false,
        clinicalDisclaimer: 'Automated guidance is not a medical diagnosis.',
      });
    } finally {
      setAiLoading(false);
    }
  };

  if (!token || !user) {
    return (
      <div className="aanchal-page">
        <div className="aanchal-empty-state">
          <h2>Sign In Required for Mother Dashboard</h2>
          <p>Sign in with your Mother or ASHA account to inspect maternal vitals, care plans, and vaccines.</p>
          <button type="button" className="aanchal-btn aanchal-btn--primary" onClick={onOpenAuth}>
            Sign In / Register
          </button>
        </div>
      </div>
    );
  }

  if (isLoading) {
    return (
      <div className="aanchal-page" aria-busy="true">
        <div className="aanchal-skeleton" />
        <div className="aanchal-skeleton" />
      </div>
    );
  }

  if (!mother) {
    return (
      <div className="aanchal-page">
        {errorMsg && (
          <div className="aanchal-banner aanchal-banner--error" role="alert">
            <span>{errorMsg}</span>
          </div>
        )}
        <div className="aanchal-two-col">
          <section className="aanchal-panel">
            <h2 className="aanchal-section-title">Claim Existing ASHA Care Card</h2>
            <p className="aanchal-card__addr">
              If your ASHA worker already registered you, enter your Care Card ID to link your dashboard.
            </p>
            <form className="aanchal-modal-form" onSubmit={(e) => void handleClaimCareCard(e)}>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Care Card ID</span>
                <input
                  type="text"
                  className="aanchal-input"
                  value={careCardInput}
                  onChange={(e) => setCareCardInput(e.target.value)}
                  placeholder="e.g. ANC-RMP-2026-412"
                  required
                />
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Registered Mobile Last 4 Digits</span>
                <input
                  type="text"
                  className="aanchal-input"
                  value={mobileLastFour}
                  onChange={(e) => setMobileLastFour(e.target.value)}
                  maxLength={4}
                  placeholder="Optional if same login mobile"
                />
              </label>
              <button type="submit" className="aanchal-btn aanchal-btn--primary">
                Link Care Card
              </button>
            </form>
          </section>

          {user.role === 'MOTHER' && (
            <section className="aanchal-panel">
              <h2 className="aanchal-section-title">Complete Mother Onboarding</h2>
              <p className="aanchal-card__addr">No Care Card yet? Create your personal maternal profile.</p>
              <form className="aanchal-modal-form" onSubmit={(e) => void handleSelfOnboard(e)}>
                <div className="aanchal-form-grid-2">
                  <label className="aanchal-field">
                    <span className="aanchal-label-inline">Age (Years)</span>
                    <input
                      type="number"
                      className="aanchal-input"
                      value={selfAge}
                      onChange={(e) => setSelfAge(e.target.value)}
                      min={12}
                      max={60}
                      required
                    />
                  </label>
                  <label className="aanchal-field">
                    <span className="aanchal-label-inline">Gestational Weeks</span>
                    <input
                      type="number"
                      className="aanchal-input"
                      value={selfWeeks}
                      onChange={(e) => setSelfWeeks(e.target.value)}
                      min={0}
                      max={45}
                      required
                    />
                  </label>
                </div>
                <label className="aanchal-field">
                  <span className="aanchal-label-inline">Village / Block</span>
                  <input
                    type="text"
                    className="aanchal-input"
                    value={selfVillage}
                    onChange={(e) => setSelfVillage(e.target.value)}
                    required
                  />
                </label>
                <button type="submit" className="aanchal-btn aanchal-btn--secondary">
                  Create Mother Profile
                </button>
              </form>
            </section>
          )}
        </div>
      </div>
    );
  }

  const weeks = Math.round(mother.activePregnancy?.gestationalWeeks || 0);
  const progressPct = Math.min(100, Math.max(5, Math.round((weeks / 40) * 100)));
  const riskLevel = mother.activePregnancy?.currentRiskLevel || 'ROUTINE';
  const latestVisit = visits[visits.length - 1];
  const latestInstruction = instructions[0];
  const nextBooking = bookings.find((b) => b.status === 'CONFIRMED' || b.status === 'RESCHEDULED');
  const diet = DIET_BY_MONTH[dietMonth] || DIET_BY_MONTH[7];

  return (
    <div className="aanchal-page">
      {actionMsg && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>{actionMsg}</span>
          <button type="button" className="aanchal-link-btn" onClick={() => setActionMsg(null)}>
            Dismiss
          </button>
        </div>
      )}
      {errorMsg && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <span>{errorMsg}</span>
        </div>
      )}

      <section className="aanchal-panel aanchal-panel--warm">
        <div className="aanchal-card__top">
          <div>
            <h1 className="aanchal-hero__title aanchal-hero__title--sm">
              Namaste, {mother.fullName}
            </h1>
            <p className="aanchal-card__addr">
              Week {weeks} · {mother.activePregnancy?.eddDate ? `EDD ${mother.activePregnancy.eddDate}` : 'Active Pregnancy'} · {mother.village} · Card {mother.careCardId}
            </p>
          </div>
          <span className={`aanchal-risk-pill aanchal-risk-pill--${riskLevel.toLowerCase()}`}>
            {riskLevel}
          </span>
        </div>

        <div className="aanchal-progress-wrap">
          <div className="aanchal-card__top">
            <span className="aanchal-label-inline">Pregnancy Progress</span>
            <span className="aanchal-mono-badge">{weeks} / 40 wks</span>
          </div>
          <div className="aanchal-progress-track">
            <div className="aanchal-progress-fill" style={{ width: `${progressPct}%` }} />
          </div>
        </div>

        {latestInstruction && (
          <div className="aanchal-instruction-box">
            <div>
              <strong>Doctor Care Plan</strong>
              <p>{latestInstruction.instructionText}</p>
            </div>
            {!latestInstruction.acknowledgedByMotherAt ? (
              <button
                type="button"
                className="aanchal-btn aanchal-btn--secondary"
                onClick={() => void handleAckInstruction(latestInstruction.id)}
              >
                Acknowledge Instruction
              </button>
            ) : (
              <span className="aanchal-beds-tag">Acknowledged</span>
            )}
          </div>
        )}
      </section>

      <section className="aanchal-form-grid-2">
        <button
          type="button"
          className="aanchal-btn aanchal-btn--danger"
          onClick={() => setSosOpen(true)}
        >
          Emergency SOS
        </button>
        <button
          type="button"
          className="aanchal-btn aanchal-btn--primary"
          onClick={() => setAiOpen(true)}
        >
          Ask Aanchal AI Helper
        </button>
      </section>

      <section className="aanchal-panel">
        <div className="aanchal-card__top">
          <div>
            <span className="aanchal-label-inline">Next Scheduled Visit</span>
            <h2 className="aanchal-details-drawer__title">
              {nextBooking
                ? `${nextBooking.facilityName || 'PHC'} · ${nextBooking.timeSlotLabel}`
                : 'No upcoming appointment scheduled'}
            </h2>
            <p className="aanchal-card__addr">
              {nextBooking ? `Token ${nextBooking.bookingToken} · ${nextBooking.reason}` : 'Use Healthcare Maps to book a nearby PHC or hospital.'}
            </p>
          </div>
          <button
            type="button"
            className="aanchal-btn aanchal-btn--secondary"
            onClick={() => onNavigate('maps')}
          >
            Book / Open Maps
          </button>
        </div>
      </section>

      <div className="aanchal-chip-row" role="tablist" aria-label="Mother care tabs">
        {(['journey', 'vitals', 'vaccines'] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            role="tab"
            aria-selected={activeTab === tab}
            className={`aanchal-chip ${activeTab === tab ? 'aanchal-chip--active' : ''}`}
            onClick={() => setActiveTab(tab)}
          >
            {tab === 'journey' ? 'Care Timeline' : tab === 'vitals' ? 'BP & Hb Chart' : 'Vaccines'}
          </button>
        ))}
      </div>

      {activeTab === 'journey' && (
        <section className="aanchal-panel">
          <h2 className="aanchal-section-title">Unified Care Timeline</h2>
          {visits.length === 0 && referrals.length === 0 ? (
            <div className="aanchal-empty-state">
              <p>No checkups or referrals logged yet.</p>
            </div>
          ) : (
            <div className="aanchal-list">
              {referrals.map((r) => (
                <article key={r.id} className="aanchal-card">
                  <div className="aanchal-card__top">
                    <strong>Referral ({r.priority}) · {r.status}</strong>
                    <span className="aanchal-mono-badge">{r.targetFacilityName || 'PHC'}</span>
                  </div>
                  <p className="aanchal-card__addr">{r.triggerReason}</p>
                </article>
              ))}
              {[...visits].reverse().map((v) => (
                <article key={v.id} className="aanchal-card">
                  <div className="aanchal-card__top">
                    <strong>ANC Checkup · Week {Math.round(v.gestationalWeeks)}</strong>
                    <span className={`aanchal-risk-pill aanchal-risk-pill--${v.aiRiskLevel.toLowerCase()}`}>
                      {v.aiRiskLevel}
                    </span>
                  </div>
                  <p className="aanchal-card__addr">
                    BP {Math.round(v.systolicBp)}/{Math.round(v.diastolicBp)} mmHg · Hb {v.hemoglobinGdl} g/dL
                    {v.ashaNotes ? ` · ${v.ashaNotes}` : ''}
                  </p>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      {activeTab === 'vitals' && (
        <section className="aanchal-panel">
          <h2 className="aanchal-section-title">BP &amp; Hemoglobin Trend</h2>
          <BpTrajectoryChart visits={visits} />
          {latestVisit && (
            <div className="aanchal-form-grid-2">
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">Latest BP</span>
                <strong className="aanchal-metric-box__val">
                  {Math.round(latestVisit.systolicBp)}/{Math.round(latestVisit.diastolicBp)} mmHg
                </strong>
              </div>
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">Latest Hemoglobin</span>
                <strong className="aanchal-metric-box__val">{latestVisit.hemoglobinGdl} g/dL</strong>
              </div>
            </div>
          )}
        </section>
      )}

      {activeTab === 'vaccines' && (
        <section className="aanchal-panel">
          <h2 className="aanchal-section-title">Maternal &amp; Newborn Vaccines</h2>
          {vaccines.length === 0 ? (
            <div className="aanchal-empty-state">
              <p>No immunization schedule entries recorded yet.</p>
            </div>
          ) : (
            <div className="aanchal-list">
              {vaccines.map((vx) => (
                <article key={vx.id} className="aanchal-ward-item">
                  <div>
                    <strong>
                      {vx.vaccineName} ({vx.doseLabel})
                    </strong>
                    <span className="aanchal-ward-type">Due {vx.dueDate}</span>
                  </div>
                  <span className="aanchal-beds-tag">{vx.status}</span>
                </article>
              ))}
            </div>
          )}
        </section>
      )}

      <section className="aanchal-panel" aria-label="Monthwise Diet Planner">
        <div className="aanchal-card__top">
          <h2 className="aanchal-section-title">Diet Planner · Month {dietMonth}</h2>
          <span className="aanchal-badge aanchal-badge--soft">{diet.trimester}</span>
        </div>
        <div className="aanchal-chip-row">
          {[1, 2, 3, 4, 5, 6, 7, 8, 9].map((m) => (
            <button
              key={m}
              type="button"
              className={`aanchal-chip ${dietMonth === m ? 'aanchal-chip--active' : ''}`}
              onClick={() => setDietMonth(m)}
            >
              M{m}
            </button>
          ))}
        </div>
        <p className="aanchal-label-inline">Focus: {diet.focus}</p>
        <ul className="aanchal-route-steps">
          {diet.meals.map((meal) => (
            <li key={meal}>{meal}</li>
          ))}
        </ul>
      </section>

      <SosModal
        isOpen={sosOpen}
        coords={location.coords}
        nearestFacility={null}
        authToken={token}
        motherId={mother.id}
        isOffline={isOffline}
        onClose={() => setSosOpen(false)}
        onSosTriggered={(sos: SosResult) => {
          setSosOpen(false);
          setActionMsg(`Emergency SOS logged (${sos.status}). ${sos.statusDisclaimer}`);
        }}
      />

      {aiOpen && (
        <div className="aanchal-modal-backdrop" role="presentation" onClick={() => setAiOpen(false)}>
          <div
            className="aanchal-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="ai-assistant-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="aanchal-details-drawer__header">
              <h2 id="ai-assistant-title" className="aanchal-details-drawer__title">
                Aanchal Multilingual Health Assistant
              </h2>
              <button
                type="button"
                className="aanchal-btn aanchal-btn--secondary"
                onClick={() => setAiOpen(false)}
              >
                Close
              </button>
            </div>
            <form className="aanchal-modal-form" onSubmit={(e) => void handleAskAi(e)}>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Language</span>
                <select
                  className="aanchal-select"
                  value={aiLang}
                  onChange={(e) => setAiLang(e.target.value)}
                >
                  {languages.map((l) => (
                    <option key={l.code} value={l.code}>
                      {l.nativeName ? `${l.nativeName} (${l.name})` : l.name}
                    </option>
                  ))}
                </select>
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Ask a Pregnancy or Nutrition Question</span>
                <input
                  type="text"
                  className="aanchal-input"
                  value={aiMessage}
                  onChange={(e) => setAiMessage(e.target.value)}
                  placeholder="e.g. Iron-rich diet tips or headache warning signs"
                  required
                />
              </label>
              <button type="submit" className="aanchal-btn aanchal-btn--primary" disabled={aiLoading}>
                {aiLoading ? 'Asking...' : 'Ask Aanchal AI'}
              </button>
            </form>
            {aiReply && (
              <div
                className={`aanchal-banner ${aiReply.isEmergency ? 'aanchal-banner--error' : 'aanchal-banner--info'}`}
              >
                <div>
                  <p>{aiReply.reply}</p>
                  <small>{aiReply.clinicalDisclaimer}</small>
                </div>
              </div>
            )}
          </div>
        </div>
      )}
    </div>
  );
}
