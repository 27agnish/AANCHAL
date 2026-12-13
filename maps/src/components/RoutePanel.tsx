/** OSRM route information panel with estimated distance, travel time, and disclaimer. */

import { formatDistance, formatDuration } from '../services/osrmService';
import type { HealthcareFacility, OsrmRouteInfo } from '../types/maps';

export interface RoutePanelProps {
  selectedFacility: HealthcareFacility | null;
  route: OsrmRouteInfo | null;
  isRouting: boolean;
  routeError: string | null;
  onClearRoute: () => void;
  onRetryRoute: (facility: HealthcareFacility) => void;
}

export function RoutePanel({
  selectedFacility,
  route,
  isRouting,
  routeError,
  onClearRoute,
  onRetryRoute,
}: RoutePanelProps) {
  if (!isRouting && !route && !routeError) {
    return null;
  }

  return (
    <section className="aanchal-route-panel" aria-label="Route directions panel">
      <div className="aanchal-card__top">
        <h2 className="aanchal-card__title">
          {route ? `Route to ${route.facilityName}` : `Directions to ${selectedFacility?.name || 'Facility'}`}
        </h2>
        <button type="button" className="aanchal-chip" onClick={onClearRoute}>
          Clear Route
        </button>
      </div>

      {isRouting && (
        <p className="aanchal-route-panel__status" role="status">
          Calculating estimated road route via OSRM...
        </p>
      )}

      {routeError && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <div>
            <strong>Routing unavailable:</strong> {routeError}
            {typeof selectedFacility?.distanceKm === 'number' && (
              <span> (Straight-line distance: ~{selectedFacility.distanceKm} km)</span>
            )}
          </div>
          {selectedFacility && (
            <button
              type="button"
              className="aanchal-link-btn"
              onClick={() => onRetryRoute(selectedFacility)}
            >
              Retry Route
            </button>
          )}
        </div>
      )}

      {route && (
        <>
          <div className="aanchal-route-metrics">
            <div className="aanchal-metric-box">
              <span className="aanchal-metric-box__label">Estimated Distance</span>
              <strong className="aanchal-metric-box__val">
                {formatDistance(route.distanceMeters)}
              </strong>
            </div>
            <div className="aanchal-metric-box">
              <span className="aanchal-metric-box__label">Estimated Travel Time</span>
              <strong className="aanchal-metric-box__val">
                {formatDuration(route.durationSeconds)}
              </strong>
            </div>
          </div>

          <p className="aanchal-route-disclaimer">
            Estimated road travel time via OSRM for guidance only — not confirmed ambulance
            dispatch or emergency navigation. Call <strong>108</strong> in emergencies.
          </p>

          {route.steps.length > 0 && (
            <ol className="aanchal-route-steps">
              {route.steps.map((step, idx) => (
                <li key={`${idx}-${step.instruction}`}>
                  <span>{step.instruction}</span>{' '}
                  <span className="aanchal-mono-badge">({formatDistance(step.distanceMeters)})</span>
                </li>
              ))}
            </ol>
          )}
        </>
      )}
    </section>
  );
}
