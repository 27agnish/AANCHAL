 import { useSyncExternalStore } from "react";

/**
 * AuthProvider / useAuth client store for Maternal & Child Healthcare.
 * Caches ONLY non-sensitive UserDTO metadata in localStorage (mch_auth_session_v1)
 * for read-only offline UI rendering without ever bypassing server RBAC checks.
 */

export const AUTH_STORAGE_KEY = "mch_auth_session_v1";
const MAX_CACHE_AGE_MS = 24 * 60 * 60 * 1000;
const CLOCK_SKEW_ALLOWANCE_MS = 5 * 60 * 1000;

export function escapeHtml(str) {
  return String(str ?? "")
    .replaceAll("&", "&amp;")
    .replaceAll("<", "&lt;")
    .replaceAll(">", "&gt;")
    .replaceAll('"', "&quot;")
    .replaceAll("'", "&#39;");
}

function toSafeCachedUser(user) {
  if (!user || (typeof user.id !== "string" && typeof user.id !== "number")) {
    return null;
  }
  const normalizedId = String(user.id).trim();
  if (!normalizedId) return null;

  return {
    id: user.id,
    fullName: typeof user.fullName === "string" ? user.fullName : "",
    role: typeof user.role === "string" ? user.role : "",
    villageOrLocation:
      typeof user.villageOrLocation === "string" ? user.villageOrLocation : "",
    cachedAt: new Date().toISOString(),
  };
}

function getStorage() {
  if (typeof globalThis !== "undefined" && globalThis.localStorage) {
    return globalThis.localStorage;
  }
  return null;
}

export class AuthProvider {
  constructor(apiBase = "") {
    this.apiBase = String(apiBase || "").replace(/\/+$/, "");
    this.user = null;
    this.loading = true;
    this.isOfflineCachedSession = false;
    this.listeners = new Set();
    this.onUnauthenticated = null;
    this._hydratePromise = null;
    this._snapshot = {
      user: this.user,
      loading: this.loading,
      isOfflineCachedSession: this.isOfflineCachedSession,
    };
  }

  subscribe(listener) {
    if (typeof listener !== "function") return () => {};
    this.listeners.add(listener);
    return () => {
      this.listeners.delete(listener);
    };
  }

  notify() {
    this._snapshot = {
      user: this.user,
      loading: this.loading,
      isOfflineCachedSession: this.isOfflineCachedSession,
    };
    this.listeners.forEach((fn) => {
      try {
        fn(this._snapshot);
      } catch {
        // Prevent a single subscriber error from breaking other listeners
      }
    });
  }

  getState() {
    return this._snapshot;
  }

  readLocalCache() {
    const storage = getStorage();
    if (!storage) return null;

    try {
      const raw = storage.getItem(AUTH_STORAGE_KEY);
      if (!raw) return null;

      const cached = JSON.parse(raw);
      if (!cached || typeof cached !== "object" || Array.isArray(cached)) {
        this.clearLocalCache();
        return null;
      }

      const cachedAt = Date.parse(cached.cachedAt);
      const age = Date.now() - cachedAt;

      if (
        !["string", "number"].includes(typeof cached.id) ||
        String(cached.id).trim() === "" ||
        typeof cached.role !== "string" ||
        !cached.role.trim() ||
        !Number.isFinite(cachedAt) ||
        age < -CLOCK_SKEW_ALLOWANCE_MS ||
        age > MAX_CACHE_AGE_MS
      ) {
        this.clearLocalCache();
        return null;
      }

      return {
        id: cached.id,
        fullName: typeof cached.fullName === "string" ? cached.fullName : "",
        role: cached.role.trim(),
        villageOrLocation:
          typeof cached.villageOrLocation === "string"
            ? cached.villageOrLocation
            : "",
        cachedAt: cached.cachedAt,
      };
    } catch {
      this.clearLocalCache();
      return null;
    }
  }

  writeLocalCache(user) {
    const storage = getStorage();
    if (!storage) return;

    try {
      const safe = toSafeCachedUser(user);
      if (safe) {
        storage.setItem(AUTH_STORAGE_KEY, JSON.stringify(safe));
      }
    } catch {
      // Ignore storage quota or private-mode restrictions
    }
  }

  clearLocalCache() {
    const storage = getStorage();
    if (!storage) return;

    try {
      storage.removeItem(AUTH_STORAGE_KEY);
    } catch {
      // Ignore storage errors
    }
  }

  _setAuthenticatedUser(user, isOffline = false) {
    this.user = user || null;
    this.isOfflineCachedSession = Boolean(this.user && isOffline);
    if (this.user && !isOffline) {
      this.writeLocalCache(this.user);
    }
    this.notify();
  }

  _clearSession() {
    this.clearLocalCache();
    this.user = null;
    this.isOfflineCachedSession = false;
    this.notify();
  }

  async request(path, options = {}) {
    const normalizedPath = path.startsWith("/") ? path : `/${path}`;
    const url = `${this.apiBase}${normalizedPath}`;
    const headers = { ...(options.headers || {}) };

    const isFormData =
      typeof FormData !== "undefined" && options.body instanceof FormData;
    if (!isFormData && options.body !== undefined && !headers["Content-Type"]) {
      headers["Content-Type"] = "application/json";
    }

    const response = await fetch(url, {
      ...options,
      credentials: options.credentials || "include",
      headers,
    });

    const json = await response.json().catch(() => null);

    if (
      response.status === 401 &&
      (typeof navigator === "undefined" || navigator.onLine !== false)
    ) {
      this._clearSession();
      if (typeof this.onUnauthenticated === "function") {
        try {
          this.onUnauthenticated();
        } catch {
          // Ignore callback errors
        }
      }
    }

    if (!response.ok || (json && json.success === false)) {
      const err = new Error(
        json?.error?.message ||
          json?.message ||
          "Unable to complete request. Please try again."
      );
      err.code = json?.error?.code || "REQUEST_FAILED";
      err.details = json?.error?.details || {};
      err.status = response.status;
      throw err;
    }

    return json ?? {};
  }

  async hydrateSession() {
    if (this._hydratePromise) {
      return this._hydratePromise;
    }

    this._hydratePromise = (async () => {
      this.loading = true;
      this.notify();

      if (typeof navigator !== "undefined" && navigator.onLine === false) {
        const cached = this.readLocalCache();
        this.user = cached;
        this.isOfflineCachedSession = Boolean(cached);
        this.loading = false;
        this.notify();
        return this.getState();
      }

      try {
        const res = await this.request("/api/auth/me", { method: "GET" });
        const nextUser = res?.data?.user ?? res?.user ?? null;
        this.user = nextUser;
        this.isOfflineCachedSession = false;
        if (nextUser) {
          this.writeLocalCache(nextUser);
        } else {
          this.clearLocalCache();
        }
      } catch (err) {
        if (!err || !err.status) {
          // Network error while offline/spotty connectivity -> read-only cache fallback
          const cached = this.readLocalCache();
          this.user = cached;
          this.isOfflineCachedSession = Boolean(cached);
        } else {
          this.user = null;
          this.isOfflineCachedSession = false;
          this.clearLocalCache();
        }
      } finally {
        this.loading = false;
        this.notify();
        this._hydratePromise = null;
      }

      return this.getState();
    })();

    return this._hydratePromise;
  }

  async login(payload) {
    const res = await this.request("/api/auth/login", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const nextUser = res?.data?.user ?? res?.user ?? null;
    this._setAuthenticatedUser(nextUser, false);
    return res?.data ?? res;
  }

  async register(payload) {
    const res = await this.request("/api/auth/register", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    const nextUser = res?.data?.user ?? res?.user ?? null;
    this._setAuthenticatedUser(nextUser, false);
    return res?.data ?? res;
  }

  async logout() {
    try {
      await this.request("/api/auth/logout", { method: "POST" });
    } finally {
      this._clearSession();
    }
  }

  async forgotPassword(payload) {
    return this.request("/api/auth/forgot-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  async resetPassword(payload) {
    return this.request("/api/auth/reset-password", {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }
}

export const authClient = new AuthProvider();

const authActions = {
  login: (payload) => authClient.login(payload),
  register: (payload) => authClient.register(payload),
  logout: () => authClient.logout(),
  forgotPassword: (payload) => authClient.forgotPassword(payload),
  resetPassword: (payload) => authClient.resetPassword(payload),
  hydrateSession: () => authClient.hydrateSession(),
};

export function useAuth() {
  const state = useSyncExternalStore(
    (listener) => authClient.subscribe(listener),
    () => authClient.getState(),
    () => authClient.getState()
  );

  return {
    ...state,
    ...authActions,
  };
}