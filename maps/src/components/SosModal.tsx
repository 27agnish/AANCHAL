/** Consented Emergency SOS Modal wired to POST /api/sos or host SOS callback. */

import { useEffect, useState, type FormEvent } from 'react';
import { triggerEmergencySos } from '../services/bookingsApi';
import type { Coordinates, HealthcareFacility, SosResult } from '../types/maps';
import { formatCoarseLocation } from '../utils/haversine';

const EMERGENCY_TYPES = [
  'MATERNAL_EMERGENCY',
  'SEVERE_BLEEDING',
  'ECLAMPSIA_RISK',
  'LABOR_EMERGENCY',
];

export interface SosModalProps {
  isOpen: boolean;
  coords: Coordinates;
  nearestFacility: HealthcareFacility | null;
  authToken?: string | null;
  motherId?: string | null;
  isOffline: boolean;
  onClose: () => void;
  onSosTriggered: (result: SosResult) => void;
  onDelegateSos?: (context: { coords: Coordinates; facility: HealthcareFacility | null }) => void;
}

export function SosModal({
  isOpen,
  coords,
  nearestFacility,
  authToken,
  motherId,
  isOffline,
  onClose,
  onSosTriggered,
  onDelegateSos,
}: SosModalProps) {
  const [emergencyType, setEmergencyType] = useState(EMERGENCY_TYPES[0]);
  const [notes, setNotes] = useState('');
  const [locationConsent, setLocationConsent] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrorMsg(null);
    setLocationConsent(false);
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [isOpen, onClose]);

  if (!isOpen) {
    return null;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    if (!locationConsent) {
      setErrorMsg('Please confirm consent to share your coordinates with responding emergency staff.');
      return;
    }

    if (onDelegateSos) {
      onDelegateSos({ coords, facility: nearestFacility });
      onClose();
      return;
    }

    if (isOffline) {
      setErrorMsg('Internet is unavailable. Call 108 directly for immediate emergency dispatch.');
      return;
    }

    if (!authToken || !authToken.trim()) {
      setErrorMsg('Sign in to log an authenticated SOS, or dial 108 immediately.');
      return;
    }

    setIsSubmitting(true);
    try {
      const sos = await triggerEmergencySos(
        {
          motherId: motherId || null,
          facilityId: nearestFacility?.id || null,
          latitude: coords.lat,
          longitude: coords.lng,
          emergencyType,
          symptoms: notes.trim() ? [notes.trim()] : [],
          notes: notes.trim() || null,
        },
        authToken
      );
      onSosTriggered(sos);
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Unable to log SOS. Please call 108 immediately.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="aanchal-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="aanchal-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="sos-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="aanchal-details-drawer__header">
          <div>
            <h2 id="sos-modal-title" className="aanchal-details-drawer__title aanchal-sos-title">
              Emergency Maternal SOS
            </h2>
            <p className="aanchal-card__addr">
              Target facility: {nearestFacility ? nearestFacility.name : 'Nearest 24x7 emergency unit'}
            </p>
          </div>
          <button
            type="button"
            className="aanchal-btn aanchal-btn--secondary"
            onClick={onClose}
            aria-label="Close emergency SOS dialog"
          >
            Close
          </button>
        </div>

        <p className="aanchal-route-disclaimer">
          Emergency SOS alerts authorized facility staff. Ambulance dispatch is marked active only
          after coordinator confirmation. For life-threatening emergencies, dial{' '}
          <a href="tel:108">108</a> directly.
        </p>

        {errorMsg && (
          <div className="aanchal-banner aanchal-banner--error" role="alert">
            <span>{errorMsg}</span>
          </div>
        )}

        <form className="aanchal-modal-form" onSubmit={(e) => void handleSubmit(e)}>
          <label className="aanchal-field">
            <span className="aanchal-label-inline">Emergency Category</span>
            <select
              className="aanchal-select"
              value={emergencyType}
              onChange={(e) => setEmergencyType(e.target.value)}
            >
              {EMERGENCY_TYPES.map((t) => (
                <option key={t} value={t}>
                  {t.replace(/_/g, ' ')}
                </option>
              ))}
            </select>
          </label>

          <label className="aanchal-field">
            <span className="aanchal-label-inline">Key Symptoms / Notes</span>
            <input
              type="text"
              className="aanchal-input"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="e.g. Heavy bleeding, severe headache, active labor"
              maxLength={300}
            />
          </label>

          <label className="aanchal-consent-box">
            <input
              type="checkbox"
              checked={locationConsent}
              onChange={(e) => setLocationConsent(e.target.checked)}
            />
            <span>
              I consent to share my current coordinates ({formatCoarseLocation(coords)}) with
              authorized doctors and hospital administrators for emergency response.
            </span>
          </label>

          <div className="aanchal-card__actions">
            <button
              type="button"
              className="aanchal-btn aanchal-btn--secondary"
              onClick={onClose}
            >
              Cancel
            </button>
            <button
              type="submit"
              className="aanchal-btn aanchal-btn--danger"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Sending SOS...' : 'Send Emergency SOS'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
