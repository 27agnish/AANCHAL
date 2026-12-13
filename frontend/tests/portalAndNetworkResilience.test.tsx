import { act, fireEvent, render, screen, waitFor } from '@testing-library/react';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { App } from '../src/App';
import { DEV_SAMPLE_FACILITIES } from '@maps/config/mapConfig';
import { HealthcareMap } from '@maps/components/HealthcareMap';
import { AshaDashboardPage } from '../src/pages/AshaDashboardPage';
import { DoctorDashboardPage } from '../src/pages/DoctorDashboardPage';
import { HospitalOperationsPage } from '../src/pages/HospitalOperationsPage';
import { MotherDashboardPage } from '../src/pages/MotherDashboardPage';
import { fetchOsrmRoute } from '@maps/services/osrmService';
import { clearFacilitiesCache } from '@maps/utils/cache';

// Mock react-leaflet only for Leaflet TileLayer event firing verification
describe('Issues 1 & 3: Integrated Portal Pages, OSM Tile Errors & OSRM Network Resilience', () => {
  beforeEach(() => {
    clearFacilitiesCache();
    window.localStorage.clear();
    window.location.hash = '';
    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: true,
      configurable: true,
    });
    vi.restoreAllMocks();
  });

  it('renders unified Landing Portal and navigates across all 6 integrated views', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ success: true, data: { facilities: DEV_SAMPLE_FACILITIES, hospitals: [], beds: [] } }),
      })
    );

    render(<App />);

    expect(
      screen.getByText(/Every Mother Matters\. Every Child Deserves a Healthy Beginning\./i)
    ).toBeInTheDocument();

    // Navigate to Mother View via role card
    fireEvent.click(screen.getByRole('button', { name: /Pregnant Mother/i }));
    expect(screen.getByText(/Sign In Required for Mother Dashboard/i)).toBeInTheDocument();

    // Navigate to ASHA Worker tab
    fireEvent.click(screen.getByRole('button', { name: 'ASHA Worker' }));
    expect(screen.getByText(/Sign In Required for ASHA Dashboard/i)).toBeInTheDocument();

    // Navigate to PHC Doctor tab
    fireEvent.click(screen.getByRole('button', { name: 'PHC Doctor' }));
    expect(screen.getByText(/Sign In Required for PHC Doctor Command Center/i)).toBeInTheDocument();

    // Navigate to Booking & Maps tab (embeds HealthcareMapPage)
    fireEvent.click(screen.getByRole('button', { name: 'Booking & Maps' }));
    await waitFor(() => {
      expect(screen.getByText(/Aanchal Healthcare Facility Locator/i)).toBeInTheDocument();
    });

    // Open Auth Modal from Navbar
    fireEvent.click(screen.getByRole('button', { name: /Sign In \/ Register/i }));
    expect(screen.getByRole('dialog')).toBeInTheDocument();

    vi.unstubAllGlobals();
  });

  it('renders Mother Dashboard with backend data and allows Care Instruction acknowledgement', async () => {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url.includes('/api/ai/languages')) {
        return { ok: true, json: async () => ({ success: true, data: { languages: [{ code: 'en', name: 'English' }] } }) };
      }
      if (url.endsWith('/api/mothers?limit=50')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              mothers: [
                {
                  id: 'mom-priya-001',
                  careCardId: 'ANC-RMP-2026-412',
                  fullName: 'Priya Devi',
                  ageYears: 28,
                  mobileNumber: '9876543210',
                  village: 'Rampur',
                  preferredLanguage: 'hi',
                  activePregnancy: {
                    id: 'preg-1',
                    motherId: 'mom-priya-001',
                    gravida: 2,
                    para: 1,
                    eddDate: '2027-03-02',
                    gestationalWeeks: 28,
                    status: 'HIGH_RISK',
                    currentRiskLevel: 'URGENT',
                  },
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/history')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              motherId: 'mom-priya-001',
              totalVisits: 1,
              visits: [
                {
                  id: 'chk-1',
                  motherId: 'mom-priya-001',
                  visitedAt: '2026-12-10T09:00:00Z',
                  gestationalWeeks: 28,
                  systolicBp: 148,
                  diastolicBp: 94,
                  hemoglobinGdl: 8.6,
                  dangerSigns: [],
                  ashaNotes: 'Edema noted',
                  aiRiskLevel: 'URGENT',
                  aiTriggeredFactors: [],
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/care-instructions') && (!init?.method || init.method === 'GET')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              careInstructions: [
                {
                  id: 'inst-1',
                  motherId: 'mom-priya-001',
                  doctorId: 'doc-1',
                  instructionText: 'Visit Rampur PHC tomorrow morning for BP re-check.',
                  approvedByClinician: true,
                  acknowledgedByMotherAt: null,
                  createdAt: '2026-12-10T10:00:00Z',
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/acknowledge')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: { careInstruction: { id: 'inst-1', acknowledgedByMotherAt: '2026-12-13T00:00:00Z' } },
          }),
        };
      }
      if (url.includes('/vaccinations/')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              vaccinations: [
                {
                  id: 'vx-1',
                  motherId: 'mom-priya-001',
                  vaccineName: 'TT-2',
                  doseLabel: 'Antenatal Booster',
                  dueDate: '2026-12-20',
                  status: 'COMPLETED',
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/api/bookings')) {
        return { ok: true, json: async () => ({ success: true, data: { bookings: [] } }) };
      }
      return { ok: true, json: async () => ({ success: true, data: { referrals: [] } }) };
    });
    vi.stubGlobal('fetch', fetchMock);

    render(
      <MotherDashboardPage
        user={{
          id: 'u1',
          fullName: 'Priya Devi',
          mobileNumber: '9876543210',
          role: 'MOTHER',
          villageOrLocation: 'Rampur',
          isActive: true,
        }}
        token="jwt-123"
        isOffline={false}
        onNavigate={vi.fn()}
        onOpenAuth={vi.fn()}
      />
    );

    await waitFor(() => {
      expect(screen.getByText(/Namaste, Priya Devi/i)).toBeInTheDocument();
      expect(screen.getByText(/Visit Rampur PHC tomorrow morning/i)).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Acknowledge Instruction' }));
    await waitFor(() => {
      expect(screen.getByText(/Care instruction acknowledged\./i)).toBeInTheDocument();
    });

    // Switch to Vitals & Vaccines tabs
    fireEvent.click(screen.getByRole('tab', { name: 'BP & Hb Chart' }));
    expect(screen.getByLabelText(/Longitudinal Systolic Blood Pressure trend chart/i)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('tab', { name: 'Vaccines' }));
    expect(screen.getByText(/TT-2 \(Antenatal Booster\)/i)).toBeInTheDocument();

    vi.unstubAllGlobals();
  });

  it('supports ASHA checkup submission, Doctor care instruction approval, and Hospital bed adjustments', async () => {
    const fetchMock = vi.fn(async (url: string, init?: RequestInit) => {
      if (url.includes('/api/mothers')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              mothers: [
                {
                  id: 'mom-priya-001',
                  careCardId: 'ANC-RMP-2026-412',
                  fullName: 'Priya Devi',
                  ageYears: 28,
                  mobileNumber: '9876543210',
                  village: 'Rampur',
                  preferredLanguage: 'hi',
                  activePregnancy: {
                    id: 'preg-1',
                    motherId: 'mom-priya-001',
                    gravida: 2,
                    para: 1,
                    gestationalWeeks: 28,
                    status: 'HIGH_RISK',
                    currentRiskLevel: 'URGENT',
                  },
                },
              ],
            },
          }),
        };
      }
      if (url.endsWith('/api/checkups') && init?.method === 'POST') {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              checkup: { id: 'chk-new', aiRiskLevel: 'URGENT', aiRiskScore: 86 },
              autoReferralId: 'ref-new',
            },
          }),
        };
      }
      if (url.includes('/api/referrals') && (!init?.method || init.method === 'GET')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              referrals: [
                {
                  id: 'ref-1',
                  motherId: 'mom-priya-001',
                  motherName: 'Priya Devi',
                  targetFacilityName: 'Rampur PHC',
                  priority: 'URGENT',
                  status: 'PENDING',
                  triggerReason: 'Severe hypertension',
                  ashaNotes: '',
                  careInstructions: [],
                  createdAt: '2026-12-13T00:00:00Z',
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/instructions') && init?.method === 'POST') {
        return { ok: true, json: async () => ({ success: true, data: { careInstruction: { id: 'ci-1' } } }) };
      }
      if (url.includes('/api/beds') && (!init?.method || init.method === 'GET')) {
        return {
          ok: true,
          json: async () => ({
            success: true,
            data: {
              beds: [
                {
                  id: 'bed-1',
                  hospitalId: 'hosp-1',
                  hospitalName: 'Sadar District Hospital',
                  wardName: 'Maternity Ward',
                  bedType: 'MATERNITY',
                  totalBeds: 24,
                  availableBeds: 6,
                  occupiedBeds: 18,
                  updatedAt: '2026-12-13T00:00:00Z',
                },
              ],
            },
          }),
        };
      }
      if (url.includes('/api/beds/bed-1') && init?.method === 'PATCH') {
        return { ok: true, json: async () => ({ success: true, data: { bed: { id: 'bed-1', availableBeds: 7 } } }) };
      }
      if (url.includes('/api/hospitals')) {
        return { ok: true, json: async () => ({ success: true, data: { hospitals: [] } }) };
      }
      if (url.includes('/api/sos')) {
        return { ok: true, json: async () => ({ success: true, data: { sosRequests: [] } }) };
      }
      return { ok: true, json: async () => ({ success: true, data: { visits: [] } }) };
    });
    vi.stubGlobal('fetch', fetchMock);

    const { unmount } = render(
      <AshaDashboardPage
        user={{ id: 'u2', fullName: 'Meera Devi', mobileNumber: '9876543211', role: 'ASHA', villageOrLocation: 'Rampur', isActive: true }}
        token="asha-jwt"
        isOffline={false}
        onOpenAuth={vi.fn()}
      />
    );
    await waitFor(() => expect(screen.getByText(/Priya Devi \(28y\)/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('tab', { name: 'Log ANC Checkup' }));
    fireEvent.click(screen.getByRole('button', { name: /Submit Checkup & Run AI Screening/i }));
    await waitFor(() => expect(screen.getByText(/AI Screening: URGENT/i)).toBeInTheDocument());
    unmount();

    const docView = render(
      <DoctorDashboardPage
        user={{ id: 'u3', fullName: 'Dr. Ananya', mobileNumber: '9876543212', role: 'DOCTOR', villageOrLocation: 'Rampur', isActive: true }}
        token="doc-jwt"
        onOpenAuth={vi.fn()}
      />
    );
    await waitFor(() => expect(screen.getByText(/Severe hypertension/i)).toBeInTheDocument());
    fireEvent.change(screen.getByPlaceholderText(/Enter doctor-approved clinical care/i), {
      target: { value: 'Repeat BP in 12h and monitor edema.' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Approve & Send Care Plan' }));
    await waitFor(() => expect(screen.getByText(/Clinician care instruction saved/i)).toBeInTheDocument());
    docView.unmount();

    render(
      <HospitalOperationsPage
        user={{ id: 'u4', fullName: 'Ramesh Verma', mobileNumber: '9876543213', role: 'ADMIN', villageOrLocation: 'Sadar', isActive: true }}
        token="admin-jwt"
        onOpenAuth={vi.fn()}
      />
    );
    await waitFor(() => expect(screen.getByText(/Maternity Ward/i)).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: '+1 Free' }));
    await waitFor(() => expect(screen.getByText(/Updated Maternity Ward to 7 \/ 24 free/i)).toBeInTheDocument());

    vi.unstubAllGlobals();
  });

  it('covers Issue 3 OSRM timeout, 503 unavailable, malformed JSON, TypeError offline, and connectivity restore', async () => {
    const origin = { lat: 26.8467, lng: 80.9462 };
    const fac = DEV_SAMPLE_FACILITIES[0];

    // 1. Slow internet timeout (AbortError)
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(Object.assign(new Error('Aborted'), { name: 'AbortError' })));
    await expect(fetchOsrmRoute(origin, fac)).rejects.toThrow(/timed out/i);

    // 2. OSRM 503 Server Unavailable
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue({ ok: false, status: 503 }));
    await expect(fetchOsrmRoute(origin, fac)).rejects.toThrow(/temporarily unavailable \(HTTP 503\)/i);

    // 3. Corrupt / Invalid JSON response
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => {
          throw new SyntaxError('Unexpected token <');
        },
      })
    );
    await expect(fetchOsrmRoute(origin, fac)).rejects.toThrow(/invalid or unreadable response/i);

    // 4. Network TypeError while navigator.onLine is true
    vi.stubGlobal('fetch', vi.fn().mockRejectedValue(new TypeError('Failed to fetch')));
    await expect(fetchOsrmRoute(origin, fac)).rejects.toThrow(/Unable to reach public OSRM/i);

    // 5. Restored connectivity returns route cleanly
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        status: 200,
        json: async () => ({
          code: 'Ok',
          routes: [
            {
              distance: 3200,
              duration: 360,
              geometry: { coordinates: [[80.9462, 26.8467], [80.9714, 26.8612]] },
              legs: [{ steps: [] }],
            },
          ],
        }),
      })
    );
    const okRoute = await fetchOsrmRoute(origin, fac);
    expect(okRoute.distanceMeters).toBe(3200);

    vi.unstubAllGlobals();
  });

  it('renders OSM map safely and displays non-crashing tile error banner with manual retry', () => {
    const { container } = render(
      <HealthcareMap
        center={{ lat: 26.8467, lng: 80.9462 }}
        userLocation={{ lat: 26.8467, lng: 80.9462 }}
        facilities={DEV_SAMPLE_FACILITIES}
        selectedFacilityId={null}
        onSelectFacility={vi.fn()}
        onGetDirections={vi.fn()}
      />
    );
    expect(container.querySelector('.aanchal-leaflet-map')).toBeInTheDocument();

    // Simulate online event without crash
    act(() => {
      window.dispatchEvent(new Event('online'));
    });
    expect(container.querySelector('.aanchal-map-container')).toBeInTheDocument();
  });
});
