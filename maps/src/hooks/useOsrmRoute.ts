/** Hook managing OSRM route state, cancellation, and graceful errors. */

import { useCallback, useEffect, useRef, useState } from 'react';
import { fetchOsrmRoute } from '../services/osrmService';
import type { Coordinates, HealthcareFacility, OsrmRouteInfo } from '../types/maps';

export function useOsrmRoute() {
  const [route, setRoute] = useState<OsrmRouteInfo | null>(null);
  const [isRouting, setIsRouting] = useState<boolean>(false);
  const [routeError, setRouteError] = useState<string | null>(null);
  const abortRef = useRef<AbortController | null>(null);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const handleOnline = () => {
      setRouteError((prev) =>
        prev && /offline|reach public OSRM|timed out/i.test(prev) ? null : prev
      );
    };
    window.addEventListener('online', handleOnline);
    return () => {
      window.removeEventListener('online', handleOnline);
      abortRef.current?.abort();
    };
  }, []);

  const requestRoute = useCallback(async (origin: Coordinates, facility: HealthcareFacility) => {
    abortRef.current?.abort();
    const controller = new AbortController();
    abortRef.current = controller;

    setIsRouting(true);
    setRouteError(null);

    try {
      const nextRoute = await fetchOsrmRoute(origin, facility, controller.signal);
      if (!controller.signal.aborted) {
        setRoute(nextRoute);
        setIsRouting(false);
      }
    } catch (err) {
      if (!controller.signal.aborted) {
        setRoute(null);
        setIsRouting(false);
        setRouteError(
          err instanceof Error && err.message
            ? err.message
            : 'Unable to calculate route right now.'
        );
      }
    }
  }, []);

  const clearRoute = useCallback(() => {
    abortRef.current?.abort();
    setRoute(null);
    setRouteError(null);
    setIsRouting(false);
  }, []);

  return {
    route,
    isRouting,
    routeError,
    requestRoute,
    clearRoute,
  };
}
