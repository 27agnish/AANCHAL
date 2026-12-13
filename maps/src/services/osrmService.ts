/** OSRM driving route client with strict coordinate validation and graceful error handling. */

import { MAP_CONFIG } from '../config/mapConfig';
import type { Coordinates, HealthcareFacility, OsrmRouteInfo, RouteStep } from '../types/maps';
import { isValidCoordinates } from '../utils/haversine';

function formatOsrmStep(step: Record<string, unknown>): RouteStep {
  const maneuver = (step.maneuver as Record<string, unknown> | undefined) || {};
  const mType = String(maneuver.type || 'continue');
  const modifier = maneuver.modifier ? ` ${String(maneuver.modifier)}` : '';
  const roadName = String(step.name || '').trim();
  const instruction = roadName ? `${mType}${modifier} onto ${roadName}` : `${mType}${modifier}`;
  return {
    instruction: instruction.charAt(0).toUpperCase() + instruction.slice(1),
    distanceMeters: Number(step.distance || 0),
    durationSeconds: Number(step.duration || 0),
  };
}

export async function fetchOsrmRoute(
  origin: Coordinates,
  facility: HealthcareFacility,
  signal?: AbortSignal
): Promise<OsrmRouteInfo> {
  if (!isValidCoordinates(origin)) {
    throw new Error('Your selected origin coordinates are invalid.');
  }
  const dest: Coordinates = { lat: facility.latitude, lng: facility.longitude };
  if (!isValidCoordinates(dest)) {
    throw new Error('Selected facility has invalid coordinates.');
  }

  if (typeof navigator !== 'undefined' && navigator.onLine === false) {
    throw new Error('Live OSRM routing is unavailable while offline.');
  }

  const url =
    `${MAP_CONFIG.osrmBaseUrl}/route/v1/driving/` +
    `${origin.lng},${origin.lat};${dest.lng},${dest.lat}` +
    `?overview=full&geometries=geojson&steps=true`;

  const controller = new AbortController();
  const timeoutId = globalThis.setTimeout(() => controller.abort(), MAP_CONFIG.requestTimeoutMs);
  const onAbort = () => controller.abort();
  signal?.addEventListener('abort', onAbort, { once: true });

  try {
    const res = await fetch(url, { method: 'GET', signal: controller.signal });
    if (res.status === 429) {
      throw new Error('Public routing service is temporarily rate-limited. Please retry in a few seconds.');
    }
    if (res.status >= 500) {
      throw new Error(
        `Public routing server is temporarily unavailable (HTTP ${res.status}). Use facility phone or dial 108 directly.`
      );
    }
    if (!res.ok) {
      throw new Error(`Routing server returned HTTP ${res.status}.`);
    }

    let json: Record<string, unknown>;
    try {
      json = (await res.json()) as Record<string, unknown>;
    } catch {
      throw new Error('Routing server returned an invalid or unreadable response.');
    }

    const routes = Array.isArray(json?.routes) ? json.routes : [];
    if (json?.code !== 'Ok' || routes.length === 0) {
      throw new Error('No drivable road route was found between these coordinates.');
    }

    const primary = routes[0] as {
      distance?: unknown;
      duration?: unknown;
      geometry?: { coordinates?: unknown[] };
      legs?: Array<{ steps?: Record<string, unknown>[] }>;
    };
    const rawCoords: unknown[] = primary?.geometry?.coordinates || [];
    const geometry: [number, number][] = rawCoords
      .filter(
        (pair): pair is [number, number] =>
          Array.isArray(pair) &&
          pair.length >= 2 &&
          Number.isFinite(Number(pair[0])) &&
          Number.isFinite(Number(pair[1]))
      )
      .map(([lng, lat]) => [Number(lat), Number(lng)]);

    if (geometry.length < 2) {
      throw new Error('Routing server returned an incomplete route geometry.');
    }

    const rawSteps: Record<string, unknown>[] = Array.isArray(primary?.legs?.[0]?.steps)
      ? primary.legs[0].steps
      : [];

    return {
      facilityId: facility.id,
      facilityName: facility.name,
      distanceMeters: Number(primary.distance || 0),
      durationSeconds: Number(primary.duration || 0),
      geometry,
      steps: rawSteps.slice(0, 8).map(formatOsrmStep),
      fetchedAt: new Date().toISOString(),
    };
  } catch (err) {
    if ((err as Error)?.name === 'AbortError' && !signal?.aborted) {
      throw new Error('Route request timed out due to slow network. Please retry or use facility contact.');
    }
    if (err instanceof TypeError) {
      throw new Error('Unable to reach public OSRM routing server. Check your internet connection.');
    }
    throw err;
  } finally {
    globalThis.clearTimeout(timeoutId);
    signal?.removeEventListener('abort', onAbort);
  }
}

export function formatDistance(meters: number): string {
  if (!Number.isFinite(meters) || meters < 0) return '—';
  if (meters < 1000) return `${Math.round(meters)} m`;
  return `${(meters / 1000).toFixed(1)} km`;
}

export function formatDuration(seconds: number): string {
  if (!Number.isFinite(seconds) || seconds < 0) return '—';
  const mins = Math.max(1, Math.round(seconds / 60));
  if (mins < 60) return `~${mins} min`;
  const hrs = Math.floor(mins / 60);
  const rem = mins % 60;
  return rem > 0 ? `~${hrs} hr ${rem} min` : `~${hrs} hr`;
}
