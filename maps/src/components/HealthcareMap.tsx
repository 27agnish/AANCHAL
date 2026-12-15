/** Reusable React-Leaflet OpenStreetMap component honoring OSM tile usage policies. */

import L from 'leaflet';
import { useEffect, useState } from 'react';
import { MapContainer, Marker, Polyline, Popup, TileLayer, useMap } from 'react-leaflet';
import { MAP_CONFIG } from '../config/mapConfig';
import type { Coordinates, HealthcareFacility, OsrmRouteInfo } from '../types/maps';
import { isValidCoordinates } from '../utils/haversine';
import { FacilityMarker } from './FacilityMarker';

export interface HealthcareMapProps {
  center: Coordinates;
  userLocation?: Coordinates | null;
  facilities: HealthcareFacility[];
  selectedFacilityId: string | null;
  activeRoute?: OsrmRouteInfo | null;
  recenterTrigger?: number;
  onSelectFacility: (facility: HealthcareFacility) => void;
  onGetDirections: (facility: HealthcareFacility) => void;
  onBookFacility?: (facility: HealthcareFacility) => void;
}

const USER_POSITION_ICON = L.divIcon({
  className: 'aanchal-user-marker',
  html: `<div style="
    width:18px;
    height:18px;
    border-radius:9999px;
    background:#A23E18;
    border:3px solid #ffffff;
    box-shadow:0 0 0 5px rgba(162,62,24,0.25);
  " aria-label="Your current location"></div>`,
  iconSize: [18, 18],
  iconAnchor: [9, 9],
});

function MapViewportController({
  center,
  recenterTrigger,
  routeGeometry,
}: {
  center: Coordinates;
  recenterTrigger: number;
  routeGeometry?: [number, number][];
}) {
  const map = useMap();

  useEffect(() => {
    if (routeGeometry && routeGeometry.length >= 2) {
      const bounds = L.latLngBounds(routeGeometry.map(([lat, lng]) => L.latLng(lat, lng)));
      map.fitBounds(bounds, { padding: [40, 40] });
    }
  }, [map, routeGeometry]);

  useEffect(() => {
    if (recenterTrigger > 0 && isValidCoordinates(center)) {
      map.setView([center.lat, center.lng], Math.max(map.getZoom(), 13), { animate: true });
    }
  }, [map, center.lat, center.lng, recenterTrigger]);

  return null;
}

export function HealthcareMap({
  center,
  userLocation,
  facilities,
  selectedFacilityId,
  activeRoute,
  recenterTrigger = 0,
  onSelectFacility,
  onGetDirections,
  onBookFacility,
}: HealthcareMapProps) {
  const [tileSource, setTileSource] = useState<'primary' | 'fallback' | 'failed'>('primary');
  const [tileRetryKey, setTileRetryKey] = useState(0);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const handleOnline = () => {
      setTileSource('primary');
      setTileRetryKey((k) => k + 1);
    };
    window.addEventListener('online', handleOnline);
    return () => window.removeEventListener('online', handleOnline);
  }, []);

  const handleTileError = () => {
    const isOffline = typeof navigator !== 'undefined' && navigator.onLine === false;
    setTileSource((prev) => {
      if (prev === 'primary' && !isOffline && MAP_CONFIG.fallbackTileUrl) {
        return 'fallback';
      }
      return 'failed';
    });
  };

  const safeCenter = isValidCoordinates(center) ? center : MAP_CONFIG.defaultCenter;
  const validFacilities = facilities.filter((f) =>
    isValidCoordinates({ lat: f.latitude, lng: f.longitude })
  );

  const activeTileUrl =
    tileSource === 'fallback' ? MAP_CONFIG.fallbackTileUrl : MAP_CONFIG.osmTileUrl;
  const activeAttribution =
    tileSource === 'fallback' ? MAP_CONFIG.fallbackAttribution : MAP_CONFIG.osmAttribution;

  return (
    <div className="aanchal-map-container" role="region" aria-label="Interactive Healthcare Facility Map">
      {tileSource === 'fallback' && (
        <div className="aanchal-map-tile-alert" role="status">
          <span>
            Primary OpenStreetMap tiles could not be reached; switched to OpenStreetMap-compatible backup basemap.
          </span>
        </div>
      )}
      {tileSource === 'failed' && (
        <div className="aanchal-map-tile-alert" role="status">
          <span>
            Map background tiles could not load. Facility pins, GPS, and distances remain usable; check network connectivity.
          </span>
          <button
            type="button"
            className="aanchal-link-btn"
            onClick={() => {
              setTileSource('primary');
              setTileRetryKey((k) => k + 1);
            }}
          >
            Retry Map Tiles
          </button>
        </div>
      )}
      <MapContainer
        center={[safeCenter.lat, safeCenter.lng]}
        zoom={MAP_CONFIG.defaultZoom}
        scrollWheelZoom={true}
        className="aanchal-leaflet-map"
      >
        {/* OSM Tile Usage Policy: standard zoom cap, no retina multiplier bursts, bounded fallback & full attribution */}
        {tileSource !== 'failed' && (
          <TileLayer
            key={`${tileSource}-${tileRetryKey}`}
            url={activeTileUrl}
            attribution={activeAttribution}
            maxZoom={18}
            detectRetina={false}
            keepBuffer={2}
            eventHandlers={{
              tileerror: handleTileError,
            }}
          />
        )}

        <MapViewportController
          center={safeCenter}
          recenterTrigger={recenterTrigger}
          routeGeometry={activeRoute?.geometry}
        />

        {userLocation && isValidCoordinates(userLocation) && (
          <Marker position={[userLocation.lat, userLocation.lng]} icon={USER_POSITION_ICON}>
            <Popup>
              <strong>Your Selected / Current Location</strong>
            </Popup>
          </Marker>
        )}

        {validFacilities.map((facility) => (
          <FacilityMarker
            key={facility.id}
            facility={facility}
            isSelected={facility.id === selectedFacilityId}
            onSelect={onSelectFacility}
            onGetDirections={onGetDirections}
            onBookFacility={onBookFacility}
          />
        ))}

        {activeRoute && activeRoute.geometry.length >= 2 && (
          <Polyline
            positions={activeRoute.geometry}
            pathOptions={{ color: '#00514D', weight: 5, opacity: 0.88 }}
          />
        )}
      </MapContainer>
    </div>
  );
}
