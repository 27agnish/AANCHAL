# Maternal & Child Healthcare — Auth & Smart Notifications Handoff

**Project:** Maternal and Child Healthcare (KIIT 4th Hackathon 2027 — *Viksit Bharat 2047*)  
**Module Owner:** Anilava (`auth` & `notifications`)  
**Isolation Guarantee:** All files live strictly inside `maternal-child-healthcare/`. Zero existing CycloneShield AI files or teammate scopes were modified.

---

## 1. Setup, Database Initialization, Seed & Test Commands

Run all commands from `c:\Users\KIIT\OneDrive\Desktop\Project\maternal-child-healthcare`:

```powershell
# 1. Optional: copy environment template
Copy-Item .env.example .env

# 2. Seed 4 demo users + 12 multi-category notifications (idempotent)
..\.venv\Scripts\python.exe seed_auth_notifications.py

# 3. Run automated verification suite (Auth + RBAC + Notifications + Seed)
..\.venv\Scripts\python.exe -m pytest -v

# 4. Start standalone Auth & Notifications API + UI Harness (http://127.0.0.1:8010)
..\.venv\Scripts\python.exe run_modules.py
```

---

## 2. Demo Credentials (`Patia, Bhubaneswar`)

| Role | Full Name | Mobile Number | Email | Password |
| :--- | :--- | :--- | :--- | :--- |
| `MOTHER` | Sunita Devi | `9876543210` | `sunita.mother@mch.local` | `Mother@123` |
| `ASHA` | Mamata Mohanty | `9876543211` | `mamata.asha@mch.local` | `Asha@1234` |
| `DOCTOR` | Dr. Subhashree Nayak | `9876543212` | `dr.nayak@mch.local` | `Doctor@123` |
| `ADMIN` | Ramesh Panda | `9876543213` | `admin.patia@mch.local` | `Admin@1234` |

> **Admin Setup Code (Dev Mode):** `KIIT-MCH-ADMIN-2027` (set `ADMIN_SETUP_CODE` in `.env` when `ENVIRONMENT=production`).

---

## 3. Complete File Manifest

### Shared Module Infrastructure
- `src/shared/config.py` — Environment configuration (`JWT_SECRET`, `ADMIN_SETUP_CODE`, `DOCTOR_INVITE_CODE`, Twilio/SMTP/FCM provider settings).
- `src/shared/schema.sql` — SQLite / SQL DDL for `users` and `notifications` tables (`updated_at` sync columns, `UNIQUE(recipient_id, dedupe_key)`).
- `src/shared/database.py` — SQLite connection singleton, schema auto-initializer, and UTC ISO-8601 helpers.
- `src/shared/responses.py` — Standardized `{ success, data, meta }` / `{ success, error: { code, message, details } }` envelope and FastAPI exception handlers.

### Module A: Authentication & RBAC (`src/modules/auth/` & `src/features/auth/`)
- `src/modules/auth/models.py` — `UserRole` enum, Pydantic DTOs, Indian mobile normalization (`^[6-9]\d{9}$`), full name, email, and password strength validators.
- `src/modules/auth/security.py` — Memory-hard `scrypt` password hashing, constant-time verification, 6-digit CSPRNG OTP, and SHA-256 OTP digest helpers.
- `src/modules/auth/jwt_service.py` — HS256 JWT signing/verification with `token_version` revocation support.
- `src/modules/auth/rate_limiter.py` — Sliding-window in-memory rate limiter (`429 TOO_MANY_ATTEMPTS`, 10 attempts / 15 min).
- `src/modules/auth/otp_provider.py` — Pluggable OTP adapter (`TwilioOtpProvider`, `SmtpOtpProvider`, and honest `MockOtpProvider`).
- `src/modules/auth/service.py` — `AuthService` (register, login, profile update, OTP forgot/reset password, admin user/caseload management).
- `src/modules/auth/dependencies.py` — `verify_auth` (`verifyAuth`) and `require_role` (`requireRole`) FastAPI dependencies.
- `src/modules/auth/router.py` — `/api/auth/*` endpoints (`register`, `login`, `me`, `logout`, `forgot-password`, `reset-password`, `admin/users`, `staff/mothers`).
- `src/features/auth/auth-client.js` — `AuthProvider` / `useAuth()` with safe `localStorage` caching (`mch_auth_session_v1`) and `isOfflineCachedSession` flag.
- `src/features/auth/login-form.js` — Rural-first `LoginForm` with Show/Hide password toggle and Remember Me.
- `src/features/auth/register-form.js` — `RegisterForm` with role selector cards, live password strength bar, and conditional invite code field.
- `src/features/auth/forgot-password-form.js` — Two-step mobile/email OTP reset flow.
- `src/features/auth/protected-route.js` — `ProtectedRoute` client guard with loading skeleton, login redirect, and `403` screen.

### Module B: Smart Notifications (`src/modules/notifications/` & `src/features/notifications/`)
- `src/modules/notifications/models.py` — All 8 `NotificationCategory` values, `NotificationSource`, `DeliveryChannel`, `DeliveryStatus`, and role category allowlists.
- `src/modules/notifications/delivery.py` — `DeliveryDispatcher` with `InAppChannelProvider`, `TwilioSmsProvider`, `SmtpEmailProvider`, `FcmPushProvider`, and honest `MockChannelProvider`.
- `src/modules/notifications/service.py` — `NotificationService` (`create_notification` / `createNotification`, `create_bulk_notifications` / `createBulkNotifications`, `get_unread_count` / `getUnreadCount`, `mark_as_read` / `markAsRead`, `admin_broadcast`, `list_notifications`).
- `src/modules/notifications/router.py` — `/api/notifications/*` endpoints (`GET`, `POST`, `PATCH /:id/read`, `PATCH /read-all`, `DELETE /:id`, `GET /admin/delivery-logs`).
- `src/features/notifications/notifications-client.js` — Notification API client and category/status helpers.
- `src/features/notifications/notification-bell.js` — Header `NotificationBell` with `99+` unread badge and 5-item popover.
- `src/features/notifications/notification-center.js` — Full `NotificationCenter` with timeline tabs, category filters, unread toggle, honest status badges, and safe delete.
- `src/features/notifications/create-reminder-modal.js` — Staff reminder & admin broadcast modal.

### Shared Styling, Harness, Seed & Tests
- `src/features/shared/mch-modules.css` — Healthcare design system (`#0D9488`, `#16A34A`, `#2563EB`, `>= 44px` tap targets).
- `src/features/sandbox.html` — Lightweight module verification harness served at `/`.
- `src/app.py` & `run_modules.py` — Minimal FastAPI server mounting only `/api/auth` and `/api/notifications`.
- `seed_auth_notifications.py` — Idempotent seed script.
- `tests/conftest.py`, `tests/test_auth.py`, `tests/test_notifications.py` — Automated pytest verification suite.

---

## 4. Teammate Integration Snippets (Copy-Paste Ready)

### For Ankur (Frontend App Shell, Dashboards & AI Risk Engine)

#### 1) Hydrate `AuthProvider`, Mount `<NotificationBell />` in Navbar & Guard Dashboard Routes
```html
<link rel="stylesheet" href="/features/shared/mch-modules.css" />
<header>
  <div id="navbar-bell-slot"></div>
</header>
<main id="dashboard-root"></main>

<script type="module">
  import { authClient } from "/features/auth/auth-client.js";
  import { renderProtectedRoute } from "/features/auth/protected-route.js";
  import { mountNotificationBell } from "/features/notifications/notification-bell.js";

  authClient.onUnauthenticated = () => { window.location.hash = "#/login"; };
  await authClient.hydrateSession();

  mountNotificationBell(document.getElementById("navbar-bell-slot"), {
    onOpenCenter: () => { window.location.hash = "#/notifications"; },
  });

  // Guard ASHA-only dashboard route
  renderProtectedRoute(document.getElementById("dashboard-root"), {
    allowedRoles: ["ASHA"],
    fallbackPath: "#/login",
    renderAuthorized: (container, { user, isOfflineCachedSession }) => {
      // Mount Ankur's ASHA Dashboard inside container
      console.log("Authorized user:", user.fullName, "offline:", isOfflineCachedSession);
    },
  });
</script>
```

#### 2) Trigger an AI High-Risk Pregnancy Alert from Python AI Engine
```python
from src.modules.notifications import (
    CreateNotificationInput,
    DeliveryChannel,
    NotificationCategory,
    NotificationService,
    NotificationSource,
)

result = NotificationService.create_notification(
    CreateNotificationInput(
        recipientId=mother_user_id,
        title="High-Risk Blood Pressure Alert",
        message="AI screening detected elevated BP. Please visit Patia PHC within 24 hours.",
        category=NotificationCategory.MATERNAL_CHECKUP,
        source=NotificationSource.AI_ENGINE,
        channel=DeliveryChannel.SMS,
        dedupeKey=f"ai-high-risk-bp-{mother_user_id}-{visit_date_iso}",
    )
)
```

---

### For Agnish (Core Healthcare APIs & Maps/Visit Routing Engine)

#### 1) Mount Auth & Notification Routers + Protect Backend Endpoints
```python
from fastapi import APIRouter, Depends
from src.modules.auth import UserRole, auth_router, require_role, verify_auth
from src.modules.notifications import (
    CreateNotificationInput,
    DeliveryChannel,
    NotificationCategory,
    NotificationService,
    NotificationSource,
    notifications_router,
)
from src.shared.responses import register_exception_handlers

# In main FastAPI app:
register_exception_handlers(app)
app.include_router(auth_router)
app.include_router(notifications_router)

# In Agnish's routing router:
routing_router = APIRouter(prefix="/api/routes", tags=["Visit Routing"])

@routing_router.post("/assign")
def assign_asha_visit_route(
    asha_id: str,
    route_date: str,
    current_user=Depends(require_role([UserRole.ASHA, UserRole.DOCTOR, UserRole.ADMIN])),
):
    NotificationService.create_notification(
        CreateNotificationInput(
            recipientId=asha_id,
            senderId=current_user["id"],
            title="New Home-Visit Route Assigned",
            message=f"Your optimized visit route for {route_date} is ready.",
            category=NotificationCategory.ASHA_TASK,
            source=NotificationSource.ROUTING,
            channel=DeliveryChannel.PUSH,
            dedupeKey=f"route-assigned-{asha_id}-{route_date}",
        )
    )
    return {"assigned": True}
```

---

### For Debmallya (Offline IndexedDB Sync Layer & Core Database Migrations)

#### 1) Merge `User` & `Notification` Schema into Primary Migration
Include `src/shared/schema.sql` verbatim in the primary migration (both tables use UUID `id` primary keys, `created_at` / `updated_at` ISO-8601 UTC timestamps, and `UNIQUE(recipient_id, dedupe_key)` on `notifications`).

#### 2) Respect `isOfflineCachedSession` During Background Sync
```javascript
import { useAuth } from "/features/auth/auth-client.js";

export async function runBackgroundSync() {
  const { user, isOfflineCachedSession } = useAuth().getState();
  if (!user) return;

  if (!navigator.onLine || isOfflineCachedSession) {
    // Queue mutations in IndexedDB only; do not push privileged server requests
    // until AuthProvider confirms a live online /api/auth/me session.
    return;
  }

  // Re-verify live session before flushing queued offline mutations
  const refreshed = await useAuth().hydrateSession();
  if (!refreshed.user || refreshed.isOfflineCachedSession) return;

  // Flush IndexedDB queue to Agnish's /api/* endpoints...
}
```
