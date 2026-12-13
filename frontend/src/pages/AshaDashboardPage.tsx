/** ASHA Field Worker Dashboard migrated from asha_worker/code.html and wired to :8020 APIs. */

import { useCallback, useEffect, useMemo, useState, type FormEvent } from 'react';
import {
  createReferral,
  enqueueOfflineClinicalMutation,
  fetchMothers,
  readOfflineClinicalQueue,
  registerMotherByStaff,
  submitCheckup,
  syncOfflineClinicalQueue,
} from '../services/aanchalApi';
import type { AuthUser, MotherProfile, OfflineClinicalMutation } from '../types/portal';

const DANGER_SIGN_OPTIONS = [
  'Severe headache',
  'Blurred vision',
  'Face/hand swelling',
  'Vaginal bleeding',
  'Reduced fetal movement',
];

export interface AshaDashboardPageProps {
  user: AuthUser | null;
  token: string | null;
  isOffline: boolean;
  onOpenAuth: () => void;
}

export function AshaDashboardPage({ user, token, isOffline, onOpenAuth }: AshaDashboardPageProps) {
  const [mothers, setMothers] = useState<MotherProfile[]>([]);
  const [offlineQueue, setOfflineQueue] = useState<OfflineClinicalMutation[]>(() =>
    readOfflineClinicalQueue()
  );
  const [tab, setTab] = useState<'roster' | 'checkup'>('roster');
  const [search, setSearch] = useState('');
  const [riskFilter, setRiskFilter] = useState<'ALL' | 'URGENT' | 'MONITOR'>('ALL');
  const [isLoading, setIsLoading] = useState(false);
  const [statusBanner, setStatusBanner] = useState<string | null>(null);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  // Checkup form
  const [selectedMotherId, setSelectedMotherId] = useState('');
  const [gestationalWeeks, setGestationalWeeks] = useState('28');
  const [systolicBp, setSystolicBp] = useState('128');
  const [diastolicBp, setDiastolicBp] = useState('82');
  const [hemoglobin, setHemoglobin] = useState('10.4');
  const [weightKg, setWeightKg] = useState('58.5');
  const [dangerSigns, setDangerSigns] = useState<string[]>([]);
  const [ashaNotes, setAshaNotes] = useState('');
  const [submittingCheckup, setSubmittingCheckup] = useState(false);

  // Register new mother modal
  const [regOpen, setRegOpen] = useState(false);
  const [newName, setNewName] = useState('');
  const [newAge, setNewAge] = useState('24');
  const [newMobile, setNewMobile] = useState('');
  const [newVillage, setNewVillage] = useState('Rampur');
  const [newWeeks, setNewWeeks] = useState('16');

  const loadRoster = useCallback(async () => {
    if (!token) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const res = await fetchMothers(token, search);
      setMothers(res.mothers || []);
      if (!selectedMotherId && res.mothers?.length) {
        setSelectedMotherId(res.mothers[0].id);
      }
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to load ASHA caseload.');
    } finally {
      setIsLoading(false);
    }
  }, [token, search, selectedMotherId]);

  useEffect(() => {
    void loadRoster();
  }, [loadRoster]);

  const filtered = useMemo(() => {
    return mothers.filter((m) => {
      if (riskFilter === 'ALL') return true;
      return (m.activePregnancy?.currentRiskLevel || 'ROUTINE') === riskFilter;
    });
  }, [mothers, riskFilter]);

  const urgentCount = mothers.filter(
    (m) => m.activePregnancy?.currentRiskLevel === 'URGENT'
  ).length;

  const toggleDangerSign = (sign: string) => {
    setDangerSigns((prev) =>
      prev.includes(sign) ? prev.filter((s) => s !== sign) : [...prev, sign]
    );
  };

  const handleSubmitCheckup = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !selectedMotherId) return;
    setErrorMsg(null);
    setStatusBanner(null);

    const payload = {
      motherId: selectedMotherId,
      gestationalWeeks: Number(gestationalWeeks),
      systolicBp: Number(systolicBp),
      diastolicBp: Number(diastolicBp),
      hemoglobinGdl: Number(hemoglobin),
      weightKg: Number(weightKg) || null,
      dangerSigns,
      ashaNotes: ashaNotes.trim(),
      autoCreateReferralOnUrgent: true,
    };

    if (isOffline) {
      const next = enqueueOfflineClinicalMutation(
        'checkup',
        `ANC Checkup (${systolicBp}/${diastolicBp})`,
        payload
      );
      setOfflineQueue(next);
      setStatusBanner('Offline mode: ANC checkup queued locally for batch sync.');
      return;
    }

    setSubmittingCheckup(true);
    try {
      const res = await submitCheckup(payload, token);
      setStatusBanner(
        `Checkup saved · AI Screening: ${res.checkup.aiRiskLevel} (Score ${res.checkup.aiRiskScore ?? 'pending'})${res.autoReferralId ? ' · Urgent PHC referral auto-created.' : ''}`
      );
      setDangerSigns([]);
      setAshaNotes('');
      await loadRoster();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to submit ANC checkup.');
    } finally {
      setSubmittingCheckup(false);
    }
  };

  const handleRegisterMother = async (e: FormEvent) => {
    e.preventDefault();
    if (!token) return;
    setErrorMsg(null);
    const payload = {
      fullName: newName.trim(),
      ageYears: Number(newAge),
      mobileNumber: newMobile.trim(),
      village: newVillage.trim(),
      gestationalWeeks: Number(newWeeks),
    };
    if (isOffline) {
      const next = enqueueOfflineClinicalMutation('mother', `Mother: ${newName.trim()}`, payload);
      setOfflineQueue(next);
      setRegOpen(false);
      setStatusBanner('Offline mode: New mother registration saved to offline queue.');
      return;
    }
    try {
      const res = await registerMotherByStaff(payload, token);
      setRegOpen(false);
      setNewName('');
      setNewMobile('');
      setStatusBanner(`Mother registered: ${res.mother.fullName} (${res.mother.careCardId}).`);
      await loadRoster();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to register mother.');
    }
  };

  const handleManualRefer = async (mom: MotherProfile) => {
    if (!token) return;
    setErrorMsg(null);
    try {
      const res = await createReferral(
        {
          motherId: mom.id,
          triggerReason: `ASHA escalated referral for ${mom.fullName} (${mom.village})`,
          ashaNotes: 'Initiated from ASHA Worker Portal',
        },
        token
      );
      setStatusBanner(`Referral created (${res.referral.priority}) to ${res.referral.targetFacilityName || 'nearest PHC'}.`);
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to create referral.');
    }
  };

  const handleSyncQueue = async () => {
    if (!token || isOffline || offlineQueue.length === 0) return;
    try {
      const res = await syncOfflineClinicalQueue(token);
      setOfflineQueue(readOfflineClinicalQueue());
      setStatusBanner(
        `Sync complete: ${res.applied} applied, ${res.duplicates} duplicate, ${res.conflicts} conflicts, ${res.rejected} rejected.`
      );
      await loadRoster();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Batch synchronization failed.');
    }
  };

  if (!token || !user) {
    return (
      <div className="aanchal-page">
        <div className="aanchal-empty-state">
          <h2>Sign In Required for ASHA Dashboard</h2>
          <p>Sign in with an ASHA, Doctor, or Admin account to manage mother caseloads and ANC checkups.</p>
          <button type="button" className="aanchal-btn aanchal-btn--primary" onClick={onOpenAuth}>
            Sign In / Register
          </button>
        </div>
      </div>
    );
  }

  return (
    <div className="aanchal-page">
      <section className="aanchal-kpi-row">
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Assigned Mothers</span>
          <strong className="aanchal-metric-box__val">{mothers.length}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Urgent / High Risk</span>
          <strong className="aanchal-metric-box__val">{urgentCount}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Offline Sync Queue</span>
          <strong className="aanchal-metric-box__val">{offlineQueue.length}</strong>
          {offlineQueue.length > 0 && !isOffline && (
            <button type="button" className="aanchal-link-btn" onClick={() => void handleSyncQueue()}>
              Sync Now
            </button>
          )}
        </div>
      </section>

      {statusBanner && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>{statusBanner}</span>
        </div>
      )}
      {errorMsg && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <span>{errorMsg}</span>
        </div>
      )}

      <div className="aanchal-chip-row" role="tablist" aria-label="ASHA workspace tabs">
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'roster'}
          className={`aanchal-chip ${tab === 'roster' ? 'aanchal-chip--active' : ''}`}
          onClick={() => setTab('roster')}
        >
          Mother Roster
        </button>
        <button
          type="button"
          role="tab"
          aria-selected={tab === 'checkup'}
          className={`aanchal-chip ${tab === 'checkup' ? 'aanchal-chip--active' : ''}`}
          onClick={() => setTab('checkup')}
        >
          Log ANC Checkup
        </button>
      </div>

      {tab === 'roster' && (
        <section className="aanchal-panel">
          <div className="aanchal-search-row">
            <input
              type="search"
              className="aanchal-input"
              placeholder="Search mother name, Care Card ID, or mobile..."
              value={search}
              onChange={(e) => setSearch(e.target.value)}
            />
            <button
              type="button"
              className="aanchal-btn aanchal-btn--primary"
              onClick={() => setRegOpen(true)}
            >
              + Register Mother
            </button>
          </div>

          <div className="aanchal-chip-row">
            {(['ALL', 'URGENT', 'MONITOR'] as const).map((level) => (
              <button
                key={level}
                type="button"
                className={`aanchal-chip ${riskFilter === level ? 'aanchal-chip--active' : ''}`}
                onClick={() => setRiskFilter(level)}
              >
                {level}
              </button>
            ))}
          </div>

          {isLoading ? (
            <div className="aanchal-skeleton" />
          ) : filtered.length === 0 ? (
            <div className="aanchal-empty-state">
              <p>No mothers found in your caseload for this filter.</p>
            </div>
          ) : (
            <div className="aanchal-list">
              {filtered.map((mom) => {
                const risk = mom.activePregnancy?.currentRiskLevel || 'ROUTINE';
                return (
                  <article key={mom.id} className="aanchal-card">
                    <div className="aanchal-card__top">
                      <strong>
                        {mom.fullName} ({mom.ageYears}y)
                      </strong>
                      <span className={`aanchal-risk-pill aanchal-risk-pill--${risk.toLowerCase()}`}>
                        {risk}
                      </span>
                    </div>
                    <p className="aanchal-card__addr">
                      {mom.village} · Week {Math.round(mom.activePregnancy?.gestationalWeeks || 0)} · {mom.careCardId}
                    </p>
                    <div className="aanchal-card__actions">
                      <button
                        type="button"
                        className="aanchal-btn aanchal-btn--secondary"
                        onClick={() => {
                          setSelectedMotherId(mom.id);
                          setGestationalWeeks(String(Math.round(mom.activePregnancy?.gestationalWeeks || 24)));
                          setTab('checkup');
                        }}
                      >
                        New Vitals
                      </button>
                      <button
                        type="button"
                        className="aanchal-btn aanchal-btn--primary"
                        onClick={() => void handleManualRefer(mom)}
                      >
                        Refer to PHC
                      </button>
                    </div>
                  </article>
                );
              })}
            </div>
          )}
        </section>
      )}

      {tab === 'checkup' && (
        <section className="aanchal-panel">
          <h2 className="aanchal-section-title">Log ANC Home Checkup (AI Screening)</h2>
          <form className="aanchal-modal-form" onSubmit={(e) => void handleSubmitCheckup(e)}>
            <label className="aanchal-field">
              <span className="aanchal-label-inline">Select Mother</span>
              <select
                className="aanchal-select"
                value={selectedMotherId}
                onChange={(e) => setSelectedMotherId(e.target.value)}
                required
              >
                {mothers.map((m) => (
                  <option key={m.id} value={m.id}>
                    {m.fullName} ({m.village})
                  </option>
                ))}
              </select>
            </label>

            <div className="aanchal-form-grid-2">
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Systolic BP</span>
                <input
                  type="number"
                  className="aanchal-input"
                  value={systolicBp}
                  onChange={(e) => setSystolicBp(e.target.value)}
                  required
                />
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Diastolic BP</span>
                <input
                  type="number"
                  className="aanchal-input"
                  value={diastolicBp}
                  onChange={(e) => setDiastolicBp(e.target.value)}
                  required
                />
              </label>
            </div>

            <div className="aanchal-form-grid-2">
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Hemoglobin (g/dL)</span>
                <input
                  type="number"
                  step="0.1"
                  className="aanchal-input"
                  value={hemoglobin}
                  onChange={(e) => setHemoglobin(e.target.value)}
                  required
                />
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Gestational Weeks</span>
                <input
                  type="number"
                  className="aanchal-input"
                  value={gestationalWeeks}
                  onChange={(e) => setGestationalWeeks(e.target.value)}
                  required
                />
              </label>
            </div>

            <div className="aanchal-form-grid-2">
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Weight (kg)</span>
                <input
                  type="number"
                  step="0.1"
                  className="aanchal-input"
                  value={weightKg}
                  onChange={(e) => setWeightKg(e.target.value)}
                />
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Field Notes</span>
                <input
                  type="text"
                  className="aanchal-input"
                  value={ashaNotes}
                  onChange={(e) => setAshaNotes(e.target.value)}
                  placeholder="Observations during home visit"
                />
              </label>
            </div>

            <div className="aanchal-field">
              <span className="aanchal-label-inline">Danger Signs (Never downgraded by AI)</span>
              <div className="aanchal-chip-row">
                {DANGER_SIGN_OPTIONS.map((sign) => (
                  <button
                    key={sign}
                    type="button"
                    aria-pressed={dangerSigns.includes(sign)}
                    className={`aanchal-chip ${dangerSigns.includes(sign) ? 'aanchal-chip--active' : ''}`}
                    onClick={() => toggleDangerSign(sign)}
                  >
                    {sign}
                  </button>
                ))}
              </div>
            </div>

            <button
              type="submit"
              className="aanchal-btn aanchal-btn--primary"
              disabled={submittingCheckup}
            >
              {submittingCheckup
                ? 'Evaluating & Saving...'
                : isOffline
                  ? 'Save Checkup to Offline Queue'
                  : 'Submit Checkup & Run AI Screening'}
            </button>
          </form>
        </section>
      )}

      {regOpen && (
        <div className="aanchal-modal-backdrop" role="presentation" onClick={() => setRegOpen(false)}>
          <div
            className="aanchal-modal"
            role="dialog"
            aria-modal="true"
            aria-labelledby="reg-mother-title"
            onClick={(e) => e.stopPropagation()}
          >
            <div className="aanchal-details-drawer__header">
              <h2 id="reg-mother-title" className="aanchal-details-drawer__title">
                Register New Mother
              </h2>
              <button
                type="button"
                className="aanchal-btn aanchal-btn--secondary"
                onClick={() => setRegOpen(false)}
              >
                Close
              </button>
            </div>
            <form className="aanchal-modal-form" onSubmit={(e) => void handleRegisterMother(e)}>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Full Name</span>
                <input
                  type="text"
                  className="aanchal-input"
                  value={newName}
                  onChange={(e) => setNewName(e.target.value)}
                  required
                />
              </label>
              <div className="aanchal-form-grid-2">
                <label className="aanchal-field">
                  <span className="aanchal-label-inline">Age</span>
                  <input
                    type="number"
                    className="aanchal-input"
                    value={newAge}
                    onChange={(e) => setNewAge(e.target.value)}
                    min={12}
                    max={60}
                    required
                  />
                </label>
                <label className="aanchal-field">
                  <span className="aanchal-label-inline">Mobile Number</span>
                  <input
                    type="tel"
                    className="aanchal-input"
                    value={newMobile}
                    onChange={(e) => setNewMobile(e.target.value)}
                    required
                  />
                </label>
              </div>
              <div className="aanchal-form-grid-2">
                <label className="aanchal-field">
                  <span className="aanchal-label-inline">Village</span>
                  <input
                    type="text"
                    className="aanchal-input"
                    value={newVillage}
                    onChange={(e) => setNewVillage(e.target.value)}
                    required
                  />
                </label>
                <label className="aanchal-field">
                  <span className="aanchal-label-inline">Gestational Weeks</span>
                  <input
                    type="number"
                    className="aanchal-input"
                    value={newWeeks}
                    onChange={(e) => setNewWeeks(e.target.value)}
                    required
                  />
                </label>
              </div>
              <button type="submit" className="aanchal-btn aanchal-btn--primary">
                Save Mother Record
              </button>
            </form>
          </div>
        </div>
      )}
    </div>
  );
}
