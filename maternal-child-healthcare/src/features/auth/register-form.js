 import { authClient, escapeHtml } from "./auth-client.js";

const ROLES = [
  {
    value: "MOTHER",
    title: "Mother / Patient",
    desc: "Receive checkup, medicine & child vaccination alerts",
  },
  {
    value: "ASHA",
    title: "ASHA Worker",
    desc: "Send village care reminders & manage home visits",
  },
  {
    value: "DOCTOR",
    title: "Doctor / Medical Officer",
    desc: "Schedule appointments & maternal checkup reminders",
  },
  {
    value: "ADMIN",
    title: "Health Administrator",
    desc: "Manage staff roles & broadcast health announcements",
  },
];

function evaluatePasswordStrength(pw) {
  const value = pw || "";
  let score = 0;
  if (value.length >= 8) score += 1;
  if (/[A-Z]/.test(value)) score += 1;
  if (/[a-z]/.test(value)) score += 1;
  if (/\d/.test(value)) score += 1;
  if (/[^A-Za-z0-9]/.test(value)) score += 1;

  if (!value) {
    return {
      pct: 0,
      color: "#cbd5e1",
      label: "Use 8+ chars with uppercase, lowercase, and a number.",
    };
  }
  if (score <= 2) {
    return {
      pct: 35,
      color: "#dc2626",
      label: "Weak — add uppercase, lowercase, and numbers.",
    };
  }
  if (score === 3) {
    return {
      pct: 65,
      color: "#d97706",
      label: "Almost there — make sure all 3 rules are met.",
    };
  }
  if (score === 4) {
    return { pct: 85, color: "#0d9488", label: "Good password" };
  }
  return { pct: 100, color: "#16a34a", label: "Strong password" };
}

function normalizeIndianMobile(raw) {
  const digits = String(raw || "").replace(/\D/g, "");
  if (digits.length === 12 && digits.startsWith("91")) {
    return digits.slice(2);
  }
  if (digits.length === 11 && digits.startsWith("0")) {
    return digits.slice(1);
  }
  return digits;
}

function isValidEmail(email) {
  return /^[^\s@]+@[^\s@]+\.[^\s@]+$/.test(email);
}

function isStrongEnoughPassword(pw) {
  return pw.length >= 8 && /[A-Z]/.test(pw) && /[a-z]/.test(pw) && /\d/.test(pw);
}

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

export function renderRegisterForm(container, { onSuccess, onNavigateLogin } = {}) {
  if (!container) {
    throw new Error("renderRegisterForm requires a valid DOM container.");
  }

  const abortController = new AbortController();
  const { signal } = abortController;
  let selectedRole = "MOTHER";
  let isSubmitting = false;

  container.innerHTML = `
    <div class="mch-card">
      <h2 class="mch-title">Create Your Health Account</h2>
      <p class="mch-subtitle">
        Choose your role below and enter your 10-digit Indian mobile number to get started.
      </p>

      <div id="mch-reg-error" class="mch-banner mch-banner--error" role="alert" hidden></div>

      <form id="mch-reg-form" novalidate>
        <div class="mch-field">
          <span class="mch-label">Select Your Role</span>
          <div class="mch-role-grid" role="group" aria-label="Account role">
            ${ROLES.map(
              (r) => `
              <button
                type="button"
                class="mch-role-card"
                data-role="${escapeHtml(r.value)}"
                aria-pressed="${r.value === selectedRole}"
              >
                <span class="mch-role-card__title">${escapeHtml(r.title)}</span>
                <span class="mch-role-card__desc">${escapeHtml(r.desc)}</span>
              </button>`
            ).join("")}
          </div>
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-name">Full Name</label>
          <input id="mch-reg-name" class="mch-input" type="text" autocomplete="name" placeholder="e.g. Sunita Devi" required />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-mobile">10-Digit Mobile Number</label>
          <input
            id="mch-reg-mobile"
            class="mch-input"
            type="tel"
            inputmode="numeric"
            autocomplete="tel"
            placeholder="e.g. 9876543210 or +91 98765 43210"
            required
          />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-email">Email Address (Optional)</label>
          <input id="mch-reg-email" class="mch-input" type="email" autocomplete="email" placeholder="name@example.com" />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-village">Village / Block / Location</label>
          <input
            id="mch-reg-village"
            class="mch-input"
            type="text"
            placeholder="e.g. Patia, Bhubaneswar"
            required
          />
        </div>

        <div id="mch-reg-invite-wrap" class="mch-field" hidden>
          <label class="mch-label" for="mch-reg-invite">Invite / Setup Code</label>
          <input
            id="mch-reg-invite"
            class="mch-input"
            type="text"
            placeholder="Required for Admin (optional for Doctor unless configured)"
          />
          <span class="mch-hint" id="mch-reg-invite-hint"></span>
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-pw">Password</label>
          <div class="mch-password-wrap">
            <input id="mch-reg-pw" class="mch-input" type="password" autocomplete="new-password" required />
            <button
              type="button"
              id="mch-reg-pw-toggle"
              class="mch-toggle-pw"
              aria-label="Show password"
              aria-pressed="false"
            >Show</button>
          </div>
          <div class="mch-strength-bar">
            <div id="mch-reg-strength-fill" class="mch-strength-bar__fill"></div>
          </div>
          <span id="mch-reg-strength-label" class="mch-hint">
            Use 8+ chars with uppercase, lowercase, and a number.
          </span>
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-reg-cpw">Confirm Password</label>
          <div class="mch-password-wrap">
            <input id="mch-reg-cpw" class="mch-input" type="password" autocomplete="new-password" required />
            <button
              type="button"
              id="mch-reg-cpw-toggle"
              class="mch-toggle-pw"
              aria-label="Show confirm password"
              aria-pressed="false"
            >Show</button>
          </div>
        </div>

        <button type="submit" id="mch-reg-submit" class="mch-btn mch-btn--primary mch-btn--block">
          Create Account
        </button>
      </form>

      <p style="margin: 18px 0 0; text-align: center; font-size: 0.92rem; color: var(--mch-text-muted);">
        Already registered?
        <button type="button" id="mch-reg-goto-login" class="mch-link-btn">Sign In</button>
      </p>
    </div>
  `;

  const form = container.querySelector("#mch-reg-form");
  const roleCards = container.querySelectorAll(".mch-role-card");
  const nameInput = container.querySelector("#mch-reg-name");
  const mobileInput = container.querySelector("#mch-reg-mobile");
  const emailInput = container.querySelector("#mch-reg-email");
  const villageInput = container.querySelector("#mch-reg-village");
  const inviteWrap = container.querySelector("#mch-reg-invite-wrap");
  const inviteInput = container.querySelector("#mch-reg-invite");
  const inviteHint = container.querySelector("#mch-reg-invite-hint");
  const pwInput = container.querySelector("#mch-reg-pw");
  const cpwInput = container.querySelector("#mch-reg-cpw");
  const strengthFill = container.querySelector("#mch-reg-strength-fill");
  const strengthLabel = container.querySelector("#mch-reg-strength-label");
  const errorBox = container.querySelector("#mch-reg-error");
  const submitBtn = container.querySelector("#mch-reg-submit");

  function syncRoleUI() {
    roleCards.forEach((btn) => {
      btn.setAttribute("aria-pressed", String(btn.dataset.role === selectedRole));
    });

    if (!inviteWrap || !inviteHint || !inviteInput) return;

    if (selectedRole === "ADMIN") {
      inviteWrap.hidden = false;
      inviteHint.textContent =
        "Enter your Block Admin Setup Code (dev default: KIIT-MCH-ADMIN-2027).";
    } else if (selectedRole === "DOCTOR") {
      inviteWrap.hidden = false;
      inviteHint.textContent =
        "Enter Doctor Invite Code if required by your district health center.";
    } else {
      inviteWrap.hidden = true;
      inviteInput.value = "";
    }
  }

  function syncStrengthMeter() {
    if (!pwInput || !strengthFill || !strengthLabel) return;
    const res = evaluatePasswordStrength(pwInput.value);
    strengthFill.style.width = `${res.pct}%`;
    strengthFill.style.backgroundColor = res.color;
    strengthLabel.textContent = res.label;
  }

  function bindToggle(btnId, inputEl, baseLabel) {
    const btn = container.querySelector(btnId);
    if (!btn || !inputEl) return;

    btn.addEventListener(
      "click",
      () => {
        const showing = inputEl.type === "text";
        inputEl.type = showing ? "password" : "text";
        btn.textContent = showing ? "Show" : "Hide";
        btn.setAttribute("aria-pressed", String(!showing));
        btn.setAttribute("aria-label", showing ? `Show ${baseLabel}` : `Hide ${baseLabel}`);
      },
      { signal }
    );
  }

  syncRoleUI();
  syncStrengthMeter();

  roleCards.forEach((btn) => {
    btn.addEventListener(
      "click",
      () => {
        if (isSubmitting || !btn.dataset.role) return;
        selectedRole = btn.dataset.role;
        syncRoleUI();
      },
      { signal }
    );
  });

  pwInput?.addEventListener("input", syncStrengthMeter, { signal });

  bindToggle("#mch-reg-pw-toggle", pwInput, "password");
  bindToggle("#mch-reg-cpw-toggle", cpwInput, "confirm password");

  container.querySelector("#mch-reg-goto-login")?.addEventListener(
    "click",
    () => {
      if (isSubmitting) return;
      if (typeof onNavigateLogin === "function") onNavigateLogin();
    },
    { signal }
  );

  form?.addEventListener(
    "submit",
    async (e) => {
      e.preventDefault();
      if (isSubmitting) return;
      if (errorBox) errorBox.hidden = true;

      const fullName = (nameInput?.value || "").trim();
      const normalizedMobile = normalizeIndianMobile(mobileInput?.value || "");
      const emailRaw = (emailInput?.value || "").trim();
      const villageOrLocation = (villageInput?.value || "").trim();
      const inviteCodeRaw = (inviteInput?.value || "").trim();
      const password = pwInput?.value || "";
      const confirmPassword = cpwInput?.value || "";

      if (!fullName) {
        showError(errorBox, "Please enter your full name.");
        nameInput?.focus();
        return;
      }
      if (!/^[6-9]\d{9}$/.test(normalizedMobile)) {
        showError(errorBox, "Please enter a valid 10-digit Indian mobile number.");
        mobileInput?.focus();
        return;
      }
      if (emailRaw && !isValidEmail(emailRaw)) {
        showError(errorBox, "Please enter a valid email address or leave it blank.");
        emailInput?.focus();
        return;
      }
      if (!villageOrLocation) {
        showError(errorBox, "Please enter your village, block, or location.");
        villageInput?.focus();
        return;
      }
      if (selectedRole === "ADMIN" && !inviteCodeRaw) {
        showError(errorBox, "Please enter the Admin Invite / Setup Code.");
        inviteInput?.focus();
        return;
      }
      if (!isStrongEnoughPassword(password)) {
        showError(
          errorBox,
          "Password must be at least 8 characters and include uppercase, lowercase, and a number."
        );
        pwInput?.focus();
        return;
      }
      if (password !== confirmPassword) {
        showError(errorBox, "Passwords do not match.");
        cpwInput?.focus();
        return;
      }

      isSubmitting = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Creating account...";
      }

      const payload = {
        fullName,
        mobileNumber: normalizedMobile,
        email: emailRaw || null,
        villageOrLocation,
        role: selectedRole,
        inviteCode: inviteCodeRaw || null,
        password,
        confirmPassword,
      };

      try {
        const data = await authClient.register(payload);
        if (!container.isConnected) return;
        if (typeof onSuccess === "function") {
          onSuccess(data?.user ?? null);
          return;
        }
        isSubmitting = false;
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Create Account";
        }
      } catch (err) {
        if (!container.isConnected) return;
        isSubmitting = false;
        showError(
          errorBox,
          getErrorMessage(err, "Registration failed. Check the fields and try again.")
        );
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Create Account";
        }
      }
    },
    { signal }
  );

  return {
    destroy: () => abortController.abort(),
  };
}