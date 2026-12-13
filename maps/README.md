# Aanchal Healthcare Maps (`maps/`)

Independent **React + TypeScript + React-Leaflet + OpenStreetMap + OSRM** geospatial module for locating nearby Government Hospitals, PHCs, CHCs, Private Hospitals, and Emergency 108 units with offline facility caching and estimated road routing.

---

## 1. Setup & Run

Maps source & tests live in `maps/`, while shared Vite/React build & dependencies are hosted in `frontend/`.

```bash
cd frontend
npm install
cp .env.example .env

# Run unified Frontend & Maps dev server (http://127.0.0.1:5174/#/maps)
npm run dev

# Typecheck & production build
npm run typecheck
npm run build
```

---

## 2. Environment Variables (`.env.example`)

| Variable | Default | Description |
|---|---|---|
| `VITE_API_BASE_URL` | `http://127.0.0.1:8020` | Aanchal Backend base URL (`/api/facilities`) |
| `VITE_OSRM_BASE_URL` | `https://router.project-osrm.org` | OSRM driving route service base URL |
| `VITE_OSM_TILE_URL` | `https://tile.openstreetmap.org/{z}/{x}/{y}.png` | OpenStreetMap standard tile server URL |
| `VITE_DEFAULT_LAT` | `26.8467` | Default catchment latitude |
| `VITE_DEFAULT_LNG` | `80.9462` | Default catchment longitude |
| `VITE_FACILITY_CACHE_TTL_MS` | `900000` | Facility cache freshness window (15 min) |

---

## 3. Features Implemented

* **Interactive OpenStreetMap Map (`HealthcareMap.tsx`, `FacilityMarker.tsx`):**
  * Distinct color-coded marker icons for `GOV_HOSPITAL` (`G`), `PHC` (`P`), `CHC` (`C`), `PRIVATE_HOSPITAL` (`H`), and `EMERGENCY` (`E`).
  * Popups show name, facility type, address, clickable contact/emergency phones, services, available beds (when provided), and **Get Directions**.
* **Search, Filters & Distance Sorting (`SearchAndFilters.tsx`, `FacilityList.tsx`, `useFacilities.ts`):**
  * Filter by facility type, available beds only, or search by hospital name, village, district, or service (`NICU`, `ANC`, etc.).
  * Automatically sorts nearest-first via Haversine distance from the user's GPS or manually chosen location.
* **Privacy-Safe Current Location (`useGeolocation.ts`, `LocationControls.tsx`):**
  * Browser Geolocation API with permission-denied, timeout, and unsupported-browser handling.
  * Manual village/area preset dropdown + custom coordinate entry + **Recenter** button.
  * Displays only coarse rounded coordinates (`formatCoarseLocation()`) so exact user GPS coordinates are never publicly exposed.
* **OSRM Routing (`osrmService.ts`, `useOsrmRoute.ts`, `RoutePanel.tsx`):**
  * Draws road polyline on the map, displays estimated distance, estimated travel time, turn-by-turn steps, and **Clear / Retry** controls.
  * Clearly identifies all routes/times as **OSRM estimates, not confirmed ambulance dispatch or navigation**.
* **Offline Support & Tile Policy (`utils/cache.ts`, `facilitiesApi.ts`, `StatusBanners.tsx`):**
  * Caches fetched backend facilities in `localStorage` (`aanchal_maps_facilities_cache_v1`).
  * Shows stale warnings when offline or when TTL expires, falls back to clearly labelled `[DEV SAMPLE]` facilities only if neither backend nor cache is available, and explicitly marks live OSRM routing & live bed counts unavailable offline.
  * Respects OpenStreetMap Tile Usage Policy (`maxZoom={18}`, `detectRetina={false}`, `keepBuffer={2}`, full attribution, no bulk tile scraping).

* **Hospital Ward Beds & Details (`FacilityDetailsDrawer.tsx`, `hospitalBedsApi.ts`):**
  * Fetches `GET /api/hospitals/{hospitalId}` (with `/api/beds/{hospitalId}` fallback) to show maternity wards, NICU incubators, blood bank units, ready ambulances, on-duty specialists, and per-ward `availableBeds / totalBeds`.
* **Appointment Booking & Offline Sync (`BookingModal.tsx`, `bookingsApi.ts`):**
  * Submits live appointments to `POST /api/bookings` with Bearer JWT, surfaces `409 DUPLICATE_BOOKING` slot conflicts, and queues bookings to `localStorage` (`aanchal_maps_offline_bookings_v1`) when offline for batch replay via `POST /api/sync/batch`.
* **Consented Emergency SOS (`SosModal.tsx`, `bookingsApi.ts`):**
  * Requires explicit coordinate-sharing consent before calling `POST /api/sos` (or host `onTriggerSos` callback), shows direct `tel:108` dialing, and preserves the non-ambulance-dispatch confirmation disclaimer.

---

## 4. Expected Backend API Contracts (`:8020`)

```json
{
  "success": true,
  "data": {
    "facilities": [
      {
        "id": "fac-rampur-phc",
        "name": "Rampur Primary Health Centre (PHC)",
        "facilityType": "PHC",
        "address": "PHC Road, Rampur, Sadar Block, Lucknow",
        "villageOrCity": "Rampur",
        "district": "Lucknow",
        "state": "Uttar Pradesh",
        "latitude": 26.8612,
        "longitude": 80.9714,
        "contactPhone": "+91-522-2401101",
        "emergencyPhone": "108",
        "services": ["ANC Checkup", "Normal Delivery", "UIP Immunization"],
        "doctorsAvailableCount": 2,
        "is24x7": true,
        "isEmergencyCapable": true,
        "isActive": true,
        "distanceKm": 2.97,
        "totalAvailableBeds": 14,
        "hospitalId": "hosp-rampur-phc"
      }
    ]
  }
}
```

---

## 5. Embedding Into the Unified Frontend App

`frontend/` already imports `HealthcareMapPage` (and shared hooks/components/services) via the `@maps/*` Vite/TypeScript alias (`frontend/src/pages/BookingAndMapsPage.tsx` & `frontend/src/pages/MotherDashboardPage.tsx`):

```tsx
import { HealthcareMapPage } from '@maps/pages/HealthcareMapPage';

export function BookingMapRoute({ token, motherId }: { token: string; motherId: string }) {
  return (
    <HealthcareMapPage
      authToken={token}
      motherId={motherId}
      initialOrigin={{ lat: 26.8467, lng: 80.9462 }}
      onBookingCreated={(booking) => console.log('Confirmed:', booking.bookingToken)}
    />
  );
}
```

---

## 6. Running Tests & Limitations

```bash
cd frontend
npm run maps:test
```

* **Limitations:**
  * Public OSRM (`router.project-osrm.org`) is a demo server subject to rate limits; deploy a private OSRM instance for production traffic.
  * Public OSM tiles require internet connectivity; offline usage displays cached facility lists and markers without guaranteed map tile rendering outside browser cache.
