/** Client-side WGS84 validation and Haversine distance helpers. */

import type { Coordinates, HealthcareFacility } from '../types/maps';

const EARTH_RADIUS_KM = 6371;

export function isValidCoordinates(coords: Partial<Coordinates> | null | undefined): coords is Coordinates {
  if (!coords) return false;
  const { lat, lng } = coords;
  return (
    typeof lat === 'number' &&
    typeof lng === 'number' &&
    Number.isFinite(lat) &&
    Number.isFinite(lng) &&
    lat >= -90 &&
    lat <= 90 &&
    lng >= -180 &&
    lng <= 180
  );
}

export function haversineKm(a: Coordinates, b: Coordinates): number {
  if (!isValidCoordinates(a) || !isValidCoordinates(b)) {
    throw new Error('Invalid coordinates supplied to haversineKm.');
  }
  const toRad = (deg: number) => (deg * Math.PI) / 180;
  const dLat = toRad(b.lat - a.lat);
  const dLng = toRad(b.lng - a.lng);
  const lat1 = toRad(a.lat);
  const lat2 = toRad(b.lat);

  const sinDLat = Math.sin(dLat / 2);
  const sinDLng = Math.sin(dLng / 2);
  const h = sinDLat * sinDLat + Math.cos(lat1) * Math.cos(lat2) * sinDLng * sinDLng;
  const c = 2 * Math.atan2(Math.sqrt(h), Math.sqrt(1 - h));
  return Number((EARTH_RADIUS_KM * c).toFixed(2));
}

export function sortFacilitiesByDistance(
  facilities: HealthcareFacility[],
  origin: Coordinates
): HealthcareFacility[] {
  return facilities
    .map((fac) => {
      const valid = isValidCoordinates({ lat: fac.latitude, lng: fac.longitude });
      const distanceKm = valid
        ? haversineKm(origin, { lat: fac.latitude, lng: fac.longitude })
        : null;
      return { ...fac, distanceKm };
    })
    .sort((a, b) => {
      if (a.distanceKm == null && b.distanceKm == null) return 0;
      if (a.distanceKm == null) return 1;
      if (b.distanceKm == null) return -1;
      return a.distanceKm - b.distanceKm;
    });
}

/** Round displayed coordinates to ~1.1 km precision so exact user GPS is not exposed in UI text. */
export function formatCoarseLocation(coords: Coordinates): string {
  return `${coords.lat.toFixed(2)}°, ${coords.lng.toFixed(2)}° (approx.)`;
}
