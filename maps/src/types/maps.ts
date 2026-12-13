/** TypeScript domain types for Aanchal Maps module. */

export type FacilityType =
  | 'GOV_HOSPITAL'
  | 'PHC'
  | 'CHC'
  | 'PRIVATE_HOSPITAL'
  | 'EMERGENCY';

export interface Coordinates {
  lat: number;
  lng: number;
}

export interface HealthcareFacility {
  id: string;
  name: string;
  facilityType: FacilityType;
  address: string;
  villageOrCity: string;
  district: string;
  state: string;
  pincode?: string | null;
  latitude: number;
  longitude: number;
  contactPhone: string;
  emergencyPhone?: string | null;
  services: string[];
  doctorsAvailableCount: number;
  is24x7: boolean;
  isEmergencyCapable: boolean;
  isActive: boolean;
  distanceKm?: number | null;
  totalAvailableBeds?: number | null;
  hospitalId?: string | null;
}

export type FacilityDataSource = 'backend' | 'cache' | 'dev-sample';

export interface RouteStep {
  instruction: string;
  distanceMeters: number;
  durationSeconds: number;
}

export interface OsrmRouteInfo {
  facilityId: string;
  facilityName: string;
  distanceMeters: number;
  durationSeconds: number;
  geometry: [number, number][]; // [lat, lng] pairs for Leaflet Polyline
  steps: RouteStep[];
  fetchedAt: string;
}

export type LocationSource = 'gps' | 'manual' | 'default';

export interface UserLocationState {
  coords: Coordinates;
  source: LocationSource;
  accuracyMeters: number | null;
  label: string;
  permissionDenied: boolean;
  error: string | null;
  isLocating: boolean;
}

export interface HospitalBedInfo {
  id: string;
  hospitalId: string;
  hospitalName?: string | null;
  facilityId?: string | null;
  wardName: string;
  bedType: string;
  totalBeds: number;
  availableBeds: number;
  occupiedBeds: number;
  updatedAt: string;
}

export interface HospitalSpecialist {
  name: string;
  specialty?: string;
  unit?: string;
}

export interface HospitalDetails {
  id: string;
  facilityId: string;
  hospitalCode: string;
  registrationNumber?: string | null;
  name: string;
  facilityType: FacilityType;
  address: string;
  district: string;
  latitude: number;
  longitude: number;
  contactPhone: string;
  emergencyPhone?: string | null;
  maternityWardCount: number;
  nicuIncubatorCount: number;
  bloodBankUnits: number;
  ambulancesReady: number;
  onDutySpecialists: HospitalSpecialist[];
  beds: HospitalBedInfo[];
  totalAvailableBeds: number;
  distanceKm?: number | null;
}

export interface BookingCreatePayload {
  motherId: string;
  facilityId: string;
  doctorId?: string | null;
  scheduledAt: string;
  timeSlotLabel: string;
  reason: string;
  notes?: string | null;
}

export interface BookingResult {
  id: string;
  bookingToken: string;
  motherId: string;
  motherName?: string | null;
  facilityId: string;
  facilityName?: string | null;
  scheduledAt: string;
  timeSlotLabel: string;
  reason: string;
  status: string;
  notes?: string | null;
  createdAt: string;
}

export interface OfflineQueuedBooking {
  clientMutationId: string;
  entityType: 'booking';
  clientUpdatedAt: string;
  facilityName: string;
  payload: BookingCreatePayload;
}

export interface SosTriggerPayload {
  motherId?: string | null;
  facilityId?: string | null;
  latitude?: number | null;
  longitude?: number | null;
  emergencyType: string;
  symptoms: string[];
  notes?: string | null;
}

export interface SosResult {
  id: string;
  motherId?: string | null;
  facilityId?: string | null;
  facilityName?: string | null;
  emergencyType: string;
  status: string;
  ambulanceDispatched: boolean;
  dispatchReference?: string | null;
  statusDisclaimer: string;
  createdAt: string;
}

export interface HealthcareMapPageProps {
  authToken?: string | null;
  motherId?: string | null;
  initialOrigin?: Coordinates;
  onSelectFacility?: (facility: HealthcareFacility) => void;
  onSelectForBooking?: (facility: HealthcareFacility) => void;
  onBookingCreated?: (booking: BookingResult) => void;
  onTriggerSos?: (context: { coords: Coordinates; facility: HealthcareFacility | null }) => void;
}
