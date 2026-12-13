/** Hook managing facility loading, offline status tracking, filtering, and distance sorting. */

import { useCallback, useEffect, useMemo, useState } from 'react';
import { fetchFacilitiesFromBackend } from '../services/facilitiesApi';
import type {
  Coordinates,
  FacilityDataSource,
  FacilityType,
  HealthcareFacility,
} from '../types/maps';
import { sortFacilitiesByDistance } from '../utils/haversine';

export interface UseFacilitiesOptions {
  origin: Coordinates;
}

export function useFacilities({ origin }: UseFacilitiesOptions) {
  const [allFacilities, setAllFacilities] = useState<HealthcareFacility[]>([]);
  const [dataSource, setDataSource] = useState<FacilityDataSource>('backend');
  const [fetchedAt, setFetchedAt] = useState<string | null>(null);
  const [isStaleCache, setIsStaleCache] = useState<boolean>(false);
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== 'undefined' && navigator.onLine === false
  );
  const [isLoading, setIsLoading] = useState<boolean>(true);
  const [error, setError] = useState<string | null>(null);
  const [warning, setWarning] = useState<string | null>(null);

  const [searchQuery, setSearchQuery] = useState<string>('');
  const [debouncedSearch, setDebouncedSearch] = useState<string>('');
  const [selectedType, setSelectedType] = useState<FacilityType | 'ALL'>('ALL');
  const [onlyAvailableBeds, setOnlyAvailableBeds] = useState<boolean>(false);

  useEffect(() => {
    const timer = globalThis.setTimeout(() => {
      setDebouncedSearch(searchQuery);
    }, 220);
    return () => globalThis.clearTimeout(timer);
  }, [searchQuery]);

  const loadFacilities = useCallback(async () => {
    const controller = new AbortController();
    setIsLoading(true);
    setError(null);

    try {
      const result = await fetchFacilitiesFromBackend(
        {
          origin,
          facilityType: selectedType,
          search: debouncedSearch,
        },
        controller.signal
      );
      setAllFacilities(result.facilities);
      setDataSource(result.dataSource);
      setFetchedAt(result.fetchedAt);
      setIsStaleCache(result.isStale);
      setWarning(result.warning);
    } catch (err) {
      if ((err as Error)?.name !== 'AbortError') {
        setError('Unable to load healthcare facilities.');
      }
    } finally {
      setIsLoading(false);
    }

    return () => controller.abort();
  }, [origin.lat, origin.lng, selectedType, debouncedSearch]);

  useEffect(() => {
    void loadFacilities();
  }, [loadFacilities]);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const handleOnline = () => {
      setIsOffline(false);
      void loadFacilities();
    };
    const handleOffline = () => {
      setIsOffline(true);
      void loadFacilities();
    };
    window.addEventListener('online', handleOnline);
    window.addEventListener('offline', handleOffline);
    return () => {
      window.removeEventListener('online', handleOnline);
      window.removeEventListener('offline', handleOffline);
    };
  }, [loadFacilities]);

  const filteredFacilities = useMemo(() => {
    const q = searchQuery.trim().toLowerCase();
    const sorted = sortFacilitiesByDistance(allFacilities, origin);

    return sorted.filter((fac) => {
      if (selectedType !== 'ALL' && fac.facilityType !== selectedType) {
        return false;
      }
      if (
        onlyAvailableBeds &&
        !(typeof fac.totalAvailableBeds === 'number' && fac.totalAvailableBeds > 0)
      ) {
        return false;
      }
      if (q) {
        const haystack = [
          fac.name,
          fac.address,
          fac.villageOrCity,
          fac.district,
          ...fac.services,
        ]
          .join(' ')
          .toLowerCase();
        if (!haystack.includes(q)) return false;
      }
      return true;
    });
  }, [allFacilities, origin, searchQuery, selectedType, onlyAvailableBeds]);

  return {
    facilities: filteredFacilities,
    totalCount: allFacilities.length,
    dataSource,
    fetchedAt,
    isStaleCache,
    isOffline,
    isLoading,
    error,
    warning,
    searchQuery,
    setSearchQuery,
    selectedType,
    setSelectedType,
    onlyAvailableBeds,
    setOnlyAvailableBeds,
    reload: loadFacilities,
  };
}
