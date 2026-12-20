import { StrictMode } from 'react';
import { createRoot } from 'react-dom/client';
import 'leaflet/dist/leaflet.css';
import './maps.css';
import { HealthcareMapPage } from './pages/HealthcareMapPage';

const storedToken =
  typeof window !== 'undefined' ? window.localStorage.getItem('aanchal_portal_token_v1') : null;

createRoot(document.getElementById('root')!).render(
  <StrictMode>
    <HealthcareMapPage authToken={storedToken} />
  </StrictMode>
);
