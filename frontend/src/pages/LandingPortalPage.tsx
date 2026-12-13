/** Landing & Role Portal migrated from aanchal_landing_role_portal/code.html. */

import { useEffect, useMemo, useState } from 'react';
import { fetchMothers } from '../services/aanchalApi';
import type { AuthUser, MotherProfile, PortalRoute } from '../types/portal';

const ROLE_CARDS: Array<{
  route: PortalRoute;
  title: string;
  subtitle: string;
  badge: string;
}> = [
  {
    route: 'mother',
    title: 'Pregnant Mother',
    subtitle: 'Track pregnancy weeks, vitals trends, vaccines, AI helper, diet & SOS.',
    badge: 'Mother View',
  },
  {
    route: 'asha',
    title: 'ASHA Health Worker',
    subtitle: 'Register mothers, log ANC checkups with AI triage, offline sync & referrals.',
    badge: 'Field Dashboard',
  },
  {
    route: 'doctor',
    title: 'PHC Doctor',
    subtitle: 'Review prioritized urgent referrals, inspect vitals & approve care plans.',
    badge: 'Clinical Queue',
  },
  {
    route: 'maps',
    title: 'Booking & Healthcare Maps',
    subtitle: 'Locate nearby hospitals & PHCs via OpenStreetMap, OSRM routes & book visits.',
    badge: 'Maps + Booking',
  },
  {
    route: 'hospital',
    title: 'Hospital Operation Portal',
    subtitle: 'Manage ward beds, respond to 108 SOS alerts & confirm hospital admissions.',
    badge: 'Bed & SOS Ops',
  },
];

export interface LandingPortalPageProps {
  user: AuthUser | null;
  token: string | null;
  onNavigate: (route: PortalRoute) => void;
  onOpenAuth: () => void;
}

export function LandingPortalPage({
  user,
  token,
  onNavigate,
  onOpenAuth,
}: LandingPortalPageProps) {
  const [mothers, setMothers] = useState<MotherProfile[]>([]);
  const [riskFilter, setRiskFilter] = useState<'ALL' | 'URGENT' | 'MONITOR' | 'ROUTINE'>('ALL');
  const [isLoading, setIsLoading] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!token) {
      setMothers([]);
      setErrorMsg(null);
      return;
    }
    setIsLoading(true);
    setErrorMsg(null);
    void fetchMothers(token)
      .then((res) => setMothers(res.mothers || []))
      .catch((err) => setErrorMsg((err as Error)?.message || 'Unable to load cohort snapshot.'))
      .finally(() => setIsLoading(false));
  }, [token]);

  const filteredMothers = useMemo(() => {
    if (riskFilter === 'ALL') return mothers;
    return mothers.filter((m) => (m.activePregnancy?.currentRiskLevel || 'ROUTINE') === riskFilter);
  }, [mothers, riskFilter]);

  return (
    <div className="aanchal-page">
      <section className="aanchal-hero">
        <span className="aanchal-badge aanchal-badge--primary">Aanchal Maternal &amp; Child Healthcare</span>
        <h1 className="aanchal-hero__title">
          Every Mother Matters. Every Child Deserves a Healthy Beginning.
        </h1>
        <p className="aanchal-hero__subtitle">
          Unified digital care connecting pregnant mothers, ASHA field workers, PHC doctors, hospital
          administrators, OpenStreetMap facility navigation, and AI-assisted clinical triage.
        </p>
        <div className="aanchal-header__actions">
          {!user ? (
            <button type="button" className="aanchal-btn aanchal-btn--primary" onClick={onOpenAuth}>
              Sign In / Register to Start
            </button>
          ) : (
            <button
              type="button"
              className="aanchal-btn aanchal-btn--primary"
              onClick={() => {
                if (user.role === 'ASHA') onNavigate('asha');
                else if (user.role === 'DOCTOR') onNavigate('doctor');
                else if (user.role === 'ADMIN') onNavigate('hospital');
                else onNavigate('mother');
              }}
            >
              Open My {user.role} Workspace
            </button>
          )}
          <button
            type="button"
            className="aanchal-btn aanchal-btn--secondary"
            onClick={() => onNavigate('maps')}
          >
            Open Healthcare Facility Map
          </button>
        </div>
      </section>

      <section aria-labelledby="role-grid-heading">
        <h2 id="role-grid-heading" className="aanchal-section-title">
          Choose a Role Interface
        </h2>
        <div className="aanchal-role-grid">
          {ROLE_CARDS.map((card) => (
            <button
              key={card.route}
              type="button"
              className="aanchal-role-card"
              onClick={() => onNavigate(card.route)}
            >
              <span className="aanchal-badge aanchal-badge--soft">{card.badge}</span>
              <h3 className="aanchal-role-card__title">{card.title}</h3>
              <p className="aanchal-role-card__desc">{card.subtitle}</p>
            </button>
          ))}
        </div>
      </section>

      <section className="aanchal-panel" aria-labelledby="cohort-heading">
        <div className="aanchal-panel__header">
          <div>
            <h2 id="cohort-heading" className="aanchal-section-title">
              Live Maternal Cohort Snapshot
            </h2>
            <p className="aanchal-card__addr">
              Real-time records scoped by your backend authentication &amp; caseload RBAC
            </p>
          </div>

          {token && (
            <div className="aanchal-chip-row">
              {(['ALL', 'URGENT', 'MONITOR', 'ROUTINE'] as const).map((level) => (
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
          )}
        </div>

        {!token && (
          <div className="aanchal-empty-state">
            <p>Sign in with your Mother, ASHA, Doctor, or Admin account to load live cohort records.</p>
          </div>
        )}

        {token && isLoading && (
          <div className="aanchal-list" aria-busy="true">
            <div className="aanchal-skeleton" />
          </div>
        )}

        {token && errorMsg && (
          <div className="aanchal-banner aanchal-banner--error" role="alert">
            <span>{errorMsg}</span>
          </div>
        )}

        {token && !isLoading && !errorMsg && filteredMothers.length === 0 && (
          <div className="aanchal-empty-state">
            <p>No maternal profiles matched this filter in your caseload.</p>
          </div>
        )}

        {token && !isLoading && filteredMothers.length > 0 && (
          <div className="aanchal-cohort-grid">
            {filteredMothers.slice(0, 8).map((mom) => {
              const risk = mom.activePregnancy?.currentRiskLevel || 'ROUTINE';
              return (
                <article key={mom.id} className="aanchal-card">
                  <div className="aanchal-card__top">
                    <strong>{mom.fullName} ({mom.ageYears}y)</strong>
                    <span className={`aanchal-risk-pill aanchal-risk-pill--${risk.toLowerCase()}`}>
                      {risk}
                    </span>
                  </div>
                  <p className="aanchal-card__addr">
                    {mom.village} · Week {Math.round(mom.activePregnancy?.gestationalWeeks || 0)} · Card {mom.careCardId}
                  </p>
                </article>
              );
            })}
          </div>
        )}
      </section>
    </div>
  );
}
