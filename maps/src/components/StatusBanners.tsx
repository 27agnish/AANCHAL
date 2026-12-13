/** Loading, error, offline/stale cache, and dev-sample notice banners. */

import type { FacilityDataSource } from '../types/maps';

export interface StatusBannersProps {
  dataSource: FacilityDataSource;
  warning: string | null;
  error: string | null;
  isOffline: boolean;
  isStaleCache?: boolean;
  fetchedAt: string | null;
  onRetry: () => void;
}

export function StatusBanners({
  dataSource,
  warning,
  error,
  isOffline,
  isStaleCache = false,
  fetchedAt,
  onRetry,
}: StatusBannersProps) {
  return (
    <div className="aanchal-banners">
      {isOffline && (
        <div className="aanchal-banner aanchal-banner--warn" role="status">
          <strong>Offline Mode:</strong> Showing cached facility data. Live OSRM routing and fresh
          hospital bed counts are unavailable offline.
        </div>
      )}

      {!isOffline && isStaleCache && (
        <div className="aanchal-banner aanchal-banner--info" role="status">
          <span>
            Showing cached facility data from{' '}
            {fetchedAt ? new Date(fetchedAt).toLocaleTimeString() : 'earlier'}.
          </span>
          <button type="button" className="aanchal-link-btn" onClick={onRetry}>
            Refresh
          </button>
        </div>
      )}

      {dataSource === 'dev-sample' && warning && (
        <div className="aanchal-banner aanchal-banner--warn" role="status">
          <span>{warning}</span>
          <button type="button" className="aanchal-link-btn" onClick={onRetry}>
            Retry Backend
          </button>
        </div>
      )}

      {error && (
        <div className="aanchal-banner aanchal-banner--error" role="alert">
          <span>{error}</span>
          <button type="button" className="aanchal-link-btn" onClick={onRetry}>
            Retry
          </button>
        </div>
      )}
    </div>
  );
}
