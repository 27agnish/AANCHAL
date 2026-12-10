 import { authClient, escapeHtml } from "./auth-client.js";

function isValidIdentifier(value) {
  const emailRegex = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;
  const phoneRegex = /^\+?\d{10,15}$/;
  const normalizedPhone = value.replace(/[\s()-]/g, "");
  return emailRegex.test(value) || phoneRegex.test(normalizedPhone);
}

export function renderForgotPasswordForm(container, { onSuccess, onBackToLogin } = {}) {
  if (!container) {
    throw new Error("renderForgotPasswordForm requires a valid DOM container.");
  }

  let step = 1;
  let targetIdentifier = "";
  let devMockOtp = null;
  let isSubmitting = false;
  let isResending = false;
  let resendSecondsLeft = 0;
  let cooldownInterval = null;
  let renderAbortController = null;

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

  function stopCooldown() {
    if (cooldownInterval) {
      clearInterval(cooldownInterval);
      cooldownInterval = null;
    }
    resendSecondsLeft = 0;
  }

  function cleanup() {
    stopCooldown();
    if (renderAbortController) {
      renderAbortController.abort();
      renderAbortController = null;
    }
  }

  function syncResendButton() {
    const resendBtn = container.querySelector("#mch-fp-resend-btn");
    if (!resendBtn) return;

    if (isResending) {
      resendBtn.disabled = true;
      resendBtn.textContent = "Resending OTP...";
    } else if (resendSecondsLeft > 0) {
      resendBtn.disabled = true;
      resendBtn.textContent = `Resend OTP in ${resendSecondsLeft}s`;
    } else {
      resendBtn.disabled = false;
      resendBtn.textContent = "Resend OTP";
    }
  }

  function startCooldown(seconds = 30) {
    stopCooldown();
    resendSecondsLeft = seconds;
    syncResendButton();

    cooldownInterval = setInterval(() => {
      if (!container.isConnected) {
        cleanup();
        return;
      }
      resendSecondsLeft -= 1;
      if (resendSecondsLeft <= 0) {
        stopCooldown();
      }
      syncResendButton();
    }, 1000);
  }

  function bindPasswordToggle(inputEl, toggleEl) {
    if (!inputEl || !toggleEl) return;
    toggleEl.addEventListener(
      "click",
      () => {
        const showing = inputEl.type === "text";
        inputEl.type = showing ? "password" : "text";
        toggleEl.textContent = showing ? "Show" : "Hide";
      },
      { signal: renderAbortController.signal }
    );
  }

  function render() {
    if (renderAbortController) {
      renderAbortController.abort();
    }
    renderAbortController = new AbortController();
    const { signal } = renderAbortController;

    container.innerHTML = `
      <div class="mch-card">
        <h2 class="mch-title">Reset Your Password</h2>
        <p class="mch-subtitle">
          ${
            step === 1
              ? "Enter your registered mobile number or email to receive a 6-digit OTP code."
              : `Enter the 6-digit OTP sent to <strong>${escapeHtml(targetIdentifier)}</strong> and choose a new password.`
          }
        </p>

        <div id="mch-fp-error" class="mch-banner mch-banner--error" role="alert" hidden></div>
        <div id="mch-fp-success" class="mch-banner mch-banner--success" role="status" hidden></div>
        <div id="mch-fp-mock-otp" class="mch-banner mch-banner--warn" ${step === 2 && devMockOtp ? "" : "hidden"}>
          <strong>Dev Mode Mock OTP:</strong> <code id="mch-fp-mock-code">${escapeHtml(devMockOtp || "")}</code>
          (logged because external SMS gateway is not configured)
        </div>

        ${
          step === 1
            ? `
            <form id="mch-fp-step1" novalidate>
              <div class="mch-field">
                <label class="mch-label" for="mch-fp-target">Registered Mobile Number or Email</label>
                <input
                  id="mch-fp-target"
                  class="mch-input"
                  type="text"
                  autocomplete="username"
                  value="${escapeHtml(targetIdentifier)}"
                  placeholder="e.g. 9876543210 or name@example.com"
                  required
                />
              </div>
              <button type="submit" id="mch-fp-send-btn" class="mch-btn mch-btn--primary mch-btn--block">
                Send 6-Digit OTP
              </button>
            </form>
            `
            : `
            <form id="mch-fp-step2" novalidate>
              <div class="mch-field">
                <label class="mch-label" for="mch-fp-otp">6-Digit OTP</label>
                <input
                  id="mch-fp-otp"
                  class="mch-input"
                  type="text"
                  inputmode="numeric"
                  autocomplete="one-time-code"
                  maxlength="6"
                  placeholder="Enter 6-digit code"
                  required
                />
              </div>

              <div class="mch-field">
                <label class="mch-label" for="mch-fp-pw">New Password</label>
                <div class="mch-password-wrap">
                  <input id="mch-fp-pw" class="mch-input" type="password" autocomplete="new-password" required />
                  <button type="button" id="mch-fp-pw-toggle" class="mch-toggle-pw">Show</button>
                </div>
              </div>

              <div class="mch-field">
                <label class="mch-label" for="mch-fp-cpw">Confirm New Password</label>
                <div class="mch-password-wrap">
                  <input id="mch-fp-cpw" class="mch-input" type="password" autocomplete="new-password" required />
                  <button type="button" id="mch-fp-cpw-toggle" class="mch-toggle-pw">Show</button>
                </div>
              </div>

              <button type="submit" id="mch-fp-reset-btn" class="mch-btn mch-btn--primary mch-btn--block">
                Verify OTP &amp; Update Password
              </button>
            </form>

            <div style="margin: 12px 0 0; display: flex; justify-content: space-between; gap: 12px;">
              <button type="button" id="mch-fp-resend-btn" class="mch-link-btn" disabled>
                Resend OTP in 30s
              </button>
              <button type="button" id="mch-fp-change-target" class="mch-link-btn">
                Change mobile/email
              </button>
            </div>
            `
        }

        <p style="margin: 18px 0 0; text-align: center;">
          <button type="button" id="mch-fp-back" class="mch-link-btn">Back to Sign In</button>
        </p>
      </div>
    `;

    const errorBox = container.querySelector("#mch-fp-error");
    const successBox = container.querySelector("#mch-fp-success");

    container.querySelector("#mch-fp-back")?.addEventListener(
      "click",
      () => {
        cleanup();
        if (typeof onBackToLogin === "function") onBackToLogin();
      },
      { signal }
    );

    if (step === 1) {
      const targetInput = container.querySelector("#mch-fp-target");
      const btn = container.querySelector("#mch-fp-send-btn");
      targetInput?.focus();

      container.querySelector("#mch-fp-step1")?.addEventListener(
        "submit",
        async (e) => {
          e.preventDefault();
          if (isSubmitting) return;
          errorBox.hidden = true;

          const rawValue = (targetInput?.value || "").trim();
          if (!rawValue) {
            showError(errorBox, "Please enter your mobile number or email.");
            targetInput?.focus();
            return;
          }
          if (!isValidIdentifier(rawValue)) {
            showError(errorBox, "Please enter a valid 10-digit mobile number or email address.");
            targetInput?.focus();
            return;
          }

          targetIdentifier = rawValue;
          isSubmitting = true;
          btn.disabled = true;
          btn.textContent = "Sending OTP...";

          try {
            const res = await authClient.forgotPassword({ identifier: targetIdentifier });
            if (!container.isConnected) return;
            devMockOtp = res?.meta?.devMockOtp || null;
            step = 2;
            isSubmitting = false;
            render();
            startCooldown(30);
          } catch (err) {
            if (!container.isConnected) return;
            isSubmitting = false;
            showError(errorBox, getErrorMessage(err, "Could not send OTP."));
            btn.disabled = false;
            btn.textContent = "Send 6-Digit OTP";
          }
        },
        { signal }
      );
    } else {
      const otpInput = container.querySelector("#mch-fp-otp");
      const pwInput = container.querySelector("#mch-fp-pw");
      const cpwInput = container.querySelector("#mch-fp-cpw");
      const pwToggle = container.querySelector("#mch-fp-pw-toggle");
      const cpwToggle = container.querySelector("#mch-fp-cpw-toggle");
      const resetBtn = container.querySelector("#mch-fp-reset-btn");
      const resendBtn = container.querySelector("#mch-fp-resend-btn");
      const changeTargetBtn = container.querySelector("#mch-fp-change-target");
      const mockBanner = container.querySelector("#mch-fp-mock-otp");
      const mockCode = container.querySelector("#mch-fp-mock-code");

      syncResendButton();
      otpInput?.focus();

      otpInput?.addEventListener(
        "input",
        () => {
          otpInput.value = otpInput.value.replace(/\D/g, "").slice(0, 6);
        },
        { signal }
      );

      bindPasswordToggle(pwInput, pwToggle);
      bindPasswordToggle(cpwInput, cpwToggle);

      resendBtn?.addEventListener(
        "click",
        async () => {
          if (isResending || isSubmitting || resendSecondsLeft > 0) return;
          errorBox.hidden = true;
          successBox.hidden = true;
          isResending = true;
          syncResendButton();

          try {
            const res = await authClient.forgotPassword({ identifier: targetIdentifier });
            if (!container.isConnected) return;
            devMockOtp = res?.meta?.devMockOtp || null;
            if (mockBanner && mockCode) {
              mockCode.textContent = devMockOtp || "";
              mockBanner.hidden = !devMockOtp;
            }
            otpInput.value = "";
            otpInput.focus();
            isResending = false;
            startCooldown(30);
            successBox.textContent = "A new 6-digit OTP has been sent.";
            successBox.hidden = false;
          } catch (err) {
            if (!container.isConnected) return;
            isResending = false;
            showError(errorBox, getErrorMessage(err, "Could not resend OTP."));
            syncResendButton();
          }
        },
        { signal }
      );

      changeTargetBtn?.addEventListener(
        "click",
        () => {
          if (isSubmitting || isResending) return;
          stopCooldown();
          step = 1;
          devMockOtp = null;
          render();
        },
        { signal }
      );

      container.querySelector("#mch-fp-step2")?.addEventListener(
        "submit",
        async (e) => {
          e.preventDefault();
          if (isSubmitting) return;
          errorBox.hidden = true;
          successBox.hidden = true;

          const otp = (otpInput?.value || "").trim();
          const newPassword = pwInput?.value || "";
          const confirmPassword = cpwInput?.value || "";

          if (!/^\d{6}$/.test(otp)) {
            showError(errorBox, "Please enter a valid 6-digit OTP.");
            otpInput?.focus();
            return;
          }
          if (newPassword.length < 6) {
            showError(errorBox, "New password must be at least 6 characters.");
            pwInput?.focus();
            return;
          }
          if (newPassword !== confirmPassword) {
            showError(errorBox, "Passwords do not match.");
            cpwInput?.focus();
            return;
          }

          isSubmitting = true;
          resetBtn.disabled = true;
          resetBtn.textContent = "Updating password...";

          try {
            const res = await authClient.resetPassword({
              identifier: targetIdentifier,
              otp,
              newPassword,
              confirmPassword,
            });
            if (!container.isConnected) return;
            cleanup();
            successBox.textContent = res?.data?.message || "Password updated successfully!";
            successBox.hidden = false;
            if (typeof onSuccess === "function") {
              setTimeout(() => {
                if (container.isConnected) onSuccess();
              }, 900);
            } else {
              isSubmitting = false;
              resetBtn.disabled = false;
              resetBtn.textContent = "Verify OTP & Update Password";
            }
          } catch (err) {
            if (!container.isConnected) return;
            isSubmitting = false;
            showError(errorBox, getErrorMessage(err, "Failed to verify OTP."));
            resetBtn.disabled = false;
            resetBtn.textContent = "Verify OTP & Update Password";
          }
        },
        { signal }
      );
    }
  }

  render();

  return {
    destroy: cleanup,
  };
}