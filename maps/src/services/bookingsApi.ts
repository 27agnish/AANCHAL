/** Backend Appointments, Offline Booking Queue Sync, and Emergency SOS API clients. */

import { MAP_CONFIG } from '../config/mapConfig';
import type {
  BookingCreatePayload,
  BookingResult,
  OfflineQueuedBooking,
  SosResult,
  SosTriggerPayload,
} from '../types/maps';

const OFFLINE_BOOKINGS_STORAGE_KEY = 'aanchal_maps_offline_bookings_v1';

export class ApiRequestError extends Error {
  status: number;
  code: string;

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

async function postAuthorizedJson<T>(
  path: string,
  body: unknown,
  authToken: string,
  signal?: AbortSignal
): Promise<T> {
  if (!authToken || !authToken.trim()) {
    throw new ApiRequestError(401, 'UNAUTHENTICATED', 'Please sign in before submitting this request.');
  }

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), MAP_CONFIG.requestTimeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort, { once: true });

  try {
    const res = await fetch(`${MAP_CONFIG.apiBaseUrl}${path}`, {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        Authorization: `Bearer ${authToken.trim()}`,
      },
      body: JSON.stringify(body),
      signal: controller.signal,
    });
    const json = await res.json().catch(() => ({}));
    if (!res.ok || json?.success === false) {
      const errObj = (json?.error as { code?: string; message?: string } | undefined) || {};
      throw new ApiRequestError(
        res.status,
        errObj.code || 'API_ERROR',
        errObj.message || `Request failed with HTTP ${res.status}.`
      );
    }
    return (json?.data ?? {}) as T;
  } catch (err) {
    if (err instanceof ApiRequestError) {
      throw err;
    }
    if ((err as Error)?.name === 'AbortError' && !signal?.aborted) {
      throw new ApiRequestError(408, 'TIMEOUT', 'Request timed out. Check connection and try again.');
    }
    throw new ApiRequestError(503, 'NETWORK_ERROR', 'Unable to reach the Anchal backend server.');
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', onAbort);
  }
}

export async function createAppointmentBooking(
  payload: BookingCreatePayload,
  authToken: string,
  signal?: AbortSignal
): Promise<BookingResult> {
  const data = await postAuthorizedJson<{ booking: BookingResult }>(
    '/api/bookings',
    payload,
    authToken,
    signal
  );
  if (!data?.booking) {
    throw new ApiRequestError(500, 'INVALID_RESPONSE', 'Booking confirmation payload was missing.');
  }
  return data.booking;
}

export async function triggerEmergencySos(
  payload: SosTriggerPayload,
  authToken: string,
  signal?: AbortSignal
): Promise<SosResult> {
  const data = await postAuthorizedJson<{ sos: SosResult }>('/api/sos', payload, authToken, signal);
  if (!data?.sos) {
    throw new ApiRequestError(500, 'INVALID_RESPONSE', 'SOS response payload was missing.');
  }
  return data.sos;
}

export function readOfflineBookingQueue(): OfflineQueuedBooking[] {
  if (typeof window === 'undefined' || !window.localStorage) {
    return [];
  }
  try {
    const raw = window.localStorage.getItem(OFFLINE_BOOKINGS_STORAGE_KEY);
    if (!raw) return [];
    const parsed = JSON.parse(raw);
    return Array.isArray(parsed) ? (parsed as OfflineQueuedBooking[]) : [];
  } catch {
    return [];
  }
}

function saveOfflineBookingQueue(items: OfflineQueuedBooking[]): void {
  if (typeof window === 'undefined' || !window.localStorage) {
    return;
  }
  try {
    if (items.length === 0) {
      window.localStorage.removeItem(OFFLINE_BOOKINGS_STORAGE_KEY);
    } else {
      window.localStorage.setItem(OFFLINE_BOOKINGS_STORAGE_KEY, JSON.stringify(items));
    }
  } catch {
    // Ignore storage quota issues safely
  }
}

export function queueOfflineBooking(
  payload: BookingCreatePayload,
  facilityName: string
): OfflineQueuedBooking {
  const entry: OfflineQueuedBooking = {
    clientMutationId: `map-bkg-${Date.now()}-${Math.random().toString(36).slice(2, 8)}`,
    entityType: 'booking',
    clientUpdatedAt: new Date().toISOString(),
    facilityName,
    payload,
  };
  const existing = readOfflineBookingQueue();
  saveOfflineBookingQueue([...existing, entry]);
  return entry;
}

export function clearOfflineBookingQueue(): void {
  saveOfflineBookingQueue([]);
}

export async function syncQueuedBookings(
  authToken: string
): Promise<{ applied: number; duplicates: number; rejected: number }> {
  const queue = readOfflineBookingQueue();
  if (queue.length === 0) {
    return { applied: 0, duplicates: 0, rejected: 0 };
  }
  const data = await postAuthorizedJson<{
    applied: number;
    duplicates: number;
    conflicts: number;
    rejected: number;
    results: Array<{ clientMutationId: string; status: string }>;
  }>(
    '/api/sync/batch',
    {
      items: queue.map((q) => ({
        clientMutationId: q.clientMutationId,
        entityType: q.entityType,
        clientUpdatedAt: q.clientUpdatedAt,
        payload: q.payload,
      })),
    },
    authToken
  );

  const settledIds = new Set(
    (data.results || [])
      .filter((r) => r.status === 'APPLIED' || r.status === 'DUPLICATE')
      .map((r) => r.clientMutationId)
  );
  saveOfflineBookingQueue(queue.filter((q) => !settledIds.has(q.clientMutationId)));

  return {
    applied: data.applied || 0,
    duplicates: data.duplicates || 0,
    rejected: data.rejected || 0,
  };
}
