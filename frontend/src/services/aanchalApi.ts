/** Unified typed API client for Aanchal FastAPI Core Backend (:8020). */

import { MAP_CONFIG } from '@maps/config/mapConfig';
import { ApiRequestError } from '@maps/services/bookingsApi';
import type { BookingResult, HospitalBedInfo, HospitalDetails, SosResult } from '@maps/types/maps';
import type {
  AuthUser,
  CareInstructionItem,
  CheckupHistoryResponse,
  CheckupRecord,
  MotherProfile,
  NotificationItem,
  OfflineClinicalMutation,
  ReferralItem,
  VaccinationItem,
} from '../types/portal';

const TOKEN_STORAGE_KEY = 'aanchal_portal_token_v1';
const CLINICAL_QUEUE_KEY = 'aanchal_asha_offline_queue_v1';

async function requestJson<T>(
  path: string,
  options: {
    method?: 'GET' | 'POST' | 'PATCH' | 'PUT' | 'DELETE';
    token?: string | null;
    body?: unknown;
  } = {}
): Promise<T> {
  const headers: Record<string, string> = {};
  if (options.body !== undefined) {
    headers['Content-Type'] = 'application/json';
  }
  if (options.token && options.token.trim()) {
    headers.Authorization = `Bearer ${options.token.trim()}`;
  }

  let res: Response;
  try {
    res = await fetch(`${MAP_CONFIG.apiBaseUrl}${path}`, {
      method: options.method || 'GET',
      headers,
      body: options.body !== undefined ? JSON.stringify(options.body) : undefined,
    });
  } catch {
    throw new ApiRequestError(503, 'NETWORK_ERROR', 'Unable to reach the Aanchal backend service.');
  }

  const json = await res.json().catch(() => ({}));
  if (!res.ok || json?.success === false) {
    const err = (json?.error as { code?: string; message?: string } | undefined) || {};
    throw new ApiRequestError(
      res.status,
      err.code || 'API_ERROR',
      err.message || `Request failed with HTTP ${res.status}.`
    );
  }
  return (json?.data ?? {}) as T;
}

export function loadStoredToken(): string | null {
  if (typeof window === 'undefined' || !window.localStorage) return null;
  try {
    return window.localStorage.getItem(TOKEN_STORAGE_KEY);
  } catch {
    return null;
  }
}

export function saveStoredToken(token: string | null): void {
  if (typeof window === 'undefined' || !window.localStorage) return;
  try {
    if (token) window.localStorage.setItem(TOKEN_STORAGE_KEY, token);
    else window.localStorage.removeItem(TOKEN_STORAGE_KEY);
  } catch {
    // Ignore storage quota issues safely
  }
}

export async function loginAccount(identifier: string, password: string) {
  return requestJson<{ user: AuthUser; accessToken: string; expiresAt: string }>('/api/auth/login', {
    method: 'POST',
    body: { identifier, password, rememberMe: false },
  });
}

export async function registerAccount(payload: {
  fullName: string;
  mobileNumber: string;
  email?: string | null;
  password: string;
  confirmPassword: string;
  role: string;
  villageOrLocation: string;
  inviteCode?: string | null;
}) {
  return requestJson<{ user: AuthUser; accessToken: string; expiresAt: string }>(
    '/api/auth/register',
    { method: 'POST', body: payload }
  );
}

export async function fetchMe(token: string) {
  return requestJson<{ user: AuthUser }>('/api/auth/me', { token });
}

export async function logoutAccount(token: string) {
  return requestJson<{ loggedOut: boolean }>('/api/auth/logout', { method: 'POST', token });
}

export async function fetchMothers(token: string, search = '') {
  const qs = search.trim() ? `?search=${encodeURIComponent(search.trim())}&limit=50` : '?limit=50';
  return requestJson<{ mothers: MotherProfile[] }>(`/api/mothers${qs}`, { token });
}

export async function registerMotherByStaff(payload: Record<string, unknown>, token: string) {
  return requestJson<{ mother: MotherProfile; deduplicated: boolean }>('/api/mothers', {
    method: 'POST',
    token,
    body: payload,
  });
}

export async function createSelfMotherProfile(payload: Record<string, unknown>, token: string) {
  return requestJson<{ mother: MotherProfile }>('/api/mothers/self-profile', {
    method: 'POST',
    token,
    body: payload,
  });
}

export async function claimCareCard(careCardId: string, mobileLastFour: string, token: string) {
  return requestJson<{ mother: MotherProfile; linked: boolean }>('/api/mothers/claim-care-card', {
    method: 'POST',
    token,
    body: { careCardId, mobileLastFour: mobileLastFour || null },
  });
}

export async function fetchCheckupHistory(motherId: string, token: string) {
  return requestJson<CheckupHistoryResponse>(`/api/checkups/${encodeURIComponent(motherId)}/history`, {
    token,
  });
}

export async function submitCheckup(payload: Record<string, unknown>, token: string) {
  return requestJson<{ checkup: CheckupRecord; deduplicated: boolean; autoReferralId?: string | null }>(
    '/api/checkups',
    { method: 'POST', token, body: payload }
  );
}

export async function fetchMotherVaccinations(motherId: string, token: string) {
  return requestJson<{ vaccinations: VaccinationItem[] }>(
    `/api/vaccinations/mother/${encodeURIComponent(motherId)}`,
    { token }
  );
}

export async function fetchMotherCareInstructions(motherId: string, token: string) {
  return requestJson<{ careInstructions: CareInstructionItem[] }>(
    `/api/mothers/${encodeURIComponent(motherId)}/care-instructions`,
    { token }
  );
}

export async function acknowledgeCareInstruction(instructionId: string, token: string) {
  return requestJson<{ careInstruction: CareInstructionItem }>(
    `/api/care-instructions/${encodeURIComponent(instructionId)}/acknowledge`,
    { method: 'PATCH', token, body: { acknowledgementNote: 'Acknowledged in Aanchal Portal' } }
  );
}

export async function fetchReferrals(token: string) {
  return requestJson<{ referrals: ReferralItem[] }>('/api/referrals', { token });
}

export async function createReferral(
  payload: { motherId: string; triggerReason: string; ashaNotes?: string },
  token: string
) {
  return requestJson<{ referral: ReferralItem }>('/api/referrals', {
    method: 'POST',
    token,
    body: payload,
  });
}

export async function updateReferralStatus(
  referralId: string,
  payload: { status: string },
  token: string
) {
  return requestJson<{ referral: ReferralItem }>(`/api/referrals/${encodeURIComponent(referralId)}`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}

export async function submitCareInstruction(
  referralId: string,
  payload: { instructionText: string; followUpWithinHours?: number },
  token: string
) {
  return requestJson<{ careInstruction: CareInstructionItem }>(
    `/api/referrals/${encodeURIComponent(referralId)}/instructions`,
    { method: 'POST', token, body: payload }
  );
}

export async function fetchBookings(token: string) {
  return requestJson<{ bookings: BookingResult[] }>('/api/bookings', { token });
}

export async function updateBookingStatus(
  bookingId: string,
  payload: { status: string; notes?: string },
  token: string
) {
  return requestJson<{ booking: BookingResult }>(`/api/bookings/${encodeURIComponent(bookingId)}`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}

export async function fetchHospitalsList() {
  return requestJson<{ hospitals: HospitalDetails[] }>('/api/hospitals');
}

export async function fetchAllBeds() {
  return requestJson<{ beds: HospitalBedInfo[] }>('/api/beds');
}

export async function patchBedCapacity(
  bedId: string,
  payload: { availableBeds: number },
  token: string
) {
  return requestJson<{ bed: HospitalBedInfo }>(`/api/beds/${encodeURIComponent(bedId)}`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}

export async function fetchSosList(token: string) {
  return requestJson<{ sosRequests: SosResult[] }>('/api/sos', { token });
}

export async function updateSosStatus(
  sosId: string,
  payload: {
    status: string;
    ambulanceDispatched?: boolean;
    dispatchReference?: string | null;
    notes?: string;
  },
  token: string
) {
  return requestJson<{ sos: SosResult }>(`/api/sos/${encodeURIComponent(sosId)}`, {
    method: 'PATCH',
    token,
    body: payload,
  });
}

export async function fetchNotifications(token: string) {
  return requestJson<{ notifications: NotificationItem[]; unreadCount: number }>(
    '/api/notifications?limit=15',
    { token }
  );
}

export async function markNotificationRead(id: string, token: string) {
  return requestJson<{ notification: NotificationItem }>(
    `/api/notifications/${encodeURIComponent(id)}/read`,
    { method: 'PATCH', token }
  );
}

export async function fetchAiLanguages() {
  return requestJson<{ languages: Array<{ code: string; name: string; nativeName?: string }> }>(
    '/api/ai/languages'
  );
}

export async function askAiAssistant(
  payload: {
    message: string;
    languageCode: string;
    role: 'mother' | 'asha';
    patientContext?: Record<string, unknown>;
  },
  token: string
) {
  return requestJson<{
    reply: string;
    isEmergency: boolean;
    emergencyActions: string[];
    clinicalDisclaimer: string;
    source: string;
  }>('/api/ai/assistant', { method: 'POST', token, body: payload });
}

export function readOfflineClinicalQueue(): OfflineClinicalMutation[] {
  if (typeof window === 'undefined' || !window.localStorage) return [];
  try {
    const raw = window.localStorage.getItem(CLINICAL_QUEUE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as OfflineClinicalMutation[]) : [];
  } catch {
    return [];
  }
}

export function saveOfflineClinicalQueue(items: OfflineClinicalMutation[]): void {
  if (typeof window === 'undefined' || !window.localStorage) return;
  try {
    if (items.length === 0) window.localStorage.removeItem(CLINICAL_QUEUE_KEY);
    else window.localStorage.setItem(CLINICAL_QUEUE_KEY, JSON.stringify(items));
  } catch {
    // Ignore storage limit safely
  }
}

export function enqueueOfflineClinicalMutation(
  entityType: 'checkup' | 'mother',
  summaryLabel: string,
  payload: Record<string, unknown>
): OfflineClinicalMutation[] {
  const item: OfflineClinicalMutation = {
    clientMutationId: `asha-${entityType}-${Date.now()}-${Math.random().toString(36).slice(2, 7)}`,
    entityType,
    clientUpdatedAt: new Date().toISOString(),
    summaryLabel,
    payload,
  };
  const next = [...readOfflineClinicalQueue(), item];
  saveOfflineClinicalQueue(next);
  return next;
}

export async function syncOfflineClinicalQueue(token: string) {
  const queue = readOfflineClinicalQueue();
  if (queue.length === 0) return { applied: 0, duplicates: 0, conflicts: 0, rejected: 0 };
  const data = await requestJson<{
    applied: number;
    duplicates: number;
    conflicts: number;
    rejected: number;
    results: Array<{ clientMutationId: string; status: string }>;
  }>('/api/sync/batch', {
    method: 'POST',
    token,
    body: {
      items: queue.map((q) => ({
        clientMutationId: q.clientMutationId,
        entityType: q.entityType,
        clientUpdatedAt: q.clientUpdatedAt,
        payload: q.payload,
      })),
    },
  });
  const settled = new Set(
    (data.results || [])
      .filter((r) => r.status === 'APPLIED' || r.status === 'DUPLICATE')
      .map((r) => r.clientMutationId)
  );
  saveOfflineClinicalQueue(queue.filter((q) => !settled.has(q.clientMutationId)));
  return data;
}
