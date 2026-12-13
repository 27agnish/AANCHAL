import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DEV_SAMPLE_FACILITIES } from '../src/config/mapConfig';
import { fetchFacilitiesFromBackend } from '../src/services/facilitiesApi';
import { fetchOsrmRoute } from '../src/services/osrmService';
import { clearFacilitiesCache, readFacilitiesCache, saveFacilitiesCache } from '../src/utils/cache';

describe('Maps Phase 8: Offline Caching, Stale Detection & Routing Unavailability', () => {
  beforeEach(() => {
    clearFacilitiesCache();
    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: true,
      configurable: true,
    });
  });

  it('caches facilities on backend success and serves stale cache when offline', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({
        ok: true,
        json: async () => ({ success: true, data: { facilities: DEV_SAMPLE_FACILITIES } }),
      })
    );

    const live = await fetchFacilitiesFromBackend({ origin: { lat: 26.8467, lng: 80.9462 } });
    expect(live.dataSource).toBe('backend');
    expect(live.isStale).toBe(false);
    expect(readFacilitiesCache()?.facilities.length).toBe(5);

    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: false,
      configurable: true,
    });

    const offline = await fetchFacilitiesFromBackend({ origin: { lat: 26.8467, lng: 80.9462 } });
    expect(offline.dataSource).toBe('cache');
    expect(offline.isStale).toBe(true);
    expect(offline.warning).toContain('live routing is unavailable');

    vi.unstubAllGlobals();
  });

  it('marks older cache entries as stale based on TTL', () => {
    const oldIso = new Date(Date.now() - 60 * 60 * 1000).toISOString();
    saveFacilitiesCache(DEV_SAMPLE_FACILITIES, oldIso);
    const cached = readFacilitiesCache();
    expect(cached).not.toBeNull();
    expect(cached?.isStale).toBe(true);
  });

  it('explicitly rejects live OSRM routing when offline', async () => {
    Object.defineProperty(globalThis.navigator, 'onLine', {
      value: false,
      configurable: true,
    });

    await expect(
      fetchOsrmRoute({ lat: 26.8467, lng: 80.9462 }, DEV_SAMPLE_FACILITIES[0])
    ).rejects.toThrow('unavailable while offline');
  });
});
