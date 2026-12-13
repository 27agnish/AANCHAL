/** Unified Aanchal React Portal Shell integrating all 6 role screens & live Healthcare Maps. */

import { useCallback, useEffect, useState } from 'react';
import { AppNavbar } from './components/AppNavbar';
import { AuthModal } from './components/AuthModal';
import { AshaDashboardPage } from './pages/AshaDashboardPage';
import { BookingAndMapsPage } from './pages/BookingAndMapsPage';
import { DoctorDashboardPage } from './pages/DoctorDashboardPage';
import { HospitalOperationsPage } from './pages/HospitalOperationsPage';
import { LandingPortalPage } from './pages/LandingPortalPage';
import { MotherDashboardPage } from './pages/MotherDashboardPage';
import {
  fetchMe,
  fetchNotifications,
  loadStoredToken,
  logoutAccount,
  saveStoredToken,
} from './services/aanchalApi';
import type { AuthUser, PortalRoute } from './types/portal';

function parseHashRoute(): PortalRoute {
  if (typeof window === 'undefined') return 'landing';
  const hash = window.location.hash.replace(/^#\/?/, '').toLowerCase();
  if (
    hash === 'mother' ||
    hash === 'asha' ||
    hash === 'doctor' ||
    hash === 'maps' ||
    hash === 'hospital'
  ) {
    return hash;
  }
  return 'landing';
}

export function App() {
  const [route, setRoute] = useState<PortalRoute>(() => parseHashRoute());
  const [token, setToken] = useState<string | null>(() => loadStoredToken());
  const [user, setUser] = useState<AuthUser | null>(null);
  const [unreadCount, setUnreadCount] = useState<number>(0);
  const [authModalOpen, setAuthModalOpen] = useState<boolean>(false);
  const [isOffline, setIsOffline] = useState<boolean>(
    typeof navigator !== 'undefined' && navigator.onLine === false
  );

  const navigate = useCallback((nextRoute: PortalRoute) => {
    setRoute(nextRoute);
    if (typeof window !== 'undefined') {
      const targetHash = nextRoute === 'landing' ? '#/' : `#/${nextRoute}`;
      if (window.location.hash !== targetHash) {
        window.location.hash = targetHash;
      }
    }
  }, []);

  useEffect(() => {
    if (typeof window === 'undefined') return;
    const onHashChange = () => setRoute(parseHashRoute());
    const onOnline = () => setIsOffline(false);
    const onOffline = () => setIsOffline(true);
    window.addEventListener('hashchange', onHashChange);
    window.addEventListener('online', onOnline);
    window.addEventListener('offline', onOffline);
    return () => {
      window.removeEventListener('hashchange', onHashChange);
      window.removeEventListener('online', onOnline);
      window.removeEventListener('offline', onOffline);
    };
  }, []);

  useEffect(() => {
    if (!token) {
      setUser(null);
      setUnreadCount(0);
      return;
    }
    void Promise.all([fetchMe(token), fetchNotifications(token)])
      .then(([meRes, notifRes]) => {
        setUser(meRes.user);
        setUnreadCount(notifRes.unreadCount || 0);
      })
      .catch(() => {
        saveStoredToken(null);
        setToken(null);
        setUser(null);
        setUnreadCount(0);
      });
  }, [token]);

  const handleAuthenticated = ({
    user: nextUser,
    accessToken,
  }: {
    user: AuthUser;
    accessToken: string;
  }) => {
    saveStoredToken(accessToken);
    setToken(accessToken);
    setUser(nextUser);
  };

  const handleSignOut = () => {
    const activeToken = token;
    saveStoredToken(null);
    setToken(null);
    setUser(null);
    setUnreadCount(0);
    if (activeToken) {
      void logoutAccount(activeToken).catch(() => undefined);
    }
  };

  return (
    <div className="aanchal-portal-shell">
      <AppNavbar
        activeRoute={route}
        onNavigate={navigate}
        user={user}
        isOffline={isOffline}
        unreadNotifications={unreadCount}
        onOpenAuth={() => setAuthModalOpen(true)}
        onSignOut={handleSignOut}
      />

      {route === 'landing' && (
        <LandingPortalPage
          user={user}
          token={token}
          onNavigate={navigate}
          onOpenAuth={() => setAuthModalOpen(true)}
        />
      )}
      {route === 'mother' && (
        <MotherDashboardPage
          user={user}
          token={token}
          isOffline={isOffline}
          onNavigate={navigate}
          onOpenAuth={() => setAuthModalOpen(true)}
        />
      )}
      {route === 'asha' && (
        <AshaDashboardPage
          user={user}
          token={token}
          isOffline={isOffline}
          onOpenAuth={() => setAuthModalOpen(true)}
        />
      )}
      {route === 'doctor' && (
        <DoctorDashboardPage
          user={user}
          token={token}
          onOpenAuth={() => setAuthModalOpen(true)}
        />
      )}
      {route === 'maps' && <BookingAndMapsPage user={user} token={token} />}
      {route === 'hospital' && (
        <HospitalOperationsPage
          user={user}
          token={token}
          onOpenAuth={() => setAuthModalOpen(true)}
        />
      )}

      <AuthModal
        isOpen={authModalOpen}
        onClose={() => setAuthModalOpen(false)}
        onAuthenticated={handleAuthenticated}
      />
    </div>
  );
}
