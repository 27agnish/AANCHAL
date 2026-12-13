import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { BookingModal } from '../src/components/BookingModal';
import { FacilityDetailsDrawer } from '../src/components/FacilityDetailsDrawer';
import { SosModal } from '../src/components/SosModal';
import { DEV_SAMPLE_FACILITIES } from '../src/config/mapConfig';
import {
  clearOfflineBookingQueue,
  readOfflineBookingQueue,
  syncQueuedBookings,
} from '../src/services/bookingsApi';
import { fetchFacilitiesFromBackend } from '../src/services/facilitiesApi';
import { fetchOsrmRoute } from '../src/services/osrmService';
import { clearFacilitiesCache, readFacilitiesCache, saveFacilitiesCache } from '../src/utils/cache';

describe('Maps Phase 3: Hospital Ward Drawer, Booking Modal, SOS Consent & Contracts', () => {
  beforeEach(() => {
    clearFacilitiesCache();
    clearOfflineBookingQueue();
    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: true,
      configurable: true,
    });
    vi.restoreAllMocks();
  });

  it('loads and renders hospital ward-level beds in FacilityDetailsDrawer', async () => {
    const onBook = vi.fn();
    const onDirections = vi.fn();
    const onClose = vi.fn();

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({
          success: true,
          data: {
            hospital: {
              id: 'hosp-sadar-gov',
              facilityId: 'fac-sadar-gov-hosp',
              hospitalCode: 'UP-LKO-SADAR-01',
              name: 'Sadar District Hospital',
              facilityType: 'GOV_HOSPITAL',
              address: 'Civil Lines',
              district: 'Lucknow',
              latitude: 26.8511,
              longitude: 80.9412,
              contactPhone: '+91-522-2200100',
              maternityWardCount: 4,
              nicuIncubatorCount: 8,
              bloodBankUnits: 14,
              ambulancesReady: 3,
              onDutySpecialists: [{ name: 'Dr. Kavita Rao', specialty: 'OB-GYN' }],
              beds: [
                {
                  id: 'bed-1',
                  hospitalId: 'hosp-sadar-gov',
                  wardName: 'Maternity General Ward',
                  bedType: 'MATERNITY',
                  totalBeds: 24,
                  availableBeds: 6,
                  occupiedBeds: 18,
                  updatedAt: '2026-12-13T00:00:00Z',
                },
              ],
              totalAvailableBeds: 6,
            },
          },
        }),
      })
    );

    const hospFacility = {
      ...DEV_SAMPLE_FACILITIES[0],
      id: 'fac-sadar-gov-hosp',
      hospitalId: 'hosp-sadar-gov',
    };

    render(
      <FacilityDetailsDrawer
        facility={hospFacility}
        origin={{ lat: 26.8467, lng: 80.9462 }}
        isOffline={false}
        onClose={onClose}
        onGetDirections={onDirections}
        onBookAppointment={onBook}
      />
    );

    await waitFor(() => {
      expect(screen.getByText('Maternity General Ward')).toBeInTheDocument();
      expect(screen.getByText('6 / 24 free')).toBeInTheDocument();
      expect(screen.getByText(/Dr\. Kavita Rao/)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Book Appointment' }));
    expect(onBook).toHaveBeenCalledWith(hospFacility);

    vi.unstubAllGlobals();
  });

  it('handles unauthenticated booking prompt, 409 slot conflict, and live booking success', async () => {
    const onConfirmed = vi.fn();
    const onQueued = vi.fn();
    const onClose = vi.fn();

    const { rerender } = render(
      <BookingModal
        facility={DEV_SAMPLE_FACILITIES[0]}
        authToken={null}
        defaultMotherId="mom-priya-001"
        isOffline={false}
        onClose={onClose}
        onBookingConfirmed={onConfirmed}
        onBookingQueued={onQueued}
      />
    );

    expect(screen.getByText(/Authentication required/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Appointment' }));
    expect(screen.getByText(/Sign in to confirm a live appointment slot/i)).toBeInTheDocument();

    // Simulate 409 DUPLICATE_BOOKING response
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: false,
        status: 409,
        json: async () => ({
          success: false,
          error: { code: 'DUPLICATE_BOOKING', message: 'Slot already booked' },
        }),
      })
    );

    rerender(
      <BookingModal
        facility={DEV_SAMPLE_FACILITIES[0]}
        authToken="jwt-token-123"
        defaultMotherId="mom-priya-001"
        isOffline={false}
        onClose={onClose}
        onBookingConfirmed={onConfirmed}
        onBookingQueued={onQueued}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: 'Confirm Appointment' }));
    await waitFor(() => {
      expect(screen.getByText(/already has an active booking for that facility and slot/i)).toBeInTheDocument();
    });

    // Simulate 201 booking confirmation
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 201,
        json: async () => ({
          success: true,
          data: {
            booking: {
              id: 'bkg-1',
              bookingToken: 'APT-2026-AB12',
              motherId: 'mom-priya-001',
              facilityId: DEV_SAMPLE_FACILITIES[0].id,
              facilityName: DEV_SAMPLE_FACILITIES[0].name,
              scheduledAt: '2026-12-20T10:30:00Z',
              timeSlotLabel: '10:30 AM - 11:00 AM',
              reason: 'ANC Checkup & Maternal Follow-up',
              status: 'CONFIRMED',
              createdAt: '2026-12-13T00:00:00Z',
            },
          },
        }),
      })
    );

    fireEvent.click(screen.getByRole('button', { name: 'Confirm Appointment' }));
    await waitFor(() => {
      expect(onConfirmed).toHaveBeenCalledWith(
        expect.objectContaining({ bookingToken: 'APT-2026-AB12' })
      );
    });

    vi.unstubAllGlobals();
  });

  it('queues booking offline and syncs cleanly via /api/sync/batch on reconnect', async () => {
    const onConfirmed = vi.fn();
    const onQueued = vi.fn();

    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: false,
      configurable: true,
    });

    render(
      <BookingModal
        facility={DEV_SAMPLE_FACILITIES[0]}
        authToken="jwt-token-123"
        defaultMotherId="mom-priya-001"
        isOffline={true}
        onClose={vi.fn()}
        onBookingConfirmed={onConfirmed}
        onBookingQueued={onQueued}
      />
    );

    fireEvent.click(screen.getByRole('button', { name: 'Queue Booking Offline' }));
    expect(onQueued).toHaveBeenCalledTimes(1);
    const queued = readOfflineBookingQueue();
    expect(queued.length).toBe(1);
    expect(queued[0].entityType).toBe('booking');

    // Simulate reconnect + batch sync
    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: true,
      configurable: true,
    });
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          success: true,
          data: {
            total: 1,
            applied: 1,
            duplicates: 0,
            conflicts: 0,
            rejected: 0,
            results: [{ clientMutationId: queued[0].clientMutationId, status: 'APPLIED' }],
          },
        }),
      })
    );

    const syncRes = await syncQueuedBookings('jwt-token-123');
    expect(syncRes.applied).toBe(1);
    expect(readOfflineBookingQueue().length).toBe(0);

    vi.unstubAllGlobals();
  });

  it('requires explicit coordinate consent before sending Emergency SOS', async () => {
    const onSosTriggered = vi.fn();
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      status: 201,
      json: async () => ({
        success: true,
        data: {
          sos: {
            id: 'sos-1',
            facilityName: DEV_SAMPLE_FACILITIES[0].name,
            emergencyType: 'MATERNAL_EMERGENCY',
            status: 'TRIGGERED',
            ambulanceDispatched: false,
            statusDisclaimer: 'Emergency SOS logged. Ambulance dispatch is marked true only after coordinator confirmation.',
            createdAt: '2026-12-13T00:00:00Z',
          },
        },
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <SosModal
        isOpen={true}
        coords={{ lat: 26.8467, lng: 80.9462 }}
        nearestFacility={DEV_SAMPLE_FACILITIES[0]}
        authToken="jwt-token-123"
        motherId="mom-priya-001"
        isOffline={false}
        onClose={vi.fn()}
        onSosTriggered={onSosTriggered}
      />
    );

    // Submitting without consent checkbox stays blocked
    fireEvent.click(screen.getByRole('button', { name: 'Send Emergency SOS' }));
    expect(screen.getByText(/Please confirm consent to share your coordinates/i)).toBeInTheDocument();
    expect(fetchMock).not.toHaveBeenCalled();

    // Check consent and submit
    fireEvent.click(screen.getByRole('checkbox'));
    fireEvent.click(screen.getByRole('button', { name: 'Send Emergency SOS' }));

    await waitFor(() => {
      expect(onSosTriggered).toHaveBeenCalledWith(
        expect.objectContaining({ status: 'TRIGGERED', ambulanceDispatched: false })
      );
    });

    vi.unstubAllGlobals();
  });

  it('forwards facilityType/search queries without overwriting full offline cache & handles OSRM 429', async () => {
    saveFacilitiesCache(DEV_SAMPLE_FACILITIES, new Date().toISOString());

    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({ success: true, data: { facilities: [DEV_SAMPLE_FACILITIES[0]] } }),
    });
    vi.stubGlobal('fetch', fetchMock);

    await fetchFacilitiesFromBackend({
      origin: { lat: 26.8467, lng: 80.9462 },
      facilityType: 'PHC',
      search: 'Rampur',
    });

    expect(fetchMock).toHaveBeenCalledWith(
      expect.stringContaining('facilityType=PHC&search=Rampur'),
      expect.any(Object)
    );
    // Full 5-item cache must stay intact when a filtered search ran
    expect(readFacilitiesCache()?.facilities.length).toBe(5);

    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: false, status: 429 })
    );
    await expect(
      fetchOsrmRoute({ lat: 26.8467, lng: 80.9462 }, DEV_SAMPLE_FACILITIES[0])
    ).rejects.toThrow(/rate-limited/i);

    vi.unstubAllGlobals();
  });
});
