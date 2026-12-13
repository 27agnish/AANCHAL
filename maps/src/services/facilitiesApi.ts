/** Backend facility API client with offline cache, stale tracking, and dev sample fallback. */

import { DEV_SAMPLE_FACILITIES, MAP_CONFIG } from '../config/mapConfig';
import type {
  Coordinates,
  FacilityDataSource,
  FacilityType,
  HealthcareFacility,
} from '../types/maps';
import { readFacilitiesCache, saveFacilitiesCache } from '../utils/cache';
import { sortFacilitiesByDistance } from '../utils/haversine';

export interface FetchFacilitiesParams {
  origin: Coordinates;
  facilityType?: FacilityType | 'ALL';
  search?: string;
  onlyEmergency?: boolean;
}

export interface FetchFacilitiesResult {
  facilities: HealthcareFacility[];
  dataSource: FacilityDataSource;
  fetchedAt: string;
  isStale: boolean;
  warning: string | null;
}

export async function fetchFacilitiesFromBackend(
  params: FetchFacilitiesParams,
  signal?: AbortSignal
): Promise<FetchFacilitiesResult> {
  const isOffline = typeof navigator !== 'undefined' && navigator.onLine === false;

  if (isOffline) {
    const cached = readFacilitiesCache();
    if (cached && cached.facilities.length > 0) {
      return {
        facilities: sortFacilitiesByDistance(cached.facilities, params.origin),
        dataSource: 'cache',
        fetchedAt: cached.fetchedAt,
        isStale: true,
        warning:
          'Offline mode: showing cached facilities. Available bed counts may be outdated and live routing is unavailable.',
      };
    }
    return {
      facilities: sortFacilitiesByDistance(DEV_SAMPLE_FACILITIES, params.origin),
      dataSource: 'dev-sample',
      fetchedAt: new Date().toISOString(),
      isStale: true,
      warning:
        'Offline mode with no cached data. Showing clearly labelled development sample facilities.',
    };
  }

  const query = new URLSearchParams({
    lat: String(params.origin.lat),
    lng: String(params.origin.lng),
  });
  if (params.facilityType && params.facilityType !== 'ALL') {
    query.set('facilityType', params.facilityType);
  }
  if (params.search && params.search.trim()) {
    query.set('search', params.search.trim());
  }
  if (params.onlyEmergency) {
    query.set('onlyEmergency', 'true');
  }

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), MAP_CONFIG.requestTimeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort, { once: true });

  try {
    const res = await fetch(`${MAP_CONFIG.apiBaseUrl}/api/facilities?${query.toString()}`, {
      method: 'GET',
      signal: controller.signal,
    });
    if (!res.ok) {
      throw new Error(`Backend responded with HTTP ${res.status}`);
    }
    const json = await res.json();
    const rawList: HealthcareFacility[] = Array.isArray(json?.data?.facilities)
      ? json.data.facilities
      : [];
    const sorted = sortFacilitiesByDistance(rawList, params.origin);
    const fetchedAt = new Date().toISOString();
    const isUnfiltered =
      (!params.facilityType || params.facilityType === 'ALL') &&
      !(params.search && params.search.trim()) &&
      !params.onlyEmergency;
    if (isUnfiltered) {
      saveFacilitiesCache(sorted, fetchedAt);
    }

    return {
      facilities: sorted,
      dataSource: 'backend',
      fetchedAt,
      isStale: false,
      warning: null,
    };
  } catch (err) {
    if (signal?.aborted) {
      throw err;
    }
    const cached = readFacilitiesCache();
    if (cached && cached.facilities.length > 0) {
      return {
        facilities: sortFacilitiesByDistance(cached.facilities, params.origin),
        dataSource: 'cache',
        fetchedAt: cached.fetchedAt,
        isStale: true,
        warning:
          'Backend unreachable: showing cached facilities. Bed counts may be stale until reconnected.',
      };
    }

    const sortedSamples = sortFacilitiesByDistance(DEV_SAMPLE_FACILITIES, params.origin);
    return {
      facilities: sortedSamples,
      dataSource: 'dev-sample',
      fetchedAt: new Date().toISOString(),
      isStale: true,
      warning:
        'Live facility backend unavailable. Showing clearly labelled development sample facilities.',
    };
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', onAbort);
  }
}
