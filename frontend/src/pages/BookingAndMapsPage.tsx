/** Unified Booking & Healthcare Maps view migrating booking/code.html atop HealthcareMapPage. */

import { useCallback, useEffect, useState } from 'react';
import { HealthcareMapPage } from '@maps/pages/HealthcareMapPage';
import { fetchBookings, fetchMothers, updateBookingStatus } from '../services/aanchalApi';
import type { BookingResult } from '@maps/types/maps';
import type { AuthUser } from '../types/portal';

export interface BookingAndMapsPageProps {
  user: AuthUser | null;
  token: string | null;
}

export function BookingAndMapsPage({ user, token }: BookingAndMapsPageProps) {
  const [motherId, setMotherId] = useState<string | null>(null);
  const [bookings, setBookings] = useState<BookingResult[]>([]);
  const [bookingErr, setBookingErr] = useState<string | null>(null);

  const loadBookingsAndMother = useCallback(async () => {
    if (!token) {
      setBookings([]);
      setMotherId(null);
      return;
    }
    try {
      const [mRes, bRes] = await Promise.all([fetchMothers(token), fetchBookings(token)]);
      if (mRes.mothers?.length) {
        setMotherId(mRes.mothers[0].id);
      }
      setBookings(bRes.bookings || []);
      setBookingErr(null);
    } catch (err) {
      setBookingErr((err as Error)?.message || 'Unable to load upcoming appointments.');
    }
  }, [token]);

  useEffect(() => {
    void loadBookingsAndMother();
  }, [loadBookingsAndMother]);

  const handleCancelBooking = async (bookingId: string) => {
    if (!token) return;
    try {
      await updateBookingStatus(bookingId, { status: 'CANCELLED' }, token);
      await loadBookingsAndMother();
    } catch (err) {
      setBookingErr((err as Error)?.message || 'Unable to cancel booking.');
    }
  };

  return (
    <div className="aanchal-booking-shell">
      <HealthcareMapPage
        authToken={token}
        motherId={motherId}
        onBookingCreated={() => void loadBookingsAndMother()}
      />

      {token && user && (
        <section className="aanchal-page" aria-label="Upcoming Appointments">
          <div className="aanchal-panel">
            <h2 className="aanchal-section-title">Confirmed &amp; Upcoming Appointments</h2>
            {bookingErr && (
              <div className="aanchal-banner aanchal-banner--error" role="alert">
                <span>{bookingErr}</span>
              </div>
            )}
            {bookings.length === 0 ? (
              <div className="aanchal-empty-state">
                <p>No appointments scheduled yet. Click Book on any facility above to confirm a slot.</p>
              </div>
            ) : (
              <div className="aanchal-list">
                {bookings.map((b) => (
                  <article key={b.id} className="aanchal-ward-item">
                    <div>
                      <strong>
                        {b.facilityName || 'Healthcare Facility'} · {b.bookingToken}
                      </strong>
                      <span className="aanchal-ward-type">
                        {b.timeSlotLabel} · {b.reason}
                      </span>
                    </div>
                    <div className="aanchal-header__actions">
                      <span className="aanchal-beds-tag">{b.status}</span>
                      {(b.status === 'CONFIRMED' || b.status === 'RESCHEDULED') && (
                        <button
                          type="button"
                          className="aanchal-btn aanchal-btn--secondary"
                          onClick={() => void handleCancelBooking(b.id)}
                        >
                          Cancel
                        </button>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            )}
          </div>
        </section>
      )}
    </div>
  );
}
