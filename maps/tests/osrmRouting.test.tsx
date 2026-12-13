import { describe, expect, it, vi } from 'vitest';
import { DEV_SAMPLE_FACILITIES } from '../src/config/mapConfig';
import { fetchOsrmRoute, formatDistance, formatDuration } from '../src/services/osrmService';

describe('Maps Phase 7: OSRM Routing & Coordinate Guards', () => {
  it('rejects invalid origin or facility coordinates before calling network', async () => {
    const facility = DEV_SAMPLE_FACILITIES[0];
    await expect(fetchOsrmRoute({ lat: 200, lng: 80 }, facility)).rejects.toThrow(
      'origin coordinates are invalid'
    );
    await expect(
      fetchOsrmRoute({ lat: 26.8467, lng: 80.9462 }, { ...facility, latitude: -100 })
    ).rejects.toThrow('invalid coordinates');
  });

  it('parses OSRM GeoJSON route geometry into [lat, lng] coordinates', async () => {
    const fetchMock = vi.fn().mockResolvedValue({
      ok: true,
      json: async () => ({
        code: 'Ok',
        routes: [
          {
            distance: 4250,
            duration: 540,
            geometry: {
              coordinates: [
                [80.9462, 26.8467],
                [80.9714, 26.8612],
              ],
            },
            legs: [{ steps: [{ maneuver: { type: 'depart' }, name: 'PHC Road', distance: 4250, duration: 540 }] }],
          },
        ],
      }),
    });
    vi.stubGlobal('fetch', fetchMock);

    const route = await fetchOsrmRoute({ lat: 26.8467, lng: 80.9462 }, DEV_SAMPLE_FACILITIES[0]);
    expect(route.geometry).toEqual([
      [26.8467, 80.9462],
      [26.8612, 80.9714],
    ]);
    expect(formatDistance(route.distanceMeters)).toBe('4.3 km');
    expect(formatDuration(route.durationSeconds)).toBe('~9 min');

    vi.unstubAllGlobals();
  });

  it('handles OSRM routing server failures gracefully', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue({ ok: false, status: 502 })
    );

    await expect(
      fetchOsrmRoute({ lat: 26.8467, lng: 80.9462 }, DEV_SAMPLE_FACILITIES[0])
    ).rejects.toThrow('HTTP 502');

    vi.unstubAllGlobals();
  });
});
