/** Persistent unified Aanchal Portal navigation bar & role switcher. */

import type { AuthUser, PortalRoute } from '../types/portal';

const ROUTE_TABS: { id: PortalRoute; label: string }[] = [
  { id: 'landing', label: 'Portal Home' },
  { id: 'mother', label: 'Mother View' },
  { id: 'asha', label: 'ASHA Worker' },
  { id: 'doctor', label: 'PHC Doctor' },
  { id: 'maps', label: 'Booking & Maps' },
  { id: 'hospital', label: 'Hospital Ops' },
];

export interface AppNavbarProps {
  activeRoute: PortalRoute;
  onNavigate: (route: PortalRoute) => void;
  user: AuthUser | null;
  isOffline: boolean;
  unreadNotifications: number;
  onOpenAuth: () => void;
  onSignOut: () => void;
}

export function AppNavbar({
  activeRoute,
  onNavigate,
  user,
  isOffline,
  unreadNotifications,
  onOpenAuth,
  onSignOut,
}: AppNavbarProps) {
  return (
    <header className="aanchal-portal-navbar">
      <div className="aanchal-portal-navbar__inner">
        <button
          type="button"
          className="aanchal-brand-btn"
          onClick={() => onNavigate('landing')}
        >
          <span className="aanchal-brand-mark" aria-hidden="true">A</span>
          <span>
            <strong className="aanchal-brand-name">Aanchal</strong>
            <span className="aanchal-brand-sub">Maternal &amp; Child Care</span>
          </span>
        </button>

        <nav className="aanchal-role-nav" aria-label="Primary portal navigation">
          {ROUTE_TABS.map((tab) => (
            <button
              key={tab.id}
              type="button"
              aria-current={activeRoute === tab.id ? 'page' : undefined}
              className={`aanchal-chip ${activeRoute === tab.id ? 'aanchal-chip--active' : ''}`}
              onClick={() => onNavigate(tab.id)}
            >
              {tab.label}
            </button>
          ))}
        </nav>

        <div className="aanchal-header__actions">
          <span className={`aanchal-status-pill ${isOffline ? 'aanchal-status-pill--offline' : ''}`}>
            {isOffline ? 'Offline Mode' : 'Online'}
          </span>

          {user ? (
            <div className="aanchal-user-pill">
              <span>
                <strong>{user.fullName}</strong> ({user.role})
              </span>
              {unreadNotifications > 0 && (
                <span className="aanchal-notif-badge" title="Unread notifications">
                  {unreadNotifications}
                </span>
              )}
              <button type="button" className="aanchal-link-btn" onClick={onSignOut}>
                Sign Out
              </button>
            </div>
          ) : (
            <button type="button" className="aanchal-btn aanchal-btn--secondary" onClick={onOpenAuth}>
              Sign In / Register
            </button>
          )}
        </div>
      </div>
    </header>
  );
}
