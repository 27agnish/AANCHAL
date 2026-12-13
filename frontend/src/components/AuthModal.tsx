/** Sign-In / Registration modal connecting to POST /api/auth/login & /api/auth/register. */

import { useEffect, useState, type FormEvent } from 'react';
import { loginAccount, registerAccount } from '../services/aanchalApi';
import type { AuthUser } from '../types/portal';

export interface AuthModalProps {
  isOpen: boolean;
  onClose: () => void;
  onAuthenticated: (auth: { user: AuthUser; accessToken: string }) => void;
}

export function AuthModal({ isOpen, onClose, onAuthenticated }: AuthModalProps) {
  const [mode, setMode] = useState<'login' | 'register'>('login');
  const [identifier, setIdentifier] = useState('');
  const [password, setPassword] = useState('');

  // Register state
  const [fullName, setFullName] = useState('');
  const [mobileNumber, setMobileNumber] = useState('');
  const [email, setEmail] = useState('');
  const [regPassword, setRegPassword] = useState('');
  const [confirmPassword, setConfirmPassword] = useState('');
  const [role, setRole] = useState<'MOTHER' | 'ASHA'>('MOTHER');
  const [villageOrLocation, setVillageOrLocation] = useState('Rampur, Sadar Block');

  const [isSubmitting, setIsSubmitting] = useState(false);
  const [errorMsg, setErrorMsg] = useState<string | null>(null);

  useEffect(() => {
    if (!isOpen) return;
    setErrorMsg(null);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === 'Escape') onClose();
    };
    window.addEventListener('keydown', onKey);
    return () => window.removeEventListener('keydown', onKey);
  }, [isOpen, onClose]);

  if (!isOpen) return null;

  const handleLogin = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    setIsSubmitting(true);
    try {
      const res = await loginAccount(identifier.trim(), password);
      onAuthenticated({ user: res.user, accessToken: res.accessToken });
      onClose();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Sign in failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRegister = async (e: FormEvent) => {
    e.preventDefault();
    setErrorMsg(null);
    if (regPassword !== confirmPassword) {
      setErrorMsg('Passwords do not match.');
      return;
    }
    setIsSubmitting(true);
    try {
      const res = await registerAccount({
        fullName: fullName.trim(),
        mobileNumber: mobileNumber.trim(),
        email: email.trim() || null,
        password: regPassword,
        confirmPassword,
        role,
        villageOrLocation: villageOrLocation.trim(),
      });
      onAuthenticated({ user: res.user, accessToken: res.accessToken });
      onClose();
    } catch (err) {
      setErrorMsg((err as Error)?.message || 'Registration failed.');
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div className="aanchal-modal-backdrop" role="presentation" onClick={onClose}>
      <div
        className="aanchal-modal"
        role="dialog"
        aria-modal="true"
        aria-labelledby="portal-auth-title"
        onClick={(e) => e.stopPropagation()}
      >
        <div className="aanchal-details-drawer__header">
          <div>
            <h2 id="portal-auth-title" className="aanchal-details-drawer__title">
              {mode === 'login' ? 'Sign In to Aanchal' : 'Create Aanchal Account'}
            </h2>
            <p className="aanchal-card__addr">
              Backend-authenticated session with role-based access control
            </p>
          </div>
          <button type="button" className="aanchal-btn aanchal-btn--secondary" onClick={onClose}>
            Close
          </button>
        </div>

        <div className="aanchal-chip-row" role="tablist" aria-label="Authentication mode">
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'login'}
            className={`aanchal-chip ${mode === 'login' ? 'aanchal-chip--active' : ''}`}
            onClick={() => {
              setMode('login');
              setErrorMsg(null);
            }}
          >
            Sign In
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={mode === 'register'}
            className={`aanchal-chip ${mode === 'register' ? 'aanchal-chip--active' : ''}`}
            onClick={() => {
              setMode('register');
              setErrorMsg(null);
            }}
          >
            Register
          </button>
        </div>

        {errorMsg && (
          <div className="aanchal-banner aanchal-banner--error" role="alert">
            <span>{errorMsg}</span>
          </div>
        )}

        {mode === 'login' ? (
          <form className="aanchal-modal-form" onSubmit={(e) => void handleLogin(e)}>
            <label className="aanchal-field">
              <span className="aanchal-label-inline">Mobile Number or Email</span>
              <input
                type="text"
                className="aanchal-input"
                placeholder="10-digit mobile (e.g. 9876543210)"
                value={identifier}
                onChange={(e) => setIdentifier(e.target.value)}
                required
              />
            </label>

            <label className="aanchal-field">
              <span className="aanchal-label-inline">Password</span>
              <input
                type="password"
                className="aanchal-input"
                value={password}
                onChange={(e) => setPassword(e.target.value)}
                required
              />
            </label>

            <button
              type="submit"
              className="aanchal-btn aanchal-btn--primary"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Signing in...' : 'Sign In'}
            </button>
          </form>
        ) : (
          <form className="aanchal-modal-form" onSubmit={(e) => void handleRegister(e)}>
            <label className="aanchal-field">
              <span className="aanchal-label-inline">Full Name</span>
              <input
                type="text"
                className="aanchal-input"
                value={fullName}
                onChange={(e) => setFullName(e.target.value)}
                required
              />
            </label>

            <div className="aanchal-form-grid-2">
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Mobile (10 digits)</span>
                <input
                  type="tel"
                  className="aanchal-input"
                  value={mobileNumber}
                  onChange={(e) => setMobileNumber(e.target.value)}
                  placeholder="98XXXXXXXX"
                  required
                />
              </label>

              <label className="aanchal-field">
                <span className="aanchal-label-inline">Role</span>
                <select
                  className="aanchal-select"
                  value={role}
                  onChange={(e) => setRole(e.target.value as 'MOTHER' | 'ASHA')}
                >
                  <option value="MOTHER">Pregnant Mother</option>
                  <option value="ASHA">ASHA Worker</option>
                </select>
              </label>
            </div>

            <label className="aanchal-field">
              <span className="aanchal-label-inline">Village / Block</span>
              <input
                type="text"
                className="aanchal-input"
                value={villageOrLocation}
                onChange={(e) => setVillageOrLocation(e.target.value)}
                required
              />
            </label>

            <label className="aanchal-field">
              <span className="aanchal-label-inline">Email (Optional)</span>
              <input
                type="email"
                className="aanchal-input"
                value={email}
                onChange={(e) => setEmail(e.target.value)}
              />
            </label>

            <div className="aanchal-form-grid-2">
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Password</span>
                <input
                  type="password"
                  className="aanchal-input"
                  value={regPassword}
                  onChange={(e) => setRegPassword(e.target.value)}
                  placeholder="Upper, lower & digit"
                  required
                />
              </label>
              <label className="aanchal-field">
                <span className="aanchal-label-inline">Confirm Password</span>
                <input
                  type="password"
                  className="aanchal-input"
                  value={confirmPassword}
                  onChange={(e) => setConfirmPassword(e.target.value)}
                  required
                />
              </label>
            </div>

            <button
              type="submit"
              className="aanchal-btn aanchal-btn--primary"
              disabled={isSubmitting}
            >
              {isSubmitting ? 'Creating Account...' : 'Create Account'}
            </button>
          </form>
        )}
      </div>
    </div>
  );
}
