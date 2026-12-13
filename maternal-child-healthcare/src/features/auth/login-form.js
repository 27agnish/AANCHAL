 import { authClient } from "./auth-client.js";

function showError(errorBox, message) {
  if (!errorBox) return;
  errorBox.textContent = message;
  errorBox.hidden = false;
}

function getErrorMessage(err, fallback) {
  if (typeof err === "string" && err.trim()) return err;
  if (err && typeof err.message === "string" && err.message.trim()) return err.message;
  return fallback;
}

export function renderLoginForm(
  container,
  { onSuccess, onNavigateRegister, onNavigateForgot } = {}
) {
  if (!container) {
    throw new Error("renderLoginForm requires a valid DOM container.");
  }

  const abortController = new AbortController();
  const { signal } = abortController;
  let isSubmitting = false;

  container.innerHTML = `
    <div class="mch-card">
      <h2 class="mch-title">Sign In to Health Portal</h2>
      <p class="mch-subtitle">
        Use your registered 10-digit mobile number or email address to view your care schedule and reminders.
      </p>

      <div id="mch-login-error" class="mch-banner mch-banner--error" role="alert" hidden></div>

      <form id="mch-login-form" novalidate>
        <div class="mch-field">
          <label class="mch-label" for="mch-login-id">Mobile Number or Email</label>
          <input
            id="mch-login-id"
            name="identifier"
            class="mch-input"
            type="text"
            autocomplete="username"
            placeholder="e.g. 9876543210 or name@example.com"
            required
          />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-login-pw">Password</label>
          <div class="mch-password-wrap">
            <input
              id="mch-login-pw"
              name="password"
              class="mch-input"
              type="password"
              autocomplete="current-password"
              placeholder="Enter your password"
              required
            />
            <button
              type="button"
              id="mch-login-pw-toggle"
              class="mch-toggle-pw"
              aria-label="Show password"
              aria-pressed="false"
            >Show</button>
          </div>
        </div>

        <div class="mch-row-between" style="margin-bottom: 16px;">
          <label class="mch-checkbox-label">
            <input id="mch-login-remember" name="rememberMe" type="checkbox" />
            <span>Keep me signed in (30 days)</span>
          </label>
          <button type="button" id="mch-goto-forgot" class="mch-link-btn">
            Forgot Password?
          </button>
        </div>

        <button type="submit" id="mch-login-submit" class="mch-btn mch-btn--primary mch-btn--block">
          Sign In
        </button>
      </form>

      <p style="margin: 18px 0 0; text-align: center; font-size: 0.92rem; color: var(--mch-text-muted);">
        New to Maternal &amp; Child Healthcare?
        <button type="button" id="mch-goto-register" class="mch-link-btn">Create an Account</button>
      </p>
    </div>
  `;

  const form = container.querySelector("#mch-login-form");
  const errorBox = container.querySelector("#mch-login-error");
  const idInput = container.querySelector("#mch-login-id");
  const pwInput = container.querySelector("#mch-login-pw");
  const rememberInput = container.querySelector("#mch-login-remember");
  const pwToggle = container.querySelector("#mch-login-pw-toggle");
  const submitBtn = container.querySelector("#mch-login-submit");

  pwToggle?.addEventListener(
    "click",
    () => {
      if (!pwInput || !pwToggle) return;
      const showing = pwInput.type === "text";
      pwInput.type = showing ? "password" : "text";
      pwToggle.textContent = showing ? "Show" : "Hide";
      pwToggle.setAttribute("aria-pressed", String(!showing));
      pwToggle.setAttribute("aria-label", showing ? "Show password" : "Hide password");
    },
    { signal }
  );

  container.querySelector("#mch-goto-forgot")?.addEventListener(
    "click",
    () => {
      if (isSubmitting) return;
      if (typeof onNavigateForgot === "function") onNavigateForgot();
    },
    { signal }
  );

  container.querySelector("#mch-goto-register")?.addEventListener(
    "click",
    () => {
      if (isSubmitting) return;
      if (typeof onNavigateRegister === "function") onNavigateRegister();
    },
    { signal }
  );

  form?.addEventListener(
    "submit",
    async (e) => {
      e.preventDefault();
      if (isSubmitting) return;
      if (errorBox) errorBox.hidden = true;

      const identifier = (idInput?.value || "").trim();
      const password = pwInput?.value || "";
      const rememberMe = Boolean(rememberInput?.checked);

      if (!identifier || !password) {
        showError(errorBox, "Please enter both your mobile/email and password.");
        if (!identifier) {
          idInput?.focus();
        } else {
          pwInput?.focus();
        }
        return;
      }

      isSubmitting = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Signing in...";
      }

      try {
        const data = await authClient.login({ identifier, password, rememberMe });
        if (!container.isConnected) return;
        if (typeof onSuccess === "function") {
          onSuccess(data?.user ?? null);
          return;
        }
        isSubmitting = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Sign In";
        }
      } catch (err) {
        if (!container.isConnected) return;
        isSubmitting = false;
        showError(
          errorBox,
          getErrorMessage(err, "Sign in failed. Please check your details.")
        );
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Sign In";
        }
      }
    },
    { signal }
  );

  return {
    destroy: () => abortController.abort(),
  };
}