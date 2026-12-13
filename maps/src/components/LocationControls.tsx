/** Privacy-safe current location bar, GPS trigger, manual location selector & recenter. */

import { useState, type FormEvent } from 'react';
import { MANUAL_PRESET_LOCATIONS } from '../config/mapConfig';
import type { Coordinates, UserLocationState } from '../types/maps';
import { formatCoarseLocation } from '../utils/haversine';

export interface LocationControlsProps {
  location: UserLocationState;
  onUseGps: () => void;
  onSelectManual: (coords: Coordinates, label: string) => boolean;
  onRecenter: () => void;
}

export function LocationControls({
  location,
  onUseGps,
  onSelectManual,
  onRecenter,
}: LocationControlsProps) {
  const [showCustomCoords, setShowCustomCoords] = useState(false);
  const [latInput, setLatInput] = useState(String(location.coords.lat));
  const [lngInput, setLngInput] = useState(String(location.coords.lng));

  const handlePresetChange = (id: string) => {
    const found = MANUAL_PRESET_LOCATIONS.find((p) => p.id === id);
    if (found) {
      onSelectManual(found.coords, found.label);
      setLatInput(String(found.coords.lat));
      setLngInput(String(found.coords.lng));
    }
  };

  const handleCustomSubmit = (e: FormEvent) => {
    e.preventDefault();
    const lat = Number(latInput);
    const lng = Number(lngInput);
    const ok = onSelectManual({ lat, lng }, 'Custom Manual Coordinates');
    if (ok) {
      setShowCustomCoords(false);
    }
  };

  return (
    <section className="aanchal-location-bar" aria-label="Location controls">
      <div className="aanchal-location-bar__row">
        <div className="aanchal-location-bar__info">
          <strong>Origin:</strong> {location.label}{' '}
          <span className="aanchal-mono-badge" title="Approximate area only for privacy">
            {formatCoarseLocation(location.coords)}
          </span>
        </div>

        <div className="aanchal-header__actions">
          <button
            type="button"
            className="aanchal-btn aanchal-btn--primary"
            onClick={onUseGps}
            disabled={location.isLocating}
          >
            {location.isLocating ? 'Locating GPS...' : 'Use My GPS'}
          </button>

          <button
            type="button"
            className="aanchal-btn aanchal-btn--secondary"
            onClick={onRecenter}
          >
            Recenter
          </button>

          <button
            type="button"
            className="aanchal-chip"
            aria-expanded={showCustomCoords}
            onClick={() => setShowCustomCoords((v) => !v)}
          >
            Manual Coords
          </button>
        </div>
      </div>

      <div className="aanchal-location-bar__presets">
        <label htmlFor="manual-village-select" className="aanchal-label-inline">
          Or choose village / catchment:
        </label>
        <select
          id="manual-village-select"
          className="aanchal-select aanchal-select--compact"
          value={
            MANUAL_PRESET_LOCATIONS.find((p) => p.label === location.label)?.id ?? ''
          }
          onChange={(e) => handlePresetChange(e.target.value)}
        >
          <option value="" disabled>
            Select manual area...
          </option>
          {MANUAL_PRESET_LOCATIONS.map((preset) => (
            <option key={preset.id} value={preset.id}>
              {preset.label}
            </option>
          ))}
        </select>
      </div>

      {showCustomCoords && (
        <form onSubmit={handleCustomSubmit} className="aanchal-custom-coords">
          <label className="sr-only" htmlFor="manual-lat">
            Latitude
          </label>
          <input
            id="manual-lat"
            type="number"
            step="any"
            className="aanchal-input"
            value={latInput}
            onChange={(e) => setLatInput(e.target.value)}
            placeholder="Latitude (-90 to 90)"
          />
          <label className="sr-only" htmlFor="manual-lng">
            Longitude
          </label>
          <input
            id="manual-lng"
            type="number"
            step="any"
            className="aanchal-input"
            value={lngInput}
            onChange={(e) => setLngInput(e.target.value)}
            placeholder="Longitude (-180 to 180)"
          />
          <button type="submit" className="aanchal-btn aanchal-btn--primary">
            Apply
          </button>
        </form>
      )}

      {location.error && (
        <div className="aanchal-banner aanchal-banner--warn" role="alert">
          <span>{location.error}</span>
        </div>
      )}
    </section>
  );
}
