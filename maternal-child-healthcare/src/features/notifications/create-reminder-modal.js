 import { escapeHtml } from "../auth/auth-client.js";
import { CATEGORY_META, notificationsClient } from "./notifications-client.js";

const ROLE_CATEGORIES = {
  ASHA: [
    "PREGNANCY_CHECKUP",
    "CHILD_VACCINATION",
    "MATERNAL_CHECKUP",
    "MEDICINE_REMINDER",
    "CHILD_GROWTH",
  ],
  DOCTOR: [
    "DOCTOR_APPOINTMENT",
    "MATERNAL_CHECKUP",
    "PREGNANCY_CHECKUP",
    "MEDICINE_REMINDER",
  ],
  ADMIN: Object.keys(CATEGORY_META || {}),
};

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

function parseScheduledIso(schedRaw) {
  if (!schedRaw) return { iso: null, error: null };
  const parsed = new Date(schedRaw);
  if (Number.isNaN(parsed.getTime())) {
    return { iso: null, error: "Please enter a valid scheduled date and time." };
  }
  return { iso: parsed.toISOString(), error: null };
}

export async function openCreateReminderModal({ user, onCreated } = {}) {
  const role = typeof user?.role === "string" ? user.role.trim() : "";
  const allowedCategories = (ROLE_CATEGORIES[role] || []).filter(
    (cat) => CATEGORY_META && Object.prototype.hasOwnProperty.call(CATEGORY_META, cat)
  );
  if (allowedCategories.length === 0) return null;

  let mothers = [];
  try {
    const res = await notificationsClient.listMothers();
    mothers = Array.isArray(res) ? res : Array.isArray(res?.data) ? res.data : [];
  } catch {
    mothers = [];
  }

  if (typeof document === "undefined" || !document.body) return null;

  const abortController = new AbortController();
  const { signal } = abortController;
  let isSubmitting = false;
  let isClosed = false;

  const backdrop = document.createElement("div");
  backdrop.className = "mch-modal-backdrop";
  backdrop.setAttribute("role", "dialog");
  backdrop.setAttribute("aria-modal", "true");
  backdrop.setAttribute("aria-label", "Create health reminder or announcement");

  const isAdmin = role === "ADMIN";

  backdrop.innerHTML = `
    <div class="mch-modal">
      <div class="mch-row-between" style="margin-bottom: 12px;">
        <h3 class="mch-title" style="margin: 0;">
          ${isAdmin ? "Send Reminder or Announcement" : "Schedule Patient Reminder"}
        </h3>
        <button type="button" id="mch-modal-close" class="mch-btn mch-btn--secondary mch-btn--sm">Close</button>
      </div>

      <div id="mch-modal-error" class="mch-banner mch-banner--error" role="alert" hidden></div>

      <form id="mch-modal-form" novalidate>
        ${
          isAdmin
            ? `
          <div class="mch-field">
            <label class="mch-label" for="mch-rem-mode">Delivery Target</label>
            <select id="mch-rem-mode" class="mch-select">
              <option value="single">Specific User</option>
              <option value="broadcast">Village / Role Broadcast Announcement</option>
            </select>
          </div>
          `
            : ""
        }

        <div id="mch-rem-single-wrap" class="mch-field">
          <label class="mch-label" for="mch-rem-recipient">Select Mother / Patient</label>
          <select id="mch-rem-recipient" class="mch-select">
            ${
              mothers.length === 0
                ? `<option value="">No active mothers found in your caseload</option>`
                : mothers
                    .map(
                      (m) =>
                        `<option value="${escapeHtml(m.id ?? "")}">${escapeHtml(
                          m.fullName || "Unnamed"
                        )} (${escapeHtml(m.villageOrLocation || "Unknown location")} — ${escapeHtml(
                          m.mobileNumber || "No phone"
                        )})</option>`
                    )
                    .join("")
            }
          </select>
        </div>

        ${
          isAdmin
            ? `
          <div id="mch-rem-broadcast-wrap" hidden>
            <div class="mch-field">
              <label class="mch-label" for="mch-rem-brole">Target Role (Optional)</label>
              <select id="mch-rem-brole" class="mch-select">
                <option value="">All Roles</option>
                <option value="MOTHER">Mothers Only</option>
                <option value="ASHA">ASHA Workers Only</option>
                <option value="DOCTOR">Doctors Only</option>
              </select>
            </div>
            <div class="mch-field">
              <label class="mch-label" for="mch-rem-bvillage">Filter by Village / Location (Optional)</label>
              <input id="mch-rem-bvillage" class="mch-input" type="text" placeholder="e.g. Patia, Bhubaneswar" />
            </div>
          </div>
          `
            : ""
        }

        <div class="mch-field">
          <label class="mch-label" for="mch-rem-cat">Category</label>
          <select id="mch-rem-cat" class="mch-select">
            ${allowedCategories
              .map((cat) => {
                const meta = CATEGORY_META[cat] || {};
                const iconText = meta.icon ? `${escapeHtml(meta.icon)} ` : "";
                const labelText = escapeHtml(meta.label || cat);
                return `<option value="${escapeHtml(cat)}">${iconText}${labelText}</option>`;
              })
              .join("")}
          </select>
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-rem-title">Title</label>
          <input id="mch-rem-title" class="mch-input" type="text" placeholder="e.g. ANC Checkup Tomorrow at 10 AM" required />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-rem-msg">Plain-English Message</label>
          <textarea id="mch-rem-msg" class="mch-textarea" placeholder="Write clear instructions for the patient or ASHA worker..." required></textarea>
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-rem-sched">Schedule For (Optional)</label>
          <input id="mch-rem-sched" class="mch-input" type="datetime-local" />
        </div>

        <div class="mch-field">
          <label class="mch-label" for="mch-rem-channel">Delivery Channel</label>
          <select id="mch-rem-channel" class="mch-select">
            <option value="IN_APP">In-App Notification</option>
            <option value="SMS">SMS (or Honest Mock SMS in Dev)</option>
            <option value="EMAIL">Email (or Honest Mock Email in Dev)</option>
            <option value="PUSH">Push Alert (or Honest Mock Push in Dev)</option>
          </select>
        </div>

        <div class="mch-row-between" style="justify-content: flex-end;">
          <button type="button" id="mch-modal-cancel" class="mch-btn mch-btn--secondary">Cancel</button>
          <button type="submit" id="mch-modal-submit" class="mch-btn mch-btn--primary">Send Notification</button>
        </div>
      </form>
    </div>
  `;

  document.body.appendChild(backdrop);

  function close() {
    if (isClosed) return;
    isClosed = true;
    abortController.abort();
    backdrop.remove();
  }

  backdrop.querySelector("#mch-modal-close")?.addEventListener("click", close, { signal });
  backdrop.querySelector("#mch-modal-cancel")?.addEventListener("click", close, { signal });

  backdrop.addEventListener(
    "click",
    (e) => {
      if (e.target === backdrop && !isSubmitting) {
        close();
      }
    },
    { signal }
  );

  document.addEventListener(
    "keydown",
    (e) => {
      if (e.key === "Escape" && !isSubmitting) {
        close();
      }
    },
    { signal }
  );

  const modeSelect = backdrop.querySelector("#mch-rem-mode");
  const singleWrap = backdrop.querySelector("#mch-rem-single-wrap");
  const bcastWrap = backdrop.querySelector("#mch-rem-broadcast-wrap");

  if (modeSelect && singleWrap && bcastWrap) {
    modeSelect.addEventListener(
      "change",
      () => {
        const isBroadcast = modeSelect.value === "broadcast";
        singleWrap.hidden = isBroadcast;
        bcastWrap.hidden = !isBroadcast;
      },
      { signal }
    );
  }

  const form = backdrop.querySelector("#mch-modal-form");
  const errorBox = backdrop.querySelector("#mch-modal-error");
  const submitBtn = backdrop.querySelector("#mch-modal-submit");
  const titleInput = backdrop.querySelector("#mch-rem-title");
  const msgInput = backdrop.querySelector("#mch-rem-msg");
  const catSelect = backdrop.querySelector("#mch-rem-cat");
  const channelSelect = backdrop.querySelector("#mch-rem-channel");
  const schedInput = backdrop.querySelector("#mch-rem-sched");
  const recipientSelect = backdrop.querySelector("#mch-rem-recipient");
  const bRoleSelect = backdrop.querySelector("#mch-rem-brole");
  const bVillageInput = backdrop.querySelector("#mch-rem-bvillage");

  titleInput?.focus();

  form?.addEventListener(
    "submit",
    async (e) => {
      e.preventDefault();
      if (isSubmitting || isClosed) return;
      if (errorBox) errorBox.hidden = true;

      const title = (titleInput?.value || "").trim();
      const message = (msgInput?.value || "").trim();
      const category = catSelect?.value || allowedCategories[0];
      const channel = channelSelect?.value || "IN_APP";
      const schedRaw = (schedInput?.value || "").trim();
      const isBroadcast = Boolean(modeSelect && modeSelect.value === "broadcast");

      if (!title) {
        showError(errorBox, "Please enter a reminder title.");
        titleInput?.focus();
        return;
      }
      if (!message) {
        showError(errorBox, "Please enter a message.");
        msgInput?.focus();
        return;
      }

      const { iso: scheduledFor, error: schedError } = parseScheduledIso(schedRaw);
      if (schedError) {
        showError(errorBox, schedError);
        schedInput?.focus();
        return;
      }

      const payload = {
        title,
        message,
        category,
        channel,
        scheduledFor,
      };

      if (isBroadcast) {
        const bRole = (bRoleSelect?.value || "").trim() || null;
        const bVillage = (bVillageInput?.value || "").trim() || null;
        payload.broadcastTarget = {
          role: bRole,
          villageOrLocation: bVillage,
          allUsers: !bRole && !bVillage,
        };
      } else {
        const recipientId = (recipientSelect?.value || "").trim();
        if (!recipientId) {
          showError(errorBox, "Please select a recipient mother or patient.");
          recipientSelect?.focus();
          return;
        }
        payload.recipientId = recipientId;
      }

      isSubmitting = true;
      if (submitBtn) {
        submitBtn.disabled = true;
        submitBtn.textContent = "Sending...";
      }

      try {
        await notificationsClient.create(payload);
        if (isClosed) return;
        close();
        if (typeof onCreated === "function") {
          onCreated();
        }
      } catch (err) {
        if (isClosed) return;
        isSubmitting = false;
        showError(errorBox, getErrorMessage(err, "Could not create notification."));
        if (submitBtn) {
          submitBtn.disabled = false;
          submitBtn.textContent = "Send Notification";
        }
      }
    },
    { signal }
  );

  return { close };
}