import { describe, expect, it } from 'vitest';
import { DEV_SAMPLE_FACILITIES } from '../src/config/mapConfig';
import { haversineKm, isValidCoordinates, sortFacilitiesByDistance } from '../src/utils/haversine';

describe('Maps Phase 6: Haversine, validation & facility sorting', () => {
  it('validates WGS84 coordinates properly', () => {
    expect(isValidCoordinates({ lat: 26.8467, lng: 80.9462 })).toBe(true);
    expect(isValidCoordinates({ lat: 91, lng: 80 })).toBe(false);
    expect(isValidCoordinates({ lat: 26, lng: -181 })).toBe(false);
    expect(isValidCoordinates({ lat: Number.NaN, lng: 80 })).toBe(false);
  });

  it('computes distance and sorts facilities nearest-first', () => {
    const origin = { lat: 26.8467, lng: 80.9462 };
    const sorted = sortFacilitiesByDistance(DEV_SAMPLE_FACILITIES, origin);
    expect(sorted.length).toBe(5);
    expect(sorted[0].distanceKm).toBeTypeOf('number');
    for (let i = 1; i < sorted.length; i += 1) {
      expect((sorted[i].distanceKm ?? 0) >= (sorted[i - 1].distanceKm ?? 0)).toBe(true);
    }
    const direct = haversineKm(origin, {
      lat: sorted[0].latitude,
      lng: sorted[0].longitude,
    });
    expect(sorted[0].distanceKm).toBe(direct);
  });
});
