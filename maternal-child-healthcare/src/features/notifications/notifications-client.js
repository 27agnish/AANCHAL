 import { authClient } from "../auth/auth-client.js";

export const CATEGORY_META = {
  PREGNANCY_CHECKUP: { label: "Pregnancy Checkup", icon: "🤰" },
  CHILD_VACCINATION: { label: "Child Vaccination", icon: "💉" },
  MATERNAL_CHECKUP: { label: "Maternal Checkup", icon: "🩺" },
  MEDICINE_REMINDER: { label: "Medicine Reminder", icon: "💊" },
  DOCTOR_APPOINTMENT: { label: "Doctor Appointment", icon: "🏥" },
  CHILD_GROWTH: { label: "Child Growth", icon: "📈" },
  HEALTH_ANNOUNCEMENT: { label: "Announcement", icon: "📢" },
  ASHA_TASK: { label: "ASHA Task", icon: "📋" },
};

function normalizeChannel(channel) {
  const value = String(channel ?? "").trim().toUpperCase();
  return value || "IN_APP";
}

function normalizeStatus(status) {
  return String(status ?? "").trim().toUpperCase();
}

function requireValidId(id, actionName) {
  const normalized = String(id ?? "").trim();
  if (!normalized) {
    throw new Error(`notificationsClient.${actionName} requires a valid notification ID.`);
  }
  return normalized;
}

function toPositiveInt(value, fallback) {
  const num = Number(value);
  return Number.isFinite(num) && num >= 1 ? Math.floor(num) : fallback;
}

export function formatDeliveryStatus(channel, status) {
  const safeChannel = normalizeChannel(channel);
  const safeStatus = normalizeStatus(status);

  if (safeStatus === "FAILED") {
    return { text: `${safeChannel} Failed`, cssClass: "mch-badge--failed" };
  }
  if (safeStatus === "PENDING") {
    return { text: `${safeChannel} Pending`, cssClass: "mch-badge--mock" };
  }
  if (safeStatus === "MOCK_DELIVERED") {
    return { text: `Mock ${safeChannel}`, cssClass: "mch-badge--mock" };
  }
  return {
    text: safeChannel === "IN_APP" ? "In-App" : `${safeChannel} Sent`,
    cssClass: "mch-badge--delivered",
  };
}

export function formatDateTime(iso) {
  if (!iso) return "";
  try {
    const parsed = iso instanceof Date ? iso : new Date(iso);
    if (Number.isNaN(parsed.getTime())) {
      return typeof iso === "string" ? iso : "";
    }
    return parsed.toLocaleString("en-IN", {
      day: "2-digit",
      month: "short",
      year: "numeric",
      hour: "2-digit",
      minute: "2-digit",
    });
  } catch {
    return typeof iso === "string" ? iso : "";
  }
}

export const notificationsClient = {
  async list({ category = "", status = "all", timeline = "all", page = 1, limit = 20 } = {}) {
    const safePage = toPositiveInt(page, 1);
    const safeLimit = Math.min(100, toPositiveInt(limit, 20));
    const safeStatus = String(status || "all").trim() || "all";
    const safeTimeline = String(timeline || "all").trim() || "all";
    const safeCategory = String(category || "").trim();

    const params = new URLSearchParams({
      status: safeStatus,
      timeline: safeTimeline,
      page: String(safePage),
      limit: String(safeLimit),
    });
    if (safeCategory) {
      params.set("category", safeCategory);
    }

    const res = await authClient.request(`/api/notifications?${params.toString()}`, {
      method: "GET",
    });
    const data = res?.data ?? res ?? {};
    const notifications = Array.isArray(data.notifications) ? data.notifications : [];
    const unreadCount =
      Number.isFinite(Number(data.unreadCount)) && Number(data.unreadCount) > 0
        ? Math.floor(Number(data.unreadCount))
        : 0;
    const rawPagination = data.pagination || {};
    const totalPages = Math.max(1, toPositiveInt(rawPagination.totalPages, 1));
    const currentPage = Math.min(totalPages, toPositiveInt(rawPagination.page, safePage));
    const total =
      Number.isFinite(Number(rawPagination.total)) && Number(rawPagination.total) >= 0
        ? Math.floor(Number(rawPagination.total))
        : notifications.length;

    return {
      ...data,
      notifications,
      unreadCount,
      pagination: {
        ...rawPagination,
        page: currentPage,
        totalPages,
        total,
      },
    };
  },

  async create(payload) {
    if (!payload || typeof payload !== "object") {
      throw new Error("notificationsClient.create requires a payload object.");
    }
    const res = await authClient.request("/api/notifications", {
      method: "POST",
      body: JSON.stringify(payload),
    });
    return res?.data ?? res ?? {};
  },

  async markAsRead(id) {
    const validId = requireValidId(id, "markAsRead");
    const res = await authClient.request(`/api/notifications/${encodeURIComponent(validId)}/read`, {
      method: "PATCH",
    });
    return res?.data ?? res ?? {};
  },

  async markAllAsRead(category = null) {
    const normalizedCategory = category ? String(category).trim() || null : null;
    const res = await authClient.request("/api/notifications/read-all", {
      method: "PATCH",
      body: JSON.stringify({ category: normalizedCategory }),
    });
    return res?.data ?? res ?? {};
  },

  async remove(id) {
    const validId = requireValidId(id, "remove");
    const res = await authClient.request(`/api/notifications/${encodeURIComponent(validId)}`, {
      method: "DELETE",
    });
    return res?.data ?? res ?? {};
  },

  async listMothers() {
    const res = await authClient.request("/api/auth/staff/mothers", { method: "GET" });
    const users = res?.data?.users ?? res?.users ?? [];
    return Array.isArray(users) ? users : [];
  },
};