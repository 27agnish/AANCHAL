/** Accessible Appointment Booking Modal wired to POST /api/bookings with offline queue fallback. */

import { useEffect, useState, type FormEvent } from 'react';
import {
  ApiRequestError,
  createAppointmentBooking,
  queueOfflineBooking,
} from '../services/bookingsApi';
import type {
  BookingResult,
  HealthcareFacility,
  OfflineQueuedBooking,
} from '../types/maps';

const SLOT_OPTIONS = [
  '09:00 AM - 09:30 AM',
  '10:30 AM - 11:00 AM',
  '02:00 PM - 02:30 PM',
  '04:00 PM - 04:30 PM',
];

export interface BookingModalProps {
  facility: HealthcareFacility | null;
  authToken?: string | null;
  defaultMotherId?: string | null;
  isOffline: boolean;
  onClose: () => void;
  onBookingConfirmed: (booking: BookingResult) => void;
  onBookingQueued: (queued: OfflineQueuedBooking) => void;
}

function getDefaultDateInput(): string {
  const tomorrow = new Date(Date.now() + 24 * 60 * 60 * 1000);
  return tomorrow.toISOString().slice(0, 10);
}

export function BookingModal({
  facility,
  authToken,
  defaultMotherId,
  isOffline,
  onClose,
  onBookingConfirmed,
  onBookingQueued,
}: BookingModalProps) {
  const [motherId, setMotherId] = useState(defaultMotherId || '');
  const [visitDate, setVisitDate] = useState(getDefaultDateInput());
  const [timeSlotLabel, setTimeSlotLabel] = useState(SLOT_OPTIONS[1]);
  const [reason, setReason] = useState('ANC Checkup & Maternal Follow-up');
  const [notes, setNotes] = useState('');
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    setMotherId(defaultMotherId || '');
    setErrorMsg(null);
  }, [facility?.id, defaultMotherId]);

  useEffect(() => {
    if (!facility) return;
    const onKeyDown = (e: KeyboardEvent) => {
      if (e.key === 'Escape') {
        onClose();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [facility, onClose]);

  if (!facility) {
    return null;
  }

  const handleSubmit = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);

    if (!motherId.trim()) {
      setErrorMsg('Mother ID is required to schedule an appointment.');
      return;
    }
    if (!visitDate) {
      setErrorMsg('Please select an appointment date.');
      return;
    }
    if (!reason.trim() || reason.trim().length < 2) {
      setErrorMsg('Please enter a short reason for visit.');
      return;
    }

    const scheduledAt = new Date(`${visitDate}T10:30:00Z`).toISOString();
    const payload = {
      motherId: motherId.trim(),
      facilityId: facility.id,
      scheduledAt,
      timeSlotLabel,
      reason: reason.trim(),
      notes: notes.trim() || null,
    };

    if (isOffline) {
      const queued = queueOfflineBooking(payload, facility.name);
      onBookingQueued(queued);
      return;
    }

    if (!authToken || !authToken.trim()) {
      setErrorMsg('Sign in to confirm a live appointment slot.');
      return;
    }

    setIsSubmitting(true);
    try {
      const created = await createAppointmentBooking(payload, authToken);
      onBookingConfirmed(created);
    } catch (err) {
      if (err instanceof ApiRequestError && err.status === 409) {
        setErrorMsg('This mother already has an active booking for that facility and slot.');
      } else {
        setErrorMsg((err as Error)?.message || 'Unable to confirm appointment.');
      }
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
        aria-labelledby="booking-modal-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="aanchal-details-drawer__header">
          <div>
            <h2 id="booking-modal-title" className="aanchal-details-drawer__title">
              Book Appointment
            </h2>
            <p className="aanchal-card__addr">{facility.name}</p>
          </div>
          <button
            type="button"
            className="aanchal-btn aanchal-btn--secondary"
            onClick={onClose}
            aria-label="Close booking dialog"
          >
            Close
          </button>
        </div>

        {isOffline && (
          <div className="aanchal-banner aanchal-banner--warn" role="status">
            <span>
              Offline mode: live slot confirmation is unavailable. Submitting will save this booking
              to your local offline sync queue.
            </span>
          </div>
        )}

        {!isOffline && !authToken && (
          <div className="aanchal-banner aanchal-banner--info" role="status">
            <span>
              Authentication required: connect your Anchal session token to confirm live slots.
            </span>
          </div>
        )}

        {errorMsg && (
          <div className="aanchal-banner aanchal-banner--error" role="alert">
            <span>{errorMsg}</span>
          </div>
        )}

        <form className="aanchal-modal-form" onSubmit={(e) => void handleSubmit(e)}>
          <label className="aanchal-field">
            <span className="aanchal-label-inline">Mother ID</span>
            <input
              type="text"
              className="aanchal-input"
              value={motherId}
              onChange={(e) => setMotherId(e.target.value)}
              placeholder="e.g. mom-priya-001"
              required
            />
          </label>

          <label className="aanchal-field">
            <span className="aanchal-label-inline">Appointment Date</span>
            <input
              type="date"
              className="aanchal-input"
              value={visitDate}
              onChange={(e) => setVisitDate(e.target.value)}
              required
            />
          </label>

          <div className="aanchal-field">
            <span className="aanchal-label-inline">Time Slot</span>
            <div className="aanchal-chip-row">
              {SLOT_OPTIONS.map((slot) => (
                <button
                  key={slot}
                  type="button"
                  className={`aanchal-chip ${timeSlotLabel === slot ? 'aanchal-chip--active' : ''}`}
                  aria-pressed={timeSlotLabel === slot}
                  onClick={() => setTimeSlotLabel(slot)}
                >
                  {slot}
                </button>
              ))}
            </div>
          </div>

          <label className="aanchal-field">
            <span className="aanchal-label-inline">Reason for Visit</span>
            <input
              type="text"
              className="aanchal-input"
              value={reason}
              onChange={(e) => setReason(e.target.value)}
              maxLength={240}
              required
            />
          </label>

          <label className="aanchal-field">
            <span className="aanchal-label-inline">Notes (Optional)</span>
            <input
              type="text"
              className="aanchal-input"
              value={notes}
              onChange={(e) => setNotes(e.target.value)}
              placeholder="Optional symptoms or ASHA referral reference"
              maxLength={500}
            />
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
              className="aanchal-btn aanchal-btn--primary"
              disabled={isSubmitting}
            >
              {isSubmitting
                ? 'Booking...'
                : isOffline
                  ? 'Queue Booking Offline'
                  : 'Confirm Appointment'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
