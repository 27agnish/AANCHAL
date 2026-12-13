/** localStorage cache for previously fetched healthcare facilities with stale detection. */

import { MAP_CONFIG } from '../config/mapConfig';
import type { HealthcareFacility } from '../types/maps';

export const FACILITY_CACHE_KEY = 'aanchal_maps_facilities_cache_v1';

export interface CachedFacilitiesPayload {
  facilities: HealthcareFacility[];
  fetchedAt: string;
}

function getStorage(): Storage | null {
  try {
    const candidate =
      typeof window !== 'undefined' && window.localStorage
        ? window.localStorage
        : typeof globalThis !== 'undefined'
        ? globalThis.localStorage
        : null;
    if (
      candidate &&
      typeof candidate.getItem === 'function' &&
      typeof candidate.setItem === 'function'
    ) {
      return candidate;
    }
  } catch {
    return null;
  }
  return null;
}

export function saveFacilitiesCache(facilities: HealthcareFacility[], fetchedAt: string): void {
  const storage = getStorage();
  if (!storage || !Array.isArray(facilities)) return;
  try {
    const payload: CachedFacilitiesPayload = { facilities, fetchedAt };
    storage.setItem(FACILITY_CACHE_KEY, JSON.stringify(payload));
  } catch {
    // Ignore storage quota or private-browsing errors
  }
}

export function readFacilitiesCache(): {
  facilities: HealthcareFacility[];
  fetchedAt: string;
  isStale: boolean;
} | null {
  const storage = getStorage();
  if (!storage) return null;
  try {
    const raw = storage.getItem(FACILITY_CACHE_KEY);
    if (!raw) return null;
    const parsed = JSON.parse(raw) as Partial<CachedFacilitiesPayload>;
    if (!parsed || !Array.isArray(parsed.facilities) || typeof parsed.fetchedAt !== 'string') {
      return null;
    }
    const ts = Date.parse(parsed.fetchedAt);
    const isStale = !Number.isFinite(ts) || Date.now() - ts > MAP_CONFIG.cacheTtlMs;
    return {
      facilities: parsed.facilities,
      fetchedAt: parsed.fetchedAt,
      isStale,
    };
  } catch {
    return null;
  }
}

export function clearFacilitiesCache(): void {
  const storage = getStorage();
  if (!storage) return;
  try {
    storage.removeItem(FACILITY_CACHE_KEY);
  } catch {
    // Ignore
  }
}
