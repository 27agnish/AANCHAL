/** Configuration, OpenStreetMap tile policy metadata, marker styles, and dev sample fallback. */

import type { Coordinates, FacilityType, HealthcareFacility } from '../types/maps';

const env = ((typeof import.meta !== 'undefined' && import.meta.env) || {}) as Record<
  string,
  unknown
>;

const defaultApiBaseUrl = import.meta.env?.PROD ? '' : 'http://127.0.0.1:8020';
const configuredApiBaseUrl =
  typeof env.VITE_API_BASE_URL === 'string' && env.VITE_API_BASE_URL.trim()
    ? env.VITE_API_BASE_URL
    : defaultApiBaseUrl;

export const MAP_CONFIG = {
  apiBaseUrl: String(configuredApiBaseUrl).replace(/\/+$/, ''),
  osrmBaseUrl: String(env.VITE_OSRM_BASE_URL || 'https://router.project-osrm.org').replace(/\/+$/, ''),
  // Standard OSM tile URL with explicit attribution & conservative zoom/retry behavior per OSM Tile Usage Policy
  osmTileUrl: String(env.VITE_OSM_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'),
  osmAttribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors',
  // OSM-derived CDN backup basemap used only if primary tile.openstreetmap.org fails (e.g. network block)
  fallbackTileUrl: String(
    env.VITE_FALLBACK_TILE_URL ??
      'https://{s}.basemaps.cartocdn.com/rastertiles/voyager/{z}/{x}/{y}{r}.png'
  ).trim(),
  fallbackAttribution:
    '&copy; <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noopener noreferrer">OpenStreetMap</a> contributors &copy; <a href="https://carto.com/attributions" target="_blank" rel="noopener noreferrer">CARTO</a>',
  defaultCenter: {
    lat: Number(env.VITE_DEFAULT_LAT) || 26.8467,
    lng: Number(env.VITE_DEFAULT_LNG) || 80.9462,
  } satisfies Coordinates,
  defaultZoom: 12,
  cacheTtlMs: Number(env.VITE_FACILITY_CACHE_TTL_MS) || 15 * 60 * 1000,
  requestTimeoutMs: 8000,
};

export interface FacilityTypeStyle {
  type: FacilityType;
  label: string;
  shortCode: string;
  color: string;
  bgSoft: string;
  borderColor: string;
}

export const FACILITY_TYPE_META: Record<FacilityType, FacilityTypeStyle> = {
  GOV_HOSPITAL: {
    type: 'GOV_HOSPITAL',
    label: 'Government Hospital',
    shortCode: 'G',
    color: '#00514D',
    bgSoft: '#E8F3F1',
    borderColor: '#003734',
  },
  PHC: {
    type: 'PHC',
    label: 'Primary Health Centre (PHC)',
    shortCode: 'P',
    color: '#047857',
    bgSoft: '#D1FAE5',
    borderColor: '#064E3B',
  },
  CHC: {
    type: 'CHC',
    label: 'Community Health Centre (CHC)',
    shortCode: 'C',
    color: '#0F766E',
    bgSoft: '#CCFBF1',
    borderColor: '#115E59',
  },
  PRIVATE_HOSPITAL: {
    type: 'PRIVATE_HOSPITAL',
    label: 'Private Hospital',
    shortCode: 'H',
    color: '#2563EB',
    bgSoft: '#DBEAFE',
    borderColor: '#1E40AF',
  },
  EMERGENCY: {
    type: 'EMERGENCY',
    label: 'Emergency / 108 Unit',
    shortCode: 'E',
    color: '#B91C1C',
    bgSoft: '#FEE2E2',
    borderColor: '#7F1D1D',
  },
};

export const MANUAL_PRESET_LOCATIONS: { id: string; label: string; coords: Coordinates }[] = [
  { id: 'rampur', label: 'Rampur Village · Sadar Block', coords: { lat: 26.8467, lng: 80.9462 } },
  { id: 'sitapur', label: 'Sitapur Gram Panchayat', coords: { lat: 26.8912, lng: 80.9104 } },
  { id: 'madhavpur', label: 'Madhavpur Ward 4', coords: { lat: 26.854, lng: 80.9621 } },
];

/**
 * Clearly labelled DEVELOPMENT SAMPLE DATA.
 * Used ONLY when both the live backend API and cached backend data are unavailable.
 */
export const DEV_SAMPLE_FACILITIES: HealthcareFacility[] = [
  {
    id: 'sample-rampur-phc',
    name: '[DEV SAMPLE] Rampur Primary Health Centre (PHC)',
    facilityType: 'PHC',
    address: 'PHC Road, Rampur, Sadar Block, Lucknow',
    villageOrCity: 'Rampur',
    district: 'Lucknow',
    state: 'Uttar Pradesh',
    pincode: '226002',
    latitude: 26.8612,
    longitude: 80.9714,
    contactPhone: '+91-522-2401101',
    emergencyPhone: '108',
    services: ['ANC Checkup', 'Normal Delivery', 'UIP Immunization', 'Hemoglobin Lab'],
    doctorsAvailableCount: 2,
    is24x7: true,
    isEmergencyCapable: true,
    isActive: true,
    totalAvailableBeds: 14,
    hospitalId: 'hosp-rampur-phc',
  },
  {
    id: 'sample-sitapur-chc',
    name: '[DEV SAMPLE] Sitapur Community Health Centre (CHC)',
    facilityType: 'CHC',
    address: 'Main Highway, Sitapur Gram Panchayat, Lucknow',
    villageOrCity: 'Sitapur',
    district: 'Lucknow',
    state: 'Uttar Pradesh',
    pincode: '226004',
    latitude: 26.8912,
    longitude: 80.9104,
    contactPhone: '+91-522-2402202',
    emergencyPhone: '108',
    services: ['ANC Checkup', 'Pediatrics', 'Emergency OB Stabilization', 'Ultrasound'],
    doctorsAvailableCount: 4,
    is24x7: true,
    isEmergencyCapable: true,
    isActive: true,
    totalAvailableBeds: null,
    hospitalId: null,
  },
  {
    id: 'sample-sadar-gov',
    name: '[DEV SAMPLE] District Women & Child Govt Hospital Sadar',
    facilityType: 'GOV_HOSPITAL',
    address: 'Civil Lines, Sadar, Lucknow',
    villageOrCity: 'Sadar',
    district: 'Lucknow',
    state: 'Uttar Pradesh',
    pincode: '226001',
    latitude: 26.824,
    longitude: 80.989,
    contactPhone: '+91-522-2403303',
    emergencyPhone: '108',
    services: ['24x7 OB-GYN', 'C-Section OT', 'NICU', 'Blood Bank'],
    doctorsAvailableCount: 9,
    is24x7: true,
    isEmergencyCapable: true,
    isActive: true,
    totalAvailableBeds: 12,
    hospitalId: 'hosp-sadar-gov',
  },
  {
    id: 'sample-avadh-private',
    name: '[DEV SAMPLE] Avadh Maternity & Neonatal Hospital',
    facilityType: 'PRIVATE_HOSPITAL',
    address: 'Station Road, Sadar, Lucknow',
    villageOrCity: 'Sadar',
    district: 'Lucknow',
    state: 'Uttar Pradesh',
    pincode: '226001',
    latitude: 26.839,
    longitude: 80.931,
    contactPhone: '+91-522-4015500',
    emergencyPhone: '+91-522-4015599',
    services: ['OB-GYN', 'NICU', 'Doppler Scan', 'Emergency Delivery'],
    doctorsAvailableCount: 5,
    is24x7: true,
    isEmergencyCapable: true,
    isActive: true,
    totalAvailableBeds: null,
    hospitalId: null,
  },
  {
    id: 'sample-108-emergency',
    name: '[DEV SAMPLE] Sadar 108 Maternal Emergency Unit',
    facilityType: 'EMERGENCY',
    address: 'Ring Road Sector 4, Madhavpur, Lucknow',
    villageOrCity: 'Madhavpur',
    district: 'Lucknow',
    state: 'Uttar Pradesh',
    pincode: '226003',
    latitude: 26.854,
    longitude: 80.9621,
    contactPhone: '108',
    emergencyPhone: '102',
    services: ['108 Ambulance Hub', 'Emergency Obstetric Stabilization'],
    doctorsAvailableCount: 2,
    is24x7: true,
    isEmergencyCapable: true,
    isActive: true,
    totalAvailableBeds: null,
    hospitalId: null,
  },
];
