import { act, renderHook } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { useGeolocation } from '../src/hooks/useGeolocation';
import { formatCoarseLocation } from '../src/utils/haversine';

describe('Maps Phase 7: Geolocation, Privacy & Manual Selection', () => {
  it('handles GPS permission denied gracefully', () => {
    const mockGetPos = vi.fn((_ok, err) => err({ code: 1, message: 'User denied Geolocation' }));
    Object.defineProperty(globalThis.navigator, 'geolocation', {
      value: { getCurrentPosition: mockGetPos },
      configurable: true,
    });

    const { result } = renderHook(() => useGeolocation());
    act(() => {
      result.current.requestCurrentLocation();
    });

    expect(result.current.location.permissionDenied).toBe(true);
    expect(result.current.location.error).toContain('permission was denied');
  });

  it('validates manual coordinates and formats coarse location for privacy', () => {
    const { result } = renderHook(() => useGeolocation());

    let ok = false;
    act(() => {
      ok = result.current.setManualLocation({ lat: 120, lng: 80 }, 'Invalid');
    });
    expect(ok).toBe(false);
    expect(result.current.location.error).toContain('Invalid manual coordinates');

    act(() => {
      ok = result.current.setManualLocation({ lat: 26.891234, lng: 80.910456 }, 'Sitapur');
    });
    expect(ok).toBe(true);
    expect(result.current.location.source).toBe('manual');
    expect(formatCoarseLocation(result.current.location.coords)).toBe('26.89°, 80.91° (approx.)');
  });
});
