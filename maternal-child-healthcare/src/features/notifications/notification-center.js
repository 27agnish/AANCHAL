 import { escapeHtml } from "../auth/auth-client.js";
import { openCreateReminderModal } from "./create-reminder-modal.js";
import {
  CATEGORY_META,
  formatDateTime,
  formatDeliveryStatus,
  notificationsClient,
} from "./notifications-client.js";

function getErrorMessage(err, fallback) {
  if (typeof err === "string" && err.trim()) return err;
  if (err && typeof err.message === "string" && err.message.trim()) return err.message;
  return fallback;
}

export function renderNotificationCenter(container, { user, onUnreadCountChange } = {}) {
  if (!container) {
    throw new Error("renderNotificationCenter requires a valid DOM container.");
  }

  const state = {
    timeline: "all",
    category: "",
    unreadOnly: false,
    page: 1,
    loading: true,
    busyAction: false,
    items: [],
    unreadCount: 0,
    pagination: { page: 1, totalPages: 1, total: 0 },
    confirmDeleteId: null,
    error: null,
  };

  let fetchSeq = 0;
  let isDestroyed = false;
  let renderAbortController = new AbortController();

  const userRole = typeof user?.role === "string" ? user.role.trim() : "";
  const canCreate = ["ASHA", "DOCTOR", "ADMIN"].includes(userRole);
  const fullName = user?.fullName || "User";
  const locationLabel = user?.villageOrLocation || "Your area";

  function syncUnread(count) {
    const safeCount = Number.isFinite(Number(count)) && Number(count) > 0 ? Math.floor(Number(count)) : 0;
    state.unreadCount = safeCount;
    if (typeof onUnreadCountChange === "function") {
      onUnreadCountChange(safeCount);
    }
  }

  async function fetchAndRender() {
    if (isDestroyed || !container.isConnected) return;
    const currentSeq = ++fetchSeq;
    state.loading = true;
    state.error = null;
    render();

    try {
      const data = await notificationsClient.list({
        category: state.category,
        status: state.unreadOnly ? "unread" : "all",
        timeline: state.timeline,
        page: state.page,
        limit: 20,
      });
      if (isDestroyed || currentSeq !== fetchSeq) return;

      state.items = Array.isArray(data?.notifications) ? data.notifications : [];
      syncUnread(data?.unreadCount);

      const rawPagination = data?.pagination || {};
      const totalPages = Math.max(1, Number(rawPagination.totalPages) || 1);
      const currentPage = Math.min(totalPages, Math.max(1, Number(rawPagination.page) || state.page || 1));
      const total = Math.max(state.items.length, Number(rawPagination.total) || 0);

      state.page = currentPage;
      state.pagination = { page: currentPage, totalPages, total };
      state.loading = false;
      state.error = null;
      render();
    } catch (err) {
      if (isDestroyed || currentSeq !== fetchSeq) return;
      state.loading = false;
      state.error = getErrorMessage(err, "Could not load notifications.");
      render();
    }
  }

  async function runAction(actionFn, fallbackError) {
    if (isDestroyed || state.busyAction) return;
    state.busyAction = true;
    state.error = null;
    render();

    try {
      await actionFn();
      if (isDestroyed) return;
      state.busyAction = false;
      await fetchAndRender();
    } catch (err) {
      if (isDestroyed) return;
      state.busyAction = false;
      state.error = getErrorMessage(err, fallbackError);
      render();
    }
  }

  function render() {
    if (isDestroyed || !container.isConnected) return;

    renderAbortController.abort();
    renderAbortController = new AbortController();
    const { signal } = renderAbortController;

    const categoriesEntries = Object.entries(CATEGORY_META || {});
    const totalPages = Math.max(1, Number(state.pagination?.totalPages) || 1);
    const currentPage = Math.min(totalPages, Math.max(1, Number(state.page) || 1));

    container.innerHTML = `
      <div class="mch-card mch-card--wide">
        <div class="mch-row-between" style="margin-bottom: 14px;">
          <div>
            <h2 class="mch-title" style="margin: 0;">Health Notification Center</h2>
            <p class="mch-subtitle" style="margin: 4px 0 0;">
              <strong>${escapeHtml(String(state.unreadCount))}</strong> unread alert(s) for ${escapeHtml(fullName)}
              (${escapeHtml(locationLabel)})
            </p>
          </div>
          <div style="display:flex; gap: 8px; flex-wrap: wrap;">
            ${
              canCreate
                ? `<button
                     type="button"
                     id="mch-nc-create"
                     class="mch-btn mch-btn--blue mch-btn--sm"
                     ${state.busyAction ? "disabled" : ""}
                   >
                     + ${userRole === "ADMIN" ? "Send Reminder / Broadcast" : "Schedule Reminder"}
                   </button>`
                : ""
            }
            <button
              type="button"
              id="mch-nc-mark-all"
              class="mch-btn mch-btn--secondary mch-btn--sm"
              ${state.unreadCount === 0 || state.busyAction || state.loading ? "disabled" : ""}
            >
              Mark all as read
            </button>
          </div>
        </div>

        <div class="mch-row-between">
          <div class="mch-tabs" role="tablist" aria-label="Notification timeline">
            ${[
              { id: "all", label: "All" },
              { id: "upcoming", label: "Upcoming Reminders" },
              { id: "history", label: "History" },
            ]
              .map(
                (t) => `
              <button
                type="button"
                role="tab"
                class="mch-tab"
                data-timeline="${escapeHtml(t.id)}"
                aria-selected="${state.timeline === t.id}"
                ${state.busyAction ? "disabled" : ""}
              >${escapeHtml(t.label)}</button>`
              )
              .join("")}
          </div>

          <label class="mch-checkbox-label">
            <input
              type="checkbox"
              id="mch-nc-unread-toggle"
              ${state.unreadOnly ? "checked" : ""}
              ${state.busyAction ? "disabled" : ""}
            />
            <span>Unread only</span>
          </label>
        </div>

        <div class="mch-filter-pills" role="group" aria-label="Filter by category">
          <button
            type="button"
            class="mch-pill-btn"
            data-cat=""
            aria-pressed="${state.category === ""}"
            ${state.busyAction ? "disabled" : ""}
          >All Categories</button>
          ${categoriesEntries
            .map(([key, meta]) => {
              const safeMeta = meta || {};
              const iconPart = safeMeta.icon ? `${escapeHtml(safeMeta.icon)} ` : "";
              return `
            <button
              type="button"
              class="mch-pill-btn"
              data-cat="${escapeHtml(key)}"
              aria-pressed="${state.category === key}"
              ${state.busyAction ? "disabled" : ""}
            >${iconPart}${escapeHtml(safeMeta.label || key)}</button>`;
            })
            .join("")}
        </div>

        ${
          state.error
            ? `<div class="mch-banner mch-banner--error" role="alert">${escapeHtml(state.error)}</div>`
            : ""
        }

        ${
          state.loading
            ? `<div aria-busy="true">
                 <div class="mch-skeleton" style="height: 82px; margin-bottom: 12px;"></div>
                 <div class="mch-skeleton" style="height: 82px;"></div>
               </div>`
            : state.items.length === 0
            ? `<div class="mch-banner mch-banner--info">
                 No notifications match this filter right now.
               </div>`
            : state.items
                .map((item) => {
                  const categoryKey = String(item?.category || "");
                  const cat = (CATEGORY_META && CATEGORY_META[categoryKey]) || {
                    label: categoryKey || "Alert",
                    icon: "🔔",
                  };
                  const rawStatus =
                    typeof formatDeliveryStatus === "function"
                      ? formatDeliveryStatus(item?.deliveryChannel, item?.deliveryStatus) || {}
                      : {};
                  const statusClass = /^[a-zA-Z0-9_-]+$/.test(String(rawStatus.cssClass || ""))
                    ? String(rawStatus.cssClass)
                    : "mch-badge--cat";
                  const statusText = String(rawStatus.text || item?.deliveryStatus || "Pending");
                  const itemId = String(item?.id ?? "");
                  const isConfirming = state.confirmDeleteId !== null && state.confirmDeleteId === itemId;
                  const iconPart = cat.icon ? `${escapeHtml(cat.icon)} ` : "";

                  return `
                  <article class="mch-notif-card ${item?.isRead ? "" : "mch-notif-card--unread"}">
                    <div class="mch-row-between" style="margin-bottom: 8px;">
                      <div style="display:flex; gap: 6px; flex-wrap: wrap; align-items: center;">
                        ${!item?.isRead ? `<span class="mch-badge mch-badge--unread">New</span>` : ""}
                        <span class="mch-badge mch-badge--cat">${iconPart}${escapeHtml(cat.label || categoryKey)}</span>
                        <span class="mch-badge ${escapeHtml(statusClass)}">${escapeHtml(statusText)}</span>
                      </div>
                      <span class="mch-hint" style="margin:0;">
                        Created: ${escapeHtml(formatDateTime(item?.createdAt))}
                      </span>
                    </div>

                    <h3 style="margin: 0 0 6px; font-size: 1.05rem;">${escapeHtml(item?.title || "Notification")}</h3>
                    <p style="margin: 0 0 10px; font-size: 0.94rem; line-height: 1.5; color: var(--mch-text);">
                      ${escapeHtml(item?.message || "")}
                    </p>

                    <div class="mch-row-between">
                      <span class="mch-hint" style="margin:0;">
                        ${
                          item?.scheduledFor
                            ? `⏰ Scheduled for: <strong>${escapeHtml(formatDateTime(item.scheduledFor))}</strong>`
                            : `Source: ${escapeHtml(item?.source || "System")}`
                        }
                      </span>
                      <div style="display:flex; gap: 8px; flex-wrap: wrap;">
                        ${
                          !item?.isRead && itemId
                            ? `<button
                                type="button"
                                class="mch-btn mch-btn--primary mch-btn--sm mch-nc-read-one"
                                data-id="${escapeHtml(itemId)}"
                                ${state.busyAction ? "disabled" : ""}
                              >Mark as read</button>`
                            : ""
                        }
                        ${
                          itemId
                            ? isConfirming
                              ? `<button
                                  type="button"
                                  class="mch-btn mch-btn--danger mch-btn--sm mch-nc-confirm-del"
                                  data-id="${escapeHtml(itemId)}"
                                  ${state.busyAction ? "disabled" : ""}
                                >Confirm Delete</button>
                                <button
                                  type="button"
                                  class="mch-btn mch-btn--secondary mch-btn--sm mch-nc-cancel-del"
                                  ${state.busyAction ? "disabled" : ""}
                                >Keep</button>`
                              : `<button
                                  type="button"
                                  class="mch-btn mch-btn--secondary mch-btn--sm mch-nc-del"
                                  data-id="${escapeHtml(itemId)}"
                                  ${state.busyAction ? "disabled" : ""}
                                >Delete</button>`
                            : ""
                        }
                      </div>
                    </div>
                  </article>
                  `;
                })
                .join("")
        }

        ${
          !state.loading && totalPages > 1
            ? `
          <div class="mch-row-between" style="margin-top: 16px;">
            <span class="mch-hint" style="margin: 0;">
              Page ${escapeHtml(String(currentPage))} of ${escapeHtml(String(totalPages))}
            </span>
            <div style="display: flex; gap: 8px;">
              <button
                type="button"
                id="mch-nc-prev-page"
                class="mch-btn mch-btn--secondary mch-btn--sm"
                ${currentPage <= 1 || state.busyAction ? "disabled" : ""}
              >Previous</button>
              <button
                type="button"
                id="mch-nc-next-page"
                class="mch-btn mch-btn--secondary mch-btn--sm"
                ${currentPage >= totalPages || state.busyAction ? "disabled" : ""}
              >Next</button>
            </div>
          </div>
          `
            : ""
        }
      </div>
    `;

    container.querySelector("#mch-nc-create")?.addEventListener(
      "click",
      () => {
        if (state.busyAction) return;
        openCreateReminderModal({ user, onCreated: fetchAndRender });
      },
      { signal }
    );

    container.querySelector("#mch-nc-mark-all")?.addEventListener(
      "click",
      () => {
        runAction(
          () => notificationsClient.markAllAsRead(state.category || null),
          "Could not mark notifications as read."
        );
      },
      { signal }
    );

    container.querySelector("#mch-nc-unread-toggle")?.addEventListener(
      "change",
      (e) => {
        if (state.busyAction) return;
        state.unreadOnly = Boolean(e.target?.checked);
        state.page = 1;
        state.confirmDeleteId = null;
        fetchAndRender();
      },
      { signal }
    );

    container.querySelectorAll(".mch-tab").forEach((tab) => {
      tab.addEventListener(
        "click",
        () => {
          if (state.busyAction) return;
          state.timeline = tab.dataset.timeline || "all";
          state.page = 1;
          state.confirmDeleteId = null;
          fetchAndRender();
        },
        { signal }
      );
    });

    container.querySelectorAll(".mch-pill-btn").forEach((pill) => {
      pill.addEventListener(
        "click",
        () => {
          if (state.busyAction) return;
          state.category = pill.dataset.cat ?? "";
          state.page = 1;
          state.confirmDeleteId = null;
          fetchAndRender();
        },
        { signal }
      );
    });

    container.querySelectorAll(".mch-nc-read-one").forEach((btn) => {
      btn.addEventListener(
        "click",
        () => {
          const id = btn.dataset.id;
          if (!id) return;
          runAction(
            () => notificationsClient.markAsRead(id),
            "Could not mark notification as read."
          );
        },
        { signal }
      );
    });

    container.querySelectorAll(".mch-nc-del").forEach((btn) => {
      btn.addEventListener(
        "click",
        () => {
          if (state.busyAction) return;
          state.confirmDeleteId = btn.dataset.id || null;
          render();
        },
        { signal }
      );
    });

    container.querySelectorAll(".mch-nc-cancel-del").forEach((btn) => {
      btn.addEventListener(
        "click",
        () => {
          if (state.busyAction) return;
          state.confirmDeleteId = null;
          render();
        },
        { signal }
      );
    });

    container.querySelectorAll(".mch-nc-confirm-del").forEach((btn) => {
      btn.addEventListener(
        "click",
        () => {
          const id = btn.dataset.id;
          if (!id) return;
          runAction(async () => {
            await notificationsClient.remove(id);
            state.confirmDeleteId = null;
          }, "Could not delete notification.");
        },
        { signal }
      );
    });

    container.querySelector("#mch-nc-prev-page")?.addEventListener(
      "click",
      () => {
        if (state.busyAction || state.page <= 1) return;
        state.page -= 1;
        state.confirmDeleteId = null;
        fetchAndRender();
      },
      { signal }
    );

    container.querySelector("#mch-nc-next-page")?.addEventListener(
      "click",
      () => {
        if (state.busyAction || state.page >= totalPages) return;
        state.page += 1;
        state.confirmDeleteId = null;
        fetchAndRender();
      },
      { signal }
    );
  }

  fetchAndRender();

  return {
    refresh: fetchAndRender,
    destroy() {
      isDestroyed = true;
      renderAbortController.abort();
      container.innerHTML = "";
    },
  };
}