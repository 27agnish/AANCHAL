import { fireEvent, render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { FacilityList } from '../src/components/FacilityList';
import { RoutePanel } from '../src/components/RoutePanel';
import { SearchAndFilters } from '../src/components/SearchAndFilters';
import { StatusBanners } from '../src/components/StatusBanners';
import { DEV_SAMPLE_FACILITIES } from '../src/config/mapConfig';

describe('Maps Phase 9: UI Component Rendering & Interactions', () => {
  it('renders SearchAndFilters and fires search & type chip handlers', () => {
    const onSearchChange = vi.fn();
    const onTypeChange = vi.fn();
    const onOnlyAvailableBedsChange = vi.fn();

    render(
      <SearchAndFilters
        searchQuery=""
        onSearchChange={onSearchChange}
        selectedType="ALL"
        onTypeChange={onTypeChange}
        onlyAvailableBeds={false}
        onOnlyAvailableBedsChange={onOnlyAvailableBedsChange}
        totalResults={5}
      />
    );

    expect(screen.getByText('5 found')).toBeInTheDocument();
    fireEvent.change(screen.getByPlaceholderText(/Search hospital name/i), {
      target: { value: 'Rampur' },
    });
    expect(onSearchChange).toHaveBeenCalledWith('Rampur');

    fireEvent.click(screen.getByRole('button', { name: /Primary Health Centre/i }));
    expect(onTypeChange).toHaveBeenCalledWith('PHC');
  });

  it('renders FacilityList items and empty state', () => {
    const onSelect = vi.fn();
    const onDirections = vi.fn();

    const { rerender } = render(
      <FacilityList
        facilities={[DEV_SAMPLE_FACILITIES[0]]}
        selectedFacilityId={null}
        isLoading={false}
        onSelectFacility={onSelect}
        onGetDirections={onDirections}
      />
    );

    expect(screen.getByText(/Rampur Primary Health Centre/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Directions' }));
    expect(onDirections).toHaveBeenCalledWith(DEV_SAMPLE_FACILITIES[0]);

    rerender(
      <FacilityList
        facilities={[]}
        selectedFacilityId={null}
        isLoading={false}
        onSelectFacility={onSelect}
        onGetDirections={onDirections}
      />
    );
    expect(screen.getByText(/No matching healthcare facilities/i)).toBeInTheDocument();
  });

  it('renders RoutePanel with estimated disclaimer and clear button', () => {
    const onClear = vi.fn();
    render(
      <RoutePanel
        selectedFacility={DEV_SAMPLE_FACILITIES[0]}
        route={{
          facilityId: DEV_SAMPLE_FACILITIES[0].id,
          facilityName: DEV_SAMPLE_FACILITIES[0].name,
          distanceMeters: 4200,
          durationSeconds: 480,
          geometry: [
            [26.8467, 80.9462],
            [26.8612, 80.9714],
          ],
          steps: [],
          fetchedAt: new Date().toISOString(),
        }}
        isRouting={false}
        routeError={null}
        onClearRoute={onClear}
        onRetryRoute={vi.fn()}
      />
    );

    expect(screen.getByText('4.2 km')).toBeInTheDocument();
    expect(screen.getByText('~8 min')).toBeInTheDocument();
    expect(screen.getByText(/not confirmed ambulance dispatch/i)).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Clear Route' }));
    expect(onClear).toHaveBeenCalled();
  });

  it('renders offline banner clearly in StatusBanners', () => {
    render(
      <StatusBanners
        dataSource="cache"
        warning={null}
        error={null}
        isOffline={true}
        isStaleCache={true}
        fetchedAt={new Date().toISOString()}
        onRetry={vi.fn()}
      />
    );
    expect(screen.getByText(/Offline Mode:/i)).toBeInTheDocument();
  });
});
