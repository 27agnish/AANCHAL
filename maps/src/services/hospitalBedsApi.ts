/** Backend Hospital & Ward-Level Bed API client (/api/hospitals/{id}, /api/beds/{id}). */

import { MAP_CONFIG } from '../config/mapConfig';
import type { Coordinates, HospitalBedInfo, HospitalDetails } from '../types/maps';

export interface HospitalDetailsFetchResult {
  hospital: HospitalDetails | null;
  beds: HospitalBedInfo[];
  error: string | null;
  unavailableReason: 'offline' | 'not-hospital' | 'network' | null;
}

export async function fetchHospitalDetails(
  hospitalId: string | null | undefined,
  origin?: Coordinates,
  signal?: AbortSignal
): Promise<HospitalDetailsFetchResult> {
  if (!hospitalId) {
    return {
      hospital: null,
      beds: [],
      error: null,
      unavailableReason: 'not-hospital',
    };
  }

  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    return {
      hospital: null,
      beds: [],
      error: 'Live ward bed counts are unavailable offline. Displayed facility total may be cached.',
      unavailableReason: 'offline',
    };
  }

  const query = new URLSearchParams();
  if (origin && Number.isFinite(origin.lat) && Number.isFinite(origin.lng)) {
    query.set('lat', String(origin.lat));
    query.set('lng', String(origin.lng));
  }
  const qs = query.toString() ? `?${query.toString()}` : '';

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), MAP_CONFIG.requestTimeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort, { once: true });

  try {
    const res = await fetch(`${MAP_CONFIG.apiBaseUrl}/api/hospitals/${encodeURIComponent(hospitalId)}${qs}`, {
      method: 'GET',
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`Hospital service responded with HTTP ${res.status}`);
    }
    const json = await res.json();
    const hospital = (json?.data?.hospital as HospitalDetails | undefined) ?? null;
    if (hospital) {
      return {
        hospital,
        beds: Array.isArray(hospital.beds) ? hospital.beds : [],
        error: null,
        unavailableReason: null,
      };
    }

    // Fallback to /api/beds/{hospitalId} if hospital envelope omitted beds
    const bedRes = await fetch(`${MAP_CONFIG.apiBaseUrl}/api/beds/${encodeURIComponent(hospitalId)}`, {
      method: 'GET',
      signal: controller.signal,
    });
    if (!bedRes.ok) {
      throw new Error(`Beds endpoint returned HTTP ${bedRes.status}`);
    }
    const bedJson = await bedRes.json();
    const beds = Array.isArray(bedJson?.data?.beds) ? (bedJson.data.beds as HospitalBedInfo[]) : [];
    return {
      hospital: null,
      beds,
      error: null,
      unavailableReason: null,
    };
  } catch (err) {
    if (signal?.aborted) {
      throw err;
    }
    return {
      hospital: null,
      beds: [],
      error: 'Unable to fetch live ward bed availability from backend.',
      unavailableReason: 'network',
    };
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', onAbort);
  }
}
