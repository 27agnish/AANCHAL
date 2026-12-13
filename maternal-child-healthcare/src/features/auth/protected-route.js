 import { authClient, escapeHtml } from "./auth-client.js";

function navigateTo(targetPath, onNavigate) {
  if (typeof onNavigate === "function") {
    onNavigate(targetPath);
    return;
  }
  if (typeof window === "undefined") return;

  if (targetPath.startsWith("#")) {
    if (window.location.hash !== targetPath) {
      window.location.hash = targetPath;
    }
  } else {
    window.location.assign(targetPath);
  }
}

/**
 * Client-side Route Guard matching server RBAC rules.
 * Handles loading skeleton, unauthenticated redirect, 403 unauthorized view,
 * and automatic re-evaluation when authClient finishes loading.
 */
export function renderProtectedRoute(
  container,
  {
    allowedRoles = [],
    fallbackPath = "#/login",
    dashboardPath = "#/dashboard",
    renderAuthorized,
    onNavigate,
  } = {}
) {
  if (!container) {
    throw new Error("renderProtectedRoute requires a valid DOM container.");
  }

  let abortController = new AbortController();
  let unsubscribeAuth = null;
  let isDestroyed = false;

  function cleanup() {
    isDestroyed = true;
    if (unsubscribeAuth) {
      unsubscribeAuth();
      unsubscribeAuth = null;
    }
    if (abortController) {
      abortController.abort();
      abortController = null;
    }
  }

  function evaluateRoute() {
    if (isDestroyed || !container.isConnected) return;

    if (abortController) {
      abortController.abort();
    }
    abortController = new AbortController();
    const { signal } = abortController;

    const { user, loading, isOfflineCachedSession } = authClient.getState();

    if (loading) {
      container.innerHTML = `
        <div class="mch-card" aria-busy="true" aria-label="Checking session">
          <div class="mch-skeleton" style="width: 55%; margin-bottom: 14px;"></div>
          <div class="mch-skeleton" style="width: 90%; margin-bottom: 10px;"></div>
          <div class="mch-skeleton" style="width: 75%;"></div>
        </div>
      `;
      return;
    }

    if (!user) {
      cleanup();
      navigateTo(fallbackPath, onNavigate);
      return;
    }

    const normalizedRoles = Array.isArray(allowedRoles)
      ? allowedRoles.map((r) => String(r).trim()).filter(Boolean)
      : [];
    const userRole = typeof user.role === "string" ? user.role.trim() : "";

    if (normalizedRoles.length > 0 && !normalizedRoles.includes(userRole)) {
      container.innerHTML = `
        <div class="mch-card" role="alert">
          <span class="mch-badge mch-badge--failed" style="margin-bottom: 10px;">403 Access Restricted</span>
          <h2 class="mch-title">You cannot open this page</h2>
          <p class="mch-subtitle">
            Your account role is <strong>${escapeHtml(userRole || "unknown")}</strong>. This section requires:
            <strong>${escapeHtml(normalizedRoles.join(", "))}</strong>.
          </p>
          <button type="button" id="mch-return-dashboard" class="mch-btn mch-btn--primary">
            Return to My Dashboard
          </button>
        </div>
      `;

      container.querySelector("#mch-return-dashboard")?.addEventListener(
        "click",
        () => {
          cleanup();
          navigateTo(dashboardPath, onNavigate);
        },
        { signal }
      );
      return;
    }

    if (typeof renderAuthorized === "function") {
      renderAuthorized(container, { user, isOfflineCachedSession });
    }
  }

  unsubscribeAuth = authClient.subscribe(() => {
    evaluateRoute();
  });

  evaluateRoute();

  return {
    destroy: cleanup,
    refresh: evaluateRoute,
  };
}