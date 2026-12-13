 import { escapeHtml } from "../auth/auth-client.js";
import { CATEGORY_META, formatDateTime, notificationsClient } from "./notifications-client.js";

/**
 * Header Notification Bell with live unread badge (99+ cap) and 5-item popover preview.
 */
export function mountNotificationBell(container, { onOpenCenter, onUnreadSync } = {}) {
  if (!container) {
    throw new Error("mountNotificationBell requires a valid DOM container.");
  }

  let isOpen = false;
  let isLoading = false;
  let unreadCount = 0;
  let recentItems = [];
  let refreshSeq = 0;
  let isDestroyed = false;
  let renderAbortController = new AbortController();
  const rootAbortController = new AbortController();
  const markingIds = new Set();

  function normalizeCount(value) {
    const num = Number(value);
    return Number.isFinite(num) && num > 0 ? Math.floor(num) : 0;
  }

  function formatBadge(count) {
    const safeCount = normalizeCount(count);
    if (safeCount <= 0) return "";
    return safeCount > 99 ? "99+" : String(safeCount);
  }

  function render() {
    if (isDestroyed || !container.isConnected) return;

    renderAbortController.abort();
    renderAbortController = new AbortController();
    const { signal } = renderAbortController;

    const safeUnread = normalizeCount(unreadCount);
    const badgeText = formatBadge(safeUnread);

    container.innerHTML = `
      <div class="mch-bell-wrap">
        <button
          type="button"
          id="mch-bell-trigger"
          class="mch-bell-btn"
          aria-label="Notifications (${safeUnread} unread)"
          aria-expanded="${isOpen}"
          aria-haspopup="dialog"
        >
          <span aria-hidden="true" style="font-size: 1.2rem;">🔔</span>
          ${
            badgeText
              ? `<span class="mch-bell-badge" data-testid="unread-badge">${escapeHtml(badgeText)}</span>`
              : ""
          }
        </button>

        ${
          isOpen
            ? `
          <div class="mch-bell-popover" role="dialog" aria-label="Recent notifications">
            <div class="mch-row-between" style="margin-bottom: 10px;">
              <strong>Recent Alerts (${safeUnread} unread)</strong>
              <button type="button" id="mch-bell-close" class="mch-link-btn" style="min-height:32px;">Close</button>
            </div>
            ${
              isLoading && recentItems.length === 0
                ? `<p class="mch-hint" style="margin: 12px 0;">Loading alerts...</p>`
                : recentItems.length === 0
                ? `<p class="mch-hint" style="margin: 12px 0;">You have no notifications yet.</p>`
                : recentItems
                    .map((item) => {
                      const categoryKey = String(item?.category || "");
                      const meta = (CATEGORY_META && CATEGORY_META[categoryKey]) || {
                        label: categoryKey || "Alert",
                        icon: "🔔",
                      };
                      const rawMessage = String(item?.message ?? "");
                      const preview =
                        rawMessage.length > 90 ? `${rawMessage.slice(0, 90)}...` : rawMessage;
                      const itemId = String(item?.id ?? "");
                      const isMarking = markingIds.has(itemId);

                      return `
                      <div class="mch-popover-item ${item?.isRead ? "" : "mch-popover-item--unread"}">
                        <div class="mch-row-between" style="margin-bottom: 4px;">
                          <span style="font-size:0.78rem; font-weight:700; color:var(--mch-teal-dark);">
                            ${escapeHtml(meta.icon || "🔔")} ${escapeHtml(meta.label || categoryKey)}
                          </span>
                          <span style="font-size:0.74rem; color:var(--mch-text-muted);">
                            ${escapeHtml(formatDateTime(item?.createdAt))}
                          </span>
                        </div>
                        <div style="font-weight: 600; font-size: 0.9rem;">${escapeHtml(item?.title || "Notification")}</div>
                        <div style="font-size: 0.82rem; color: var(--mch-text-muted); margin-top: 2px;">
                          ${escapeHtml(preview)}
                        </div>
                        ${
                          !item?.isRead && itemId
                            ? `<button
                                type="button"
                                class="mch-link-btn mch-bell-mark-read"
                                data-id="${escapeHtml(itemId)}"
                                ${isMarking ? "disabled" : ""}
                                style="min-height: 32px; padding-left: 0; font-size: 0.8rem;"
                              >${isMarking ? "Marking..." : "Mark read"}</button>`
                            : ""
                        }
                      </div>
                    `;
                    })
                    .join("")
            }
            <button type="button" id="mch-bell-view-all" class="mch-btn mch-btn--primary mch-btn--block mch-btn--sm">
              View all notifications
            </button>
          </div>
          `
            : ""
        }
      </div>
    `;

    container.querySelector("#mch-bell-trigger")?.addEventListener(
      "click",
      () => {
        isOpen = !isOpen;
        render();
        if (isOpen) {
          refresh();
        }
      },
      { signal }
    );

    if (isOpen) {
      container.querySelector("#mch-bell-close")?.addEventListener(
        "click",
        () => {
          isOpen = false;
          render();
          container.querySelector("#mch-bell-trigger")?.focus();
        },
        { signal }
      );

      container.querySelector("#mch-bell-view-all")?.addEventListener(
        "click",
        () => {
          isOpen = false;
          render();
          if (typeof onOpenCenter === "function") onOpenCenter();
        },
        { signal }
      );

      container.querySelectorAll(".mch-bell-mark-read").forEach((btn) => {
        btn.addEventListener(
          "click",
          async () => {
            const id = btn.dataset.id;
            if (!id || markingIds.has(id)) return;
            markingIds.add(id);
            render();

            try {
              await notificationsClient.markAsRead(id);
              if (isDestroyed) return;
              recentItems = recentItems.map((item) =>
                String(item?.id) === id ? { ...item, isRead: true } : item
              );
              unreadCount = Math.max(0, normalizeCount(unreadCount) - 1);
              if (typeof onUnreadSync === "function") onUnreadSync(unreadCount);
              await refresh();
            } catch {
              // Keep state consistent if markAsRead fails
            } finally {
              markingIds.delete(id);
              if (!isDestroyed) render();
            }
          },
          { signal }
        );
      });
    }
  }

  async function refresh() {
    if (isDestroyed) return;
    const currentSeq = ++refreshSeq;
    isLoading = true;
    if (isOpen && recentItems.length === 0) {
      render();
    }

    try {
      const data = await notificationsClient.list({ limit: 5, page: 1 });
      if (isDestroyed || currentSeq !== refreshSeq) return;

      unreadCount = normalizeCount(data?.unreadCount);
      recentItems = Array.isArray(data?.notifications) ? data.notifications : [];
      isLoading = false;
      render();

      if (typeof onUnreadSync === "function") {
        onUnreadSync(unreadCount);
      }
    } catch {
      if (isDestroyed || currentSeq !== refreshSeq) return;
      isLoading = false;
      render();
    }
  }

  if (typeof document !== "undefined") {
    document.addEventListener(
      "click",
      (e) => {
        if (!isOpen || isDestroyed) return;
        if (!container.contains(e.target)) {
          isOpen = false;
          render();
        }
      },
      { signal: rootAbortController.signal }
    );

    document.addEventListener(
      "keydown",
      (e) => {
        if (e.key === "Escape" && isOpen && !isDestroyed) {
          isOpen = false;
          render();
          container.querySelector("#mch-bell-trigger")?.focus();
        }
      },
      { signal: rootAbortController.signal }
    );
  }

  render();
  refresh();

  return {
    refresh,
    setUnreadCount(n) {
      unreadCount = normalizeCount(n);
      render();
    },
    destroy() {
      isDestroyed = true;
      renderAbortController.abort();
      rootAbortController.abort();
      container.innerHTML = "";
    },
  };
}