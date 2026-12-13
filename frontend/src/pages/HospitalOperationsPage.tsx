/** Hospital Operation Portal migrated from hospital_operation_portal/code.html and wired to :8020. */

import { useCallback, useEffect, useState } from 'react';
import {
  fetchAllBeds,
  fetchHospitalsList,
  fetchReferrals,
  fetchSosList,
  patchBedCapacity,
  updateReferralStatus,
  updateSosStatus,
} from '../services/aanchalApi';
import type { HospitalBedInfo, HospitalDetails, SosResult } from '@maps/types/maps';
import type { AuthUser, ReferralItem } from '../types/portal';

export interface HospitalOperationsPageProps {
  user: AuthUser | null;
  token: string | null;
  onOpenAuth: () => void;
}

export function HospitalOperationsPage({
  user,
  token,
  onOpenAuth,
}: HospitalOperationsPageProps) {
  const [hospitals, setHospitals] = useState<HospitalDetails[]>([]);
  const [beds, setBeds] = useState<HospitalBedInfo[]>([]);
  const [sosList, setSosList] = useState<SosResult[]>([]);
  const [referrals, setReferrals] = useState<ReferralItem[]>([]);
  const [dispatchRefs, setDispatchRefs] = useState<Record<string, string>>({});

  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);
  const [statusMsg, setStatusMsg] = useState<string | null>(null);

  const loadHospitalOps = useCallback(async () => {
    setIsLoading(true);
    setErrorMsg(null);
    try {
      const [hRes, bRes] = await Promise.all([fetchHospitalsList(), fetchAllBeds()]);
      setHospitals(hRes.hospitals || []);
      setBeds(bRes.beds || []);

      if (token) {
        const [sRes, rRes] = await Promise.all([fetchSosList(token), fetchReferrals(token)]);
        setSosList(sRes.sosRequests || []);
        setReferrals(rRes.referrals || []);
      }
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to load hospital operations data.');
    } finally {
      setIsLoading(false);
    }
  }, [token]);

  useEffect(() => {
    void loadHospitalOps();
  }, [loadHospitalOps]);

  const handleAdjustBed = async (bed: HospitalBedInfo, delta: number) => {
    if (!token) return;
    const nextAvail = Math.max(0, Math.min(bed.totalBeds, bed.availableBeds + delta));
    setErrorMsg(null);
    try {
      await patchBedCapacity(bed.id, { availableBeds: nextAvail }, token);
      setStatusMsg(`Updated ${bed.wardName} to ${nextAvail} / ${bed.totalBeds} free.`);
      await loadHospitalOps();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to update bed capacity.');
    }
  };

  const handleConfirmSosDispatch = async (sosId: string) => {
    if (!token) return;
    const refCode = (dispatchRefs[sosId] || '').trim();
    if (!refCode) {
      setErrorMsg('Enter an ambulance dispatch reference ID before confirming dispatch.');
      return;
    }
    setErrorMsg(null);
    try {
      await updateSosStatus(
        sosId,
        {
          status: 'AMBULANCE_CONFIRMED',
          ambulanceDispatched: true,
          dispatchReference: refCode,
        },
        token
      );
      setStatusMsg(`SOS ambulance dispatch confirmed (${refCode}) and patient notified.`);
      await loadHospitalOps();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to confirm SOS ambulance dispatch.');
    }
  };

  const handleAdmitReferral = async (refId: string) => {
    if (!token) return;
    setErrorMsg(null);
    try {
      await updateReferralStatus(refId, { status: 'ADMITTED' }, token);
      setStatusMsg('Referral marked ADMITTED and mother/ASHA notified.');
      await loadHospitalOps();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to mark referral admitted.');
    }
  };

  const totalFreeBeds = beds.reduce((acc, b) => acc + b.availableBeds, 0);
  const totalBeds = beds.reduce((acc, b) => acc + b.totalBeds, 0);
  const totalBloodUnits = hospitals.reduce((acc, h) => acc + h.bloodBankUnits, 0);
  const totalAmbulances = hospitals.reduce((acc, h) => acc + h.ambulancesReady, 0);
  const allSpecialists = hospitals.flatMap((h) => h.onDutySpecialists || []);

  return (
    <div className="aanchal-page">
      <section className="aanchal-hospital-stats">
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Total Beds Free</span>
          <strong className="aanchal-metric-box__val">
            {totalFreeBeds} / {totalBeds}
          </strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Blood Bank Units</span>
          <strong className="aanchal-metric-box__val">{totalBloodUnits}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Ambulances Ready</span>
          <strong className="aanchal-metric-box__val">{totalAmbulances}</strong>
        </div>
        <div className="aanchal-metric-box">
          <span className="aanchal-metric-box__label">Active SOS / Referrals</span>
          <strong className="aanchal-metric-box__val">
            {sosList.length + referrals.filter((r) => r.status !== 'RESOLVED').length}
          </strong>
        </div>
      </section>

      {statusMsg && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>{statusMsg}</span>
        </div>
      )}
      {errorMsg && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <span>{errorMsg}</span>
        </div>
      )}

      {isLoading ? (
        <div className="aanchal-skeleton" />
      ) : (
        <div className="aanchal-two-col">
          <section className="aanchal-panel">
            <h1 className="aanchal-section-title">Ward Bed Capacity</h1>
            {beds.length === 0 ? (
              <div className="aanchal-empty-state">
                <p>No hospital ward bed records available.</p>
              </div>
            ) : (
              <div className="aanchal-list">
                {beds.map((bed) => (
                  <article key={bed.id} className="aanchal-ward-item">
                    <div>
                      <strong>
                        {bed.hospitalName ? `${bed.hospitalName} · ` : ''}
                        {bed.wardName}
                      </strong>
                      <span className="aanchal-ward-type">
                        {bed.bedType} · {bed.availableBeds} / {bed.totalBeds} free
                      </span>
                    </div>
                    {user?.role === 'ADMIN' && (
                      <div className="aanchal-header__actions">
                        <button
                          type="button"
                          className="aanchal-btn aanchal-btn--secondary"
                          onClick={() => void handleAdjustBed(bed, -1)}
                        >
                          -1
                        </button>
                        <button
                          type="button"
                          className="aanchal-btn aanchal-btn--primary"
                          onClick={() => void handleAdjustBed(bed, 1)}
                        >
                          +1 Free
                        </button>
                      </div>
                    )}
                  </article>
                ))}
              </div>
            )}

            {allSpecialists.length > 0 && (
              <div className="aanchal-ward-section">
                <h2 className="aanchal-ward-section__title">On-Duty Specialists</h2>
                <div className="aanchal-services-row">
                  {allSpecialists.map((doc, idx) => (
                    <span key={`${doc.name}-${idx}`} className="aanchal-service-tag">
                      {doc.name}
                      {doc.specialty ? ` · ${doc.specialty}` : ''}
                    </span>
                  ))}
                </div>
              </div>
            )}
          </section>

          <section className="aanchal-panel">
            <h2 className="aanchal-section-title">Incoming 108 SOS &amp; PHC Transfers</h2>
            {!token ? (
              <div className="aanchal-empty-state">
                <p>Sign in with a Hospital Admin or Doctor account to manage SOS dispatch and admissions.</p>
                <button type="button" className="aanchal-btn aanchal-btn--primary" onClick={onOpenAuth}>
                  Sign In
                </button>
              </div>
            ) : sosList.length === 0 && referrals.length === 0 ? (
              <div className="aanchal-empty-state">
                <p>No active emergency SOS alerts or transfers queued.</p>
              </div>
            ) : (
              <div className="aanchal-list">
                {sosList.map((sos) => (
                  <article key={sos.id} className="aanchal-card">
                    <div className="aanchal-card__top">
                      <strong>SOS · {sos.emergencyType}</strong>
                      <span className="aanchal-risk-pill aanchal-risk-pill--urgent">
                        {sos.status}
                      </span>
                    </div>
                    <p className="aanchal-card__addr">
                      {sos.facilityName || 'Nearest Emergency Unit'} · Ambulance Dispatched:{' '}
                      {sos.ambulanceDispatched ? `YES (${sos.dispatchReference})` : 'Pending'}
                    </p>
                    {!sos.ambulanceDispatched && (user?.role === 'ADMIN' || user?.role === 'DOCTOR') && (
                      <div className="aanchal-search-row">
                        <input
                          type="text"
                          className="aanchal-input"
                          placeholder="Dispatch ref (e.g. AMB-108-42)"
                          value={dispatchRefs[sos.id] || ''}
                          onChange={(e) =>
                            setDispatchRefs((prev) => ({ ...prev, [sos.id]: e.target.value }))
                          }
                        />
                        <button
                          type="button"
                          className="aanchal-btn aanchal-btn--danger"
                          onClick={() => void handleConfirmSosDispatch(sos.id)}
                        >
                          Confirm Dispatch
                        </button>
                      </div>
                    )}
                  </article>
                ))}

                {referrals.map((ref) => (
                  <article key={ref.id} className="aanchal-card">
                    <div className="aanchal-card__top">
                      <strong>Transfer: {ref.motherName || ref.motherId}</strong>
                      <span className="aanchal-mono-badge">{ref.status}</span>
                    </div>
                    <p className="aanchal-card__addr">{ref.triggerReason}</p>
                    {ref.status !== 'ADMITTED' &&
                      ref.status !== 'RESOLVED' &&
                      (user?.role === 'ADMIN' || user?.role === 'DOCTOR') && (
                        <button
                          type="button"
                          className="aanchal-btn aanchal-btn--primary"
                          onClick={() => void handleAdmitReferral(ref.id)}
                        >
                          Confirm Admission
                        </button>
                      )}
                  </article>
                ))}
              </div>
            )}
          </section>
        </div>
      )}
    </div>
  );
}
