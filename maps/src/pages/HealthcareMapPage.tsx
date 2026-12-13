/** Full responsive Healthcare Map page with ward-bed details, booking modal, SOS, offline cache & OSRM routing. */

import { useEffect, useState } from 'react';
import { BookingModal } from '../components/BookingModal';
import { FacilityDetailsDrawer } from '../components/FacilityDetailsDrawer';
import { FacilityList } from '../components/FacilityList';
import { HealthcareMap } from '../components/HealthcareMap';
import { LocationControls } from '../components/LocationControls';
import { RoutePanel } from '../components/RoutePanel';
import { SearchAndFilters } from '../components/SearchAndFilters';
import { SosModal } from '../components/SosModal';
import { StatusBanners } from '../components/StatusBanners';
import { useFacilities } from '../hooks/useFacilities';
import { useGeolocation } from '../hooks/useGeolocation';
import { useOsrmRoute } from '../hooks/useOsrmRoute';
import { readOfflineBookingQueue, syncQueuedBookings } from '../services/bookingsApi';
import type {
  BookingResult,
  HealthcareFacility,
  HealthcareMapPageProps,
  SosResult,
} from '../types/maps';

export function HealthcareMapPage({
  authToken = null,
  motherId = null,
  initialOrigin,
  onSelectFacility,
  onSelectForBooking,
  onBookingCreated,
  onTriggerSos,
}: HealthcareMapPageProps = {}) {
  const [selectedFacility, setSelectedFacility] = useState<HealthcareFacility | null>(null);
  const [detailsFacility, setDetailsFacility] = useState<HealthcareFacility | null>(null);
  const [bookingFacility, setBookingFacility] = useState<HealthcareFacility | null>(null);
  const [sosModalOpen, setSosModalOpen] = useState<boolean>(false);
  const [recenterTrigger, setRecenterTrigger] = useState<number>(0);
  const [actionBanner, setActionBanner] = useState<string | null>(null);
  const [queuedBookingCount, setQueuedBookingCount] = useState<number>(() =>
    readOfflineBookingQueue().length
  );
  const [isSyncingQueue, setIsSyncingQueue] = useState<boolean>(false);

  const { location, requestCurrentLocation, setManualLocation } = useGeolocation(initialOrigin);
  const {
    facilities,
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
    reload,
  } = useFacilities({ origin: location.coords });

  const { route, isRouting, routeError, requestRoute, clearRoute } = useOsrmRoute();

  useEffect(() => {
    setQueuedBookingCount(readOfflineBookingQueue().length);
  }, [isOffline]);

  const mapCenter =
    selectedFacility && !route
      ? { lat: selectedFacility.latitude, lng: selectedFacility.longitude }
      : location.coords;

  const nearestEmergencyFacility =
    facilities.find((f) => f.isEmergencyCapable) ?? selectedFacility ?? facilities[0] ?? null;

  const handleSelectFacility = (facility: HealthcareFacility) => {
    setSelectedFacility(facility);
    setDetailsFacility(facility);
    setRecenterTrigger((n) => n + 1);
    onSelectFacility?.(facility);
  };

  const handleGetDirections = (facility: HealthcareFacility) => {
    setSelectedFacility(facility);
    setDetailsFacility(facility);
    void requestRoute(location.coords, facility);
  };

  const handleOpenBooking = (facility: HealthcareFacility) => {
    setSelectedFacility(facility);
    if (onSelectForBooking) {
      onSelectForBooking(facility);
      return;
    }
    setBookingFacility(facility);
  };

  const handleRecenter = () => {
    setSelectedFacility(null);
    setRecenterTrigger((n) => n + 1);
  };

  const handleBookingConfirmed = (booking: BookingResult) => {
    setBookingFacility(null);
    setActionBanner(
      `Appointment confirmed (${booking.bookingToken}) at ${booking.facilityName || 'facility'} for ${booking.timeSlotLabel}.`
    );
    onBookingCreated?.(booking);
  };

  const handleBookingQueued = () => {
    setBookingFacility(null);
    const nextCount = readOfflineBookingQueue().length;
    setQueuedBookingCount(nextCount);
    setActionBanner(
      `Offline booking saved to sync queue (${nextCount} pending). It will synchronize once internet returns.`
    );
  };

  const handleSyncQueuedBookings = async () => {
    if (!authToken || isSyncingQueue) return;
    setIsSyncingQueue(true);
    try {
      const res = await syncQueuedBookings(authToken);
      setQueuedBookingCount(readOfflineBookingQueue().length);
      setActionBanner(
        `Offline bookings synchronized: ${res.applied} applied, ${res.duplicates} duplicate, ${res.rejected} rejected.`
      );
    } catch (err) {
      setActionBanner((err as Error)?.message || 'Unable to sync queued offline bookings.');
    } finally {
      setIsSyncingQueue(false);
    }
  };

  const handleSosTriggered = (sos: SosResult) => {
    setSosModalOpen(false);
    setActionBanner(
      `Emergency SOS logged (${sos.status}) targeting ${sos.facilityName || 'nearest facility'}. ${sos.statusDisclaimer}`
    );
  };

  return (
    <div className="aanchal-page">
      <header className="aanchal-header">
        <div>
          <h1 className="aanchal-header__title">Aanchal Healthcare Facility Locator</h1>
          <p className="aanchal-header__subtitle">
            Government Hospitals, PHCs, CHCs, Private Hospitals &amp; 108 Emergency Units
          </p>
        </div>
        <div className="aanchal-header__actions">
          <span className="aanchal-count-pill">
            {isOffline ? 'Offline (Cached)' : dataSource === 'backend' ? 'Live Directory' : 'Sample / Cache'}
          </span>
          <button
            type="button"
            className="aanchal-btn aanchal-btn--danger"
            onClick={() => setSosModalOpen(true)}
          >
            Emergency SOS
          </button>
        </div>
      </header>

      <LocationControls
        location={location}
        onUseGps={() => {
          requestCurrentLocation();
          clearRoute();
          setRecenterTrigger((n) => n + 1);
        }}
        onSelectManual={(coords, label) => {
          const ok = setManualLocation(coords, label);
          if (ok) {
            clearRoute();
            setRecenterTrigger((n) => n + 1);
          }
          return ok;
        }}
        onRecenter={handleRecenter}
      />

      <StatusBanners
        dataSource={dataSource}
        warning={warning}
        error={error}
        isOffline={isOffline}
        isStaleCache={isStaleCache}
        fetchedAt={fetchedAt}
        onRetry={() => void reload()}
      />

      {actionBanner && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>{actionBanner}</span>
          <button type="button" className="aanchal-link-btn" onClick={() => setActionBanner(null)}>
            Dismiss
          </button>
        </div>
      )}

      {queuedBookingCount > 0 && !isOffline && (
        <div className="aanchal-banner aanchal-banner--warn" role="status">
          <span>{queuedBookingCount} offline appointment booking(s) ready to sync.</span>
          {authToken && (
            <button
              type="button"
              className="aanchal-link-btn"
              disabled={isSyncingQueue}
              onClick={() => void handleSyncQueuedBookings()}
            >
              {isSyncingQueue ? 'Syncing...' : 'Sync Now'}
            </button>
          )}
        </div>
      )}

      <SearchAndFilters
        searchQuery={searchQuery}
        onSearchChange={setSearchQuery}
        selectedType={selectedType}
        onTypeChange={setSelectedType}
        onlyAvailableBeds={onlyAvailableBeds}
        onOnlyAvailableBedsChange={setOnlyAvailableBeds}
        totalResults={facilities.length}
      />

      <RoutePanel
        selectedFacility={selectedFacility}
        route={route}
        isRouting={isRouting}
        routeError={routeError}
        onClearRoute={clearRoute}
        onRetryRoute={handleGetDirections}
      />

      <FacilityDetailsDrawer
        facility={detailsFacility}
        origin={location.coords}
        isOffline={isOffline}
        onClose={() => setDetailsFacility(null)}
        onGetDirections={handleGetDirections}
        onBookAppointment={handleOpenBooking}
      />

      <main className="aanchal-workspace">
        <div className="aanchal-workspace__map">
          <HealthcareMap
            center={mapCenter}
            userLocation={location.coords}
            facilities={facilities}
            selectedFacilityId={selectedFacility?.id ?? null}
            activeRoute={route}
            recenterTrigger={recenterTrigger}
            onSelectFacility={handleSelectFacility}
            onGetDirections={handleGetDirections}
            onBookFacility={handleOpenBooking}
          />
        </div>

        <aside className="aanchal-workspace__sidebar">
          <FacilityList
            facilities={facilities}
            selectedFacilityId={selectedFacility?.id ?? null}
            isLoading={isLoading}
            onSelectFacility={handleSelectFacility}
            onGetDirections={handleGetDirections}
            onBookFacility={handleOpenBooking}
          />
        </aside>
      </main>

      <BookingModal
        facility={bookingFacility}
        authToken={authToken}
        defaultMotherId={motherId}
        isOffline={isOffline}
        onClose={() => setBookingFacility(null)}
        onBookingConfirmed={handleBookingConfirmed}
        onBookingQueued={handleBookingQueued}
      />

      <SosModal
        isOpen={sosModalOpen}
        coords={location.coords}
        nearestFacility={nearestEmergencyFacility}
        authToken={authToken}
        motherId={motherId}
        isOffline={isOffline}
        onClose={() => setSosModalOpen(false)}
        onSosTriggered={handleSosTriggered}
        onDelegateSos={onTriggerSos}
      />
    </div>
  );
}
