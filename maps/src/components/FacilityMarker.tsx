/** Custom Leaflet DivIcon marker and rich popup for each healthcare facility type. */

import L from 'leaflet';
import { Marker, Popup } from 'react-leaflet';
import { FACILITY_TYPE_META } from '../config/mapConfig';
import type { FacilityType, HealthcareFacility } from '../types/maps';

export interface FacilityMarkerProps {
  facility: HealthcareFacility;
  isSelected: boolean;
  onSelect: (facility: HealthcareFacility) => void;
  onGetDirections: (facility: HealthcareFacility) => void;
  onBookFacility?: (facility: HealthcareFacility) => void;
}

export function createFacilityDivIcon(type: FacilityType, isSelected: boolean): L.DivIcon {
  const meta = FACILITY_TYPE_META[type] || FACILITY_TYPE_META.PHC;
  const size = isSelected ? 38 : 32;
  const ring = isSelected ? 'box-shadow: 0 0 0 4px rgba(0,81,77,0.28); transform: scale(1.06);' : '';

  return L.divIcon({
    className: 'aanchal-facility-marker',
    html: `<div style="
      width:${size}px;
      height:${size}px;
      border-radius:9999px;
      background:${meta.color};
      color:#ffffff;
      border:2.5px solid #ffffff;
      display:flex;
      align-items:center;
      justify-content:center;
      font-weight:700;
      font-size:13px;
      font-family:system-ui,sans-serif;
      box-shadow:0 3px 8px rgba(15,23,42,0.3);
      ${ring}
    " title="${meta.label}">${meta.shortCode}</div>`,
    iconSize: [size, size],
    iconAnchor: [size / 2, size / 2],
    popupAnchor: [0, -size / 2],
  });
}

export function FacilityMarker({
  facility,
  isSelected,
  onSelect,
  onGetDirections,
  onBookFacility,
}: FacilityMarkerProps) {
  const meta = FACILITY_TYPE_META[facility.facilityType] || FACILITY_TYPE_META.PHC;
  const icon = createFacilityDivIcon(facility.facilityType, isSelected);

  return (
    <Marker
      position={[facility.latitude, facility.longitude]}
      icon={icon}
      eventHandlers={{
        click: () => onSelect(facility),
      }}
    >
      <Popup maxWidth={300}>
        <div className="aanchal-popup">
          <div className="aanchal-popup__header">
            <span
              className="aanchal-badge"
              style={{ backgroundColor: meta.bgSoft, color: meta.color }}
            >
              {meta.label}
            </span>
            {typeof facility.distanceKm === 'number' && (
              <span className="aanchal-mono-badge">{facility.distanceKm} km</span>
            )}
          </div>

          <h3 className="aanchal-popup__title">{facility.name}</h3>
          <p className="aanchal-popup__addr">{facility.address}</p>

          <div className="aanchal-popup__meta">
            <div>
              <strong>Contact:</strong>{' '}
              <a href={`tel:${facility.contactPhone}`}>{facility.contactPhone}</a>
            </div>
            {facility.emergencyPhone && (
              <div>
                <strong>Emergency:</strong>{' '}
                <a href={`tel:${facility.emergencyPhone}`}>{facility.emergencyPhone}</a>
              </div>
            )}
            {typeof facility.totalAvailableBeds === 'number' && (
              <div>
                <strong>Available Beds:</strong> {facility.totalAvailableBeds}
              </div>
            )}
            {facility.services.length > 0 && (
              <div>
                <strong>Services:</strong> {facility.services.join(', ')}
              </div>
            )}
          </div>

          <div className="aanchal-popup__actions">
            <button
              type="button"
              className="aanchal-btn aanchal-btn--primary aanchal-btn--block"
              onClick={() => onGetDirections(facility)}
            >
              Get Directions (Estimated Route)
            </button>
            {onBookFacility && (
              <button
                type="button"
                className="aanchal-btn aanchal-btn--secondary aanchal-btn--block"
                onClick={() => onBookFacility(facility)}
              >
                Book Appointment
              </button>
            )}
          </div>
        </div>
      </Popup>
    </Marker>
  );
}
