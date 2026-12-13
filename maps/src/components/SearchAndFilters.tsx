/** Search input, facility type filter chips, and bed availability filter. */

import { FACILITY_TYPE_META } from '../config/mapConfig';
import type { FacilityType } from '../types/maps';

export interface SearchAndFiltersProps {
  searchQuery: string;
  onSearchChange: (q: string) => void;
  selectedType: FacilityType | 'ALL';
  onTypeChange: (t: FacilityType | 'ALL') => void;
  onlyAvailableBeds: boolean;
  onOnlyAvailableBedsChange: (val: boolean) => void;
  totalResults: number;
}

const FILTER_TYPES: Array<FacilityType | 'ALL'> = [
  'ALL',
  'GOV_HOSPITAL',
  'PHC',
  'CHC',
  'PRIVATE_HOSPITAL',
  'EMERGENCY',
];

export function SearchAndFilters({
  searchQuery,
  onSearchChange,
  selectedType,
  onTypeChange,
  onlyAvailableBeds,
  onOnlyAvailableBedsChange,
  totalResults,
}: SearchAndFiltersProps) {
  return (
    <section className="aanchal-filters" aria-label="Search and filter healthcare facilities">
      <div className="aanchal-search-row">
        <label htmlFor="facility-search" className="sr-only">
          Search hospitals, PHCs, or services
        </label>
        <input
          id="facility-search"
          type="search"
          className="aanchal-input"
          value={searchQuery}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Search hospital name, village, or service (e.g. NICU, ANC)..."
        />
        <span className="aanchal-count-pill" aria-live="polite">
          {totalResults} found
        </span>
      </div>

      <div className="aanchal-chip-row" role="group" aria-label="Facility type filters">
        {FILTER_TYPES.map((typeKey) => {
          const active = selectedType === typeKey;
          const label =
            typeKey === 'ALL'
              ? 'All Facilities'
              : `${FACILITY_TYPE_META[typeKey].shortCode} · ${FACILITY_TYPE_META[typeKey].label}`;
          return (
            <button
              key={typeKey}
              type="button"
              className={`aanchal-chip ${active ? 'aanchal-chip--active' : ''}`}
              aria-pressed={active}
              onClick={() => onTypeChange(typeKey)}
            >
              {label}
            </button>
          );
        })}

        <label className="aanchal-checkbox-pill">
          <input
            type="checkbox"
            checked={onlyAvailableBeds}
            onChange={(e) => onOnlyAvailableBedsChange(e.target.checked)}
          />
          <span>Available Beds Only</span>
        </label>
      </div>
    </section>
  );
}
