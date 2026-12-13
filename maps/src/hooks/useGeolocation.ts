/** Hook managing Browser Geolocation, manual selection, and privacy-safe coordinates. */

import { useCallback, useState } from 'react';
import { MANUAL_PRESET_LOCATIONS, MAP_CONFIG } from '../config/mapConfig';
import type { Coordinates, UserLocationState } from '../types/maps';
import { isValidCoordinates } from '../utils/haversine';

export function useGeolocation(initialCoords: Coordinates = MAP_CONFIG.defaultCenter) {
  const [state, setState] = useState<UserLocationState>({
    coords: isValidCoordinates(initialCoords) ? initialCoords : MAP_CONFIG.defaultCenter,
    source: 'default',
    accuracyMeters: null,
    label: MANUAL_PRESET_LOCATIONS[0].label,
    permissionDenied: false,
    error: null,
    isLocating: false,
  });

  const requestCurrentLocation = useCallback(() => {
    if (typeof navigator === 'undefined' || !navigator.geolocation) {
      setState((prev) => ({
        ...prev,
        isLocating: false,
        error: 'GPS geolocation is not supported on this browser. Please select a location manually.',
      }));
      return;
    }

    setState((prev) => ({ ...prev, isLocating: true, error: null }));

    navigator.geolocation.getCurrentPosition(
      (position) => {
        const nextCoords = {
          lat: position.coords.latitude,
          lng: position.coords.longitude,
        };
        if (!isValidCoordinates(nextCoords)) {
          setState((prev) => ({
            ...prev,
            isLocating: false,
            error: 'Received invalid GPS coordinates from device.',
          }));
          return;
        }
        setState({
          coords: nextCoords,
          source: 'gps',
          accuracyMeters: Number.isFinite(position.coords.accuracy)
            ? Math.round(position.coords.accuracy)
            : null,
          label: 'Current GPS Position',
          permissionDenied: false,
          error: null,
          isLocating: false,
        });
      },
      (geoErr) => {
        const denied = geoErr.code === 1;
        let msg = 'Unable to determine your GPS location. Please choose a manual village/area.';
        if (denied) {
          msg = 'Location permission was denied. Select a village/location manually below.';
        } else if (geoErr.code === 3) {
          msg = 'GPS location timed out. Move to an open area or pick a manual location.';
        }
        setState((prev) => ({
          ...prev,
          permissionDenied: denied,
          isLocating: false,
          error: msg,
        }));
      },
      {
        enableHighAccuracy: false,
        timeout: 10000,
        maximumAge: 60000,
      }
    );
  }, []);

  const setManualLocation = useCallback((coords: Coordinates, label = 'Manual Location') => {
    if (!isValidCoordinates(coords)) {
      setState((prev) => ({
        ...prev,
        error: 'Invalid manual coordinates. Latitude must be -90..90 and longitude -180..180.',
      }));
      return false;
    }
    setState({
      coords,
      source: 'manual',
      accuracyMeters: null,
      label,
      permissionDenied: false,
      error: null,
      isLocating: false,
    });
    return true;
  }, []);

  return {
    location: state,
    requestCurrentLocation,
    setManualLocation,
  };
}
