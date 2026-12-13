/** Distance-sorted list of healthcare facilities with beds, services, and directions CTA. */

import { FACILITY_TYPE_META } from '../config/mapConfig';
import type { HealthcareFacility } from '../types/maps';

export interface FacilityListProps {
  facilities: HealthcareFacility[];
  selectedFacilityId: string | null;
  isLoading: boolean;
  onSelectFacility: (facility: HealthcareFacility) => void;
  onGetDirections: (facility: HealthcareFacility) => void;
  onBookFacility?: (facility: HealthcareFacility) => void;
}

export function FacilityList({
  facilities,
  selectedFacilityId,
  isLoading,
  onSelectFacility,
  onGetDirections,
  onBookFacility,
}: FacilityListProps) {
  if (isLoading && facilities.length === 0) {
    return (
      <div className="aanchal-list" aria-busy="true" aria-label="Loading facilities">
        <div className="aanchal-skeleton" />
        <div className="aanchal-skeleton" />
        <div className="aanchal-skeleton" />
      </div>
    );
  }

  if (facilities.length === 0) {
    return (
      <div className="aanchal-empty-state" role="status">
        <h3>No matching healthcare facilities</h3>
        <p>Try clearing the search query, disabling the bed filter, or selecting All Facilities.</p>
      </div>
    );
  }

  return (
    <div className="aanchal-list" role="list" aria-label="Nearby healthcare facilities">
      {facilities.map((facility) => {
        const meta = FACILITY_TYPE_META[facility.facilityType] || FACILITY_TYPE_META.PHC;
        const isSelected = facility.id === selectedFacilityId;
        return (
          <article
            key={facility.id}
            role="listitem"
            className={`aanchal-card ${isSelected ? 'aanchal-card--selected' : ''}`}
          >
            <div className="aanchal-card__top">
              <span
                className="aanchal-badge"
                style={{ backgroundColor: meta.bgSoft, color: meta.color }}
              >
                {meta.shortCode} · {meta.label}
              </span>
              {typeof facility.distanceKm === 'number' && (
                <span className="aanchal-mono-badge">{facility.distanceKm} km</span>
              )}
            </div>

            <h3 className="aanchal-card__title">{facility.name}</h3>
            <p className="aanchal-card__addr">{facility.address}</p>

            <div className="aanchal-card__details">
              <span>
                <strong>Phone:</strong>{' '}
                <a href={`tel:${facility.contactPhone}`}>{facility.contactPhone}</a>
              </span>
              {typeof facility.totalAvailableBeds === 'number' && (
                <span className="aanchal-beds-tag">
                  Beds Free: {facility.totalAvailableBeds}
                </span>
              )}
              {facility.is24x7 && <span className="aanchal-open-tag">24x7</span>}
            </div>

            {facility.services.length > 0 && (
              <div className="aanchal-services-row">
                {facility.services.slice(0, 4).map((srv) => (
                  <span key={srv} className="aanchal-service-tag">
                    {srv}
                  </span>
                ))}
              </div>
            )}

            <div className="aanchal-card__actions">
              <button
                type="button"
                className="aanchal-btn aanchal-btn--secondary"
                onClick={() => onSelectFacility(facility)}
              >
                Focus on Map
              </button>
              <button
                type="button"
                className="aanchal-btn aanchal-btn--primary"
                onClick={() => onGetDirections(facility)}
              >
                Directions
              </button>
              {onBookFacility && (
                <button
                  type="button"
                  className="aanchal-btn aanchal-btn--secondary"
                  onClick={() => onBookFacility(facility)}
                >
                  Book
                </button>
              )}
            </div>
          </article>
        );
      })}
    </div>
  );
}
