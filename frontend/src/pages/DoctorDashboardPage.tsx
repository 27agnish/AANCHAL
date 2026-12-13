/** PHC Doctor Command Center migrated from phc_doctor/code.html and wired to :8020. */

import { useCallback, useEffect, useState, type FormEvent } from 'react';
import { BpTrajectoryChart } from '../components/BpTrajectoryChart';
import {
  fetchAllBeds,
  fetchCheckupHistory,
  fetchHospitalsList,
  fetchReferrals,
  submitCareInstruction,
  updateReferralStatus,
} from '../services/aanchalApi';
import type { AuthUser, CheckupRecord, ReferralItem } from '../types/portal';

export interface DoctorDashboardPageProps {
  user: AuthUser | null;
  token: string | null;
  onOpenAuth: () => void;
}

export function DoctorDashboardPage({ user, token, onOpenAuth }: DoctorDashboardPageProps) {
  const [referrals, setReferrals] = useState<ReferralItem[]>([]);
  const [selectedRef, setSelectedRef] = useState<ReferralItem | null>(null);
  const [visits, setVisits] = useState<CheckupRecord[]>([]);
  const [totalFreeBeds, setTotalFreeBeds] = useState<number>(0);
  const [ambulancesReady, setAmbulancesReady] = useState<number>(0);
  const [instructionText, setInstructionText] = useState('');
  const [followUpHours, setFollowUpHours] = useState('24');

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [feedbackMsg, setFeedbackMsg] = useState<string | null>(null);

  const loadDoctorWorkspace = useCallback(async () => {
    if (!token) return;
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [refRes, bedsRes, hospRes] = await Promise.all([
        fetchReferrals(token),
        fetchAllBeds(),
        fetchHospitalsList(),
      ]);
      const items = refRes.referrals || [];
      setReferrals(items);
      setTotalFreeBeds(
        (bedsRes.beds || []).reduce((acc, b) => acc + (b.availableBeds || 0), 0)
      );
      setAmbulancesReady(
        (hospRes.hospitals || []).reduce((acc, h) => acc + (h.ambulancesReady || 0), 0)
      );
      if (items.length > 0) {
        const nextSel = selectedRef ? items.find((r) => r.id === selectedRef.id) ?? items[0] : items[0];
        setSelectedRef(nextSel);
      } else {
        setSelectedRef(null);
      }
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to load PHC referral queue.');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadDoctorWorkspace();
  }, [loadDoctorWorkspace]);

  useEffect(() => {
    if (!token || !selectedRef) {
      setVisits([]);
      return;
    }
    void fetchCheckupHistory(selectedRef.motherId, token)
      .then((res) => setVisits(res.visits || []))
      .catch(() => setVisits([]));
  }, [token, selectedRef?.id, selectedRef?.motherId]);

  const handleSendCarePlan = async (e: FormEvent) => {
    e.preventDefault();
    if (!token || !selectedRef || !instructionText.trim()) return;
    setErrorMsg(null);
    setFeedbackMsg(null);
    try {
      await submitCareInstruction(
        selectedRef.id,
        {
          instructionText: instructionText.trim(),
          followUpWithinHours: Number(followUpHours) || 24,
        },
        token
      );
      setInstructionText('');
      setFeedbackMsg('Clinician care instruction saved, approved, and sent to Mother & ASHA.');
      await loadDoctorWorkspace();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to submit care instruction.');
    }
  };

  const handleMarkStatus = async (status: string) => {
    if (!token || !selectedRef) return;
    setErrorMsg(null);
    try {
      await updateReferralStatus(selectedRef.id, { status }, token);
      setFeedbackMsg(`Referral status updated to ${status}.`);
      await loadDoctorWorkspace();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to update referral status.');
    }
  };

  if (!token || !user) {
    return (
      <div className="aanchal-page">
        <div className="aanchal-empty-state">
          <h2>Sign In Required for PHC Doctor Command Center</h2>
          <p>Sign in with a Doctor account to review prioritized referrals and issue clinical care instructions.</p>
          <button type="button" className="aanchal-btn aanchal-btn--primary" onClick={onOpenAuth}>
            Sign In / Register
          </button>
        </div>
      </div>
    );
  }

  const pendingCount = referrals.filter((r) => r.status === 'PENDING').length;
  const urgentCount = referrals.filter((r) => r.priority === 'URGENT').length;
  const latestVisit = visits[visits.length - 1];

  return (
    <div className="aanchal-page">
      <section className="aanchal-hospital-stats">
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Pending Referrals</span>
          <strong className="aanchal-metric-box__val">{pendingCount}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Urgent Priority</span>
          <strong className="aanchal-metric-box__val">{urgentCount}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Hospital Beds Free</span>
          <strong className="aanchal-metric-box__val">{totalFreeBeds}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Ambulances Ready</span>
          <strong className="aanchal-metric-box__val">{ambulancesReady}</strong>
        </div>
      </section>

      {feedbackMsg && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>{feedbackMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="aanchal-skeleton" />
      ) : referrals.length === 0 ? (
        <div className="aanchal-empty-state">
          <p>No clinical referrals in the queue right now.</p>
        </div>
      ) : (
        <div className="aanchal-workspace">
          <aside className="aanchal-workspace__sidebar">
            <h1 className="aanchal-section-title">Referral Queue</h1>
            <div className="aanchal-list">
              {referrals.map((ref) => (
                <button
                  key={ref.id}
                  type="button"
                  className={`aanchal-card aanchal-card--btn ${selectedRef?.id === ref.id ? 'aanchal-card--selected' : ''}`}
                  onClick={() => setSelectedRef(ref)}
                >
                  <div className="aanchal-card__top">
                    <strong>{ref.motherName || ref.motherId}</strong>
                    <span className={`aanchal-risk-pill aanchal-risk-pill--${ref.priority.toLowerCase()}`}>
                      {ref.priority}
                    </span>
                  </div>
                  <p className="aanchal-card__addr">{ref.triggerReason}</p>
                  <span className="aanchal-mono-badge">
                    Status: {ref.status} {ref.distanceKm != null ? `· ${ref.distanceKm} km` : ''}
                  </span>
                </button>
              ))}
            </div>
          </aside>

          <section className="aanchal-panel">
            {selectedRef && (
              <>
                <div className="aanchal-details-drawer__header">
                  <div>
                    <h2 className="aanchal-details-drawer__title">
                      {selectedRef.motherName || 'Patient Inspector'}
                    </h2>
                    <p className="aanchal-card__addr">
                      Target: {selectedRef.targetFacilityName || 'Nearest PHC'} · Status {selectedRef.status}
                    </p>
                  </div>
                  <div className="aanchal-header__actions">
                    <button
                      type="button"
                      className="aanchal-btn aanchal-btn--secondary"
                      onClick={() => void handleMarkStatus('ACKNOWLEDGED')}
                    >
                      Acknowledge
                    </button>
                    <button
                      type="button"
                      className="aanchal-btn aanchal-btn--secondary"
                      onClick={() => void handleMarkStatus('RESOLVED')}
                    >
                      Resolve
                    </button>
                  </div>
                </div>

                {latestVisit && (
                  <div className="aanchal-form-grid-2">
                    <div className="aanchal-metric-box">
                      <span className="aanchal-metric-box__label">Latest BP</span>
                      <strong className="aanchal-metric-box__val">
                        {Math.round(latestVisit.systolicBp)}/{Math.round(latestVisit.diastolicBp)} mmHg
                      </strong>
                    </div>
                    <div className="aanchal-metric-box">
                      <span className="aanchal-metric-box__label">Hemoglobin</span>
                      <strong className="aanchal-metric-box__val">{latestVisit.hemoglobinGdl} g/dL</strong>
                    </div>
                  </div>
                )}

                <BpTrajectoryChart visits={visits} />

                {selectedRef.aiHandoffBullets && selectedRef.aiHandoffBullets.length > 0 && (
                  <div className="aanchal-instruction-box">
                    <div>
                      <strong>AI Clinical Handoff Brief (Non-Diagnostic)</strong>
                      <ul className="aanchal-route-steps">
                        {selectedRef.aiHandoffBullets.map((b) => (
                          <li key={b.section}>
                            <strong>{b.section}:</strong> {b.summary}
                          </li>
                        ))}
                      </ul>
                    </div>
                  </div>
                )}

                <form className="aanchal-modal-form" onSubmit={(e) => void handleSendCarePlan(e)}>
                  <label className="aanchal-field">
                    <span className="aanchal-label-inline">
                      Clinician Care Instruction (Syncs to ASHA &amp; Mother)
                    </span>
                    <textarea
                      rows={3}
                      className="aanchal-input"
                      value={instructionText}
                      onChange={(e) => setInstructionText(e.target.value)}
                      placeholder="Enter doctor-approved clinical care & follow-up instructions..."
                      required
                    />
                  </label>
                  <label className="aanchal-field">
                    <span className="aanchal-label-inline">Follow-up Window (Hours)</span>
                    <input
                      type="number"
                      className="aanchal-input"
                      value={followUpHours}
                      onChange={(e) => setFollowUpHours(e.target.value)}
                      min={1}
                      max={720}
                    />
                  </label>
                  <button
                    type="submit"
                    className="aanchal-btn aanchal-btn--primary"
                    disabled={user.role !== 'DOCTOR'}
                  >
                    {user.role === 'DOCTOR'
                      ? 'Approve & Send Care Plan'
                      : 'Doctor Role Required to Approve Plan'}
                  </button>
                </form>
              </>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
