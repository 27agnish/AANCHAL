/** Hospital Details & Live Ward-Level Bed Availability Panel (/api/hospitals/{id}, /api/beds/{id}). */

import { useEffect, useState } from 'react';
import { FACILITY_TYPE_META } from '../config/mapConfig';
import { fetchHospitalDetails } from '../services/hospitalBedsApi';
import type {
  Coordinates,
  HealthcareFacility,
  HospitalBedInfo,
  HospitalDetails,
} from '../types/maps';

export interface FacilityDetailsDrawerProps {
  facility: HealthcareFacility | null;
  origin: Coordinates;
  isOffline: boolean;
  onClose: () => void;
  onGetDirections: (facility: HealthcareFacility) => void;
  onBookAppointment: (facility: HealthcareFacility) => void;
}

export function FacilityDetailsDrawer({
  facility,
  origin,
  isOffline,
  onClose,
  onGetDirections,
  onBookAppointment,
}: FacilityDetailsDrawerProps) {
  const [hospital, setHospital] = useState<HospitalDetails | null>(null);
  const [beds, setBeds] = useState<HospitalBedInfo[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [bedWarning, setBedWarning] = useState<string | null>(null);

  useEffect(() => {
    if (!facility || !facility.hospitalId) {
      setHospital(null);
      setBeds([]);
      setBedWarning(null);
      setIsLoading(false);
      return;
    }

    const controller = new AbortController();
    setIsLoading(true);
    setBedWarning(null);

    void fetchHospitalDetails(facility.hospitalId, origin, controller.signal)
      .then((res) => {
        if (controller.signal.aborted) return;
        setHospital(res.hospital);
        setBeds(res.beds);
        setBedWarning(res.error);
      })
      .catch((err) => {
        if ((err as Error)?.name !== 'AbortError') {
          setBedWarning('Unable to fetch ward bed capacity right now.');
        }
      })
      .finally(() => {
        if (!controller.signal.aborted) {
          setIsLoading(false);
        }
      });

    return () => controller.abort();
  }, [facility?.id, facility?.hospitalId, origin.lat, origin.lng, isOffline]);

  if (!facility) {
    return null;
  }

  const meta = FACILITY_TYPE_META[facility.facilityType] || FACILITY_TYPE_META.PHC;

  return (
    <section
      className="aanchal-details-drawer"
      aria-label={`Details for ${facility.name}`}
    >
      <div className="aanchal-details-drawer__header">
        <div>
          <div className="aanchal-card__top">
            <span
              className="aanchal-badge"
              style={{ backgroundColor: meta.bgSoft, color: meta.color }}
            >
              {meta.shortCode} · {meta.label}
            </span>
            {typeof facility.distanceKm === 'number' && (
              <span className="aanchal-mono-badge">{facility.distanceKm} km away</span>
            )}
          </div>
          <h2 className="aanchal-details-drawer__title">{facility.name}</h2>
          <p className="aanchal-card__addr">
            {facility.address} · {facility.district}, {facility.state}
          </p>
        </div>

        <button
          type="button"
          className="aanchal-btn aanchal-btn--secondary"
          onClick={onClose}
          aria-label="Close facility details"
        >
          Close
        </button>
      </div>

      <div className="aanchal-card__details">
        <span>
          <strong>Phone:</strong> <a href={`tel:${facility.contactPhone}`}>{facility.contactPhone}</a>
        </span>
        {facility.emergencyPhone && (
          <span>
            <strong>Emergency:</strong>{' '}
            <a href={`tel:${facility.emergencyPhone}`}>{facility.emergencyPhone}</a>
          </span>
        )}
        <span>
          <strong>Doctors On Roster:</strong> {facility.doctorsAvailableCount}
        </span>
        {facility.is24x7 && <span className="aanchal-open-tag">Open 24x7</span>}
      </div>

      {facility.hospitalId && (
        <div className="aanchal-ward-section">
          <h3 className="aanchal-ward-section__title">Live Hospital &amp; Ward Bed Availability</h3>
          {isLoading && (
            <p className="aanchal-route-panel__status" role="status">
              Checking ward bed availability...
            </p>
          )}
          {bedWarning && (
            <div className="aanchal-banner aanchal-banner--warn" role="status">
              <span>{bedWarning}</span>
            </div>
          )}

          {hospital && (
            <div className="aanchal-hospital-stats">
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">Maternity Wards</span>
                <strong className="aanchal-metric-box__val">{hospital.maternityWardCount}</strong>
              </div>
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">NICU Incubators</span>
                <strong className="aanchal-metric-box__val">{hospital.nicuIncubatorCount}</strong>
              </div>
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">Blood Bank Units</span>
                <strong className="aanchal-metric-box__val">{hospital.bloodBankUnits}</strong>
              </div>
              <div className="aanchal-metric-box">
                <span className="aanchal-metric-box__label">Ambulances Ready</span>
                <strong className="aanchal-metric-box__val">{hospital.ambulancesReady}</strong>
              </div>
            </div>
          )}

          {beds.length > 0 && (
            <div className="aanchal-ward-grid" role="list" aria-label="Hospital wards">
              {beds.map((bed) => (
                <div key={bed.id} className="aanchal-ward-item" role="listitem">
                  <div>
                    <strong>{bed.wardName}</strong>
                    <span className="aanchal-ward-type">{bed.bedType}</span>
                  </div>
                  <span className="aanchal-beds-tag">
                    {bed.availableBeds} / {bed.totalBeds} free
                  </span>
                </div>
              ))}
            </div>
          )}

          {hospital && hospital.onDutySpecialists.length > 0 && (
            <div className="aanchal-services-row">
              {hospital.onDutySpecialists.map((doc, idx) => (
                <span key={`${doc.name}-${idx}`} className="aanchal-service-tag">
                  {doc.name}
                  {doc.specialty ? ` (${doc.specialty})` : ''}
                </span>
              ))}
            </div>
          )}
        </div>
      )}

      <div className="aanchal-card__actions">
        <button
          type="button"
          className="aanchal-btn aanchal-btn--secondary"
          onClick={() => onGetDirections(facility)}
        >
          Get Directions
        </button>
        <button
          type="button"
          className="aanchal-btn aanchal-btn--primary"
          onClick={() => onBookAppointment(facility)}
        >
          Book Appointment
        </button>
      </div>
    </section>
  );
}
