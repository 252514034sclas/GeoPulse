# GeoPulse — Web Push / Web FCM QA Report

> **Audit Date:** 2026-12-07 | **Target Repository:** `GeoPulse-Web` (`web/`)  
> **Browsers Verified:** Google Chrome (`chrome.exe --headless=new`) & Microsoft Edge (`msedge.exe --headless=new`) + Vitest (`18/18` passed in `GeoPulseWeb.test.tsx`).

---

## 1. Web FCM Verdict: **NOT IMPLEMENTED**

GeoPulse Web (`web/`) **does NOT implement Firebase Cloud Messaging, Web Push (VAPID), a service worker, or backend push-token registration**.
- **Code Evidence Confirmed:**
  1. [web/package.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/package.json): No `firebase` dependency, no `web-push` SDK.
  2. `web/public/`: Does **not exist** — zero `firebase-messaging-sw.js` or `sw.js` service worker files.
  3. [NotificationsSettingsPages.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/pages/NotificationsSettingsPages.tsx#L56-L63): Only uses the synchronous foreground browser Notification API (`new Notification("GeoPulse Field Alert", ...)`) when the user **clicks `"Check My Fields Now"`** (`evaluateMutation.onSuccess`) while the page is open.
  4. [NotificationsSettingsPages.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/pages/NotificationsSettingsPages.tsx#L173-L175) & [web/README.md](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/README.md#L100): Explicitly state *"Note: Desktop browser alerts work while GeoPulse Web is open. Closed-screen push alerts currently require the GeoPulse mobile app."*

**Distinction Enforced:** In-page toast / `new Notification()` on an interactive button click is **not** Web Push / Web FCM.

---

## 2. Web FCM & Browser Push Test Matrix (`WEB-FCM-01` through `WEB-FCM-14`)

| ID | Test Case | Status | Observed Evidence |
|---|---|---|---|
| `WEB-FCM-01` | Open website -> Firebase initialization | **NOT IMPLEMENTED** | Zero `firebase/app` or `firebase/messaging` SDK imports in `web/src/`. |
| `WEB-FCM-02` | Grant browser notification permission | **PASS (Local API only) / NOT IMPLEMENTED (Push)** | `NotificationsPage` calls `Notification.requestPermission()` (`NotificationsSettingsPages.tsx:100`), updating `browserPerm` UI state. No push subscription created. |
| `WEB-FCM-03` | Register Web Push / FCM token | **NOT IMPLEMENTED** | `web/src/` never calls `POST /api/v1/notifications/devices/register` (`0` matches in `web/src`). |
| `WEB-FCM-04` | Send test Web Push notification | **NOT IMPLEMENTED** | Backend has no VAPID (`pywebpush`) sender and Web has no `getToken(messaging, { vapidKey })` subscriber. |
| `WEB-FCM-05` | Website in foreground alert behavior | **PARTIAL (Manual Poll Only)** | `new Notification()` fires **only** after manually clicking `"Check My Fields Now"`, not from server-initiated push events. |
| `WEB-FCM-06` | Website in another background tab | **NOT IMPLEMENTED** | No `BroadcastChannel`, service worker, or `onMessage` push handler exists. |
| `WEB-FCM-07` | Website closed (closed-tab Web Push) | **NOT IMPLEMENTED** | Zero service worker (`sw.js` / `firebase-messaging-sw.js`); closed browser cannot receive push alerts. |
| `WEB-FCM-08` | Notification click -> opens page & field | **NOT IMPLEMENTED** | `new Notification(...)` at `NotificationsSettingsPages.tsx:58` sets no `onclick` handler or service worker `notificationclick` listener. |
| `WEB-FCM-09` | Permission denied explanation | **PARTIAL** | Displays `"Blocked in browser settings."` (`NotificationsSettingsPages.tsx:157`), though without step-by-step browser site-settings instructions or Tamil translation. |
| `WEB-FCM-10` | Web token refresh | **NOT IMPLEMENTED** | No Web Push token exists to refresh. |
| `WEB-FCM-11` | Logout revokes Web Push | **PASS (N/A Push) / Auth Clear Verified** | Auth logout clears local JWT token (`AuthContext.tsx:85-95`), stopping `/notifications` polling; no push subscription exists on backend. |
| `WEB-FCM-12` | Browser restart persistence | **NOT IMPLEMENTED** | No service worker subscription persists across browser restarts. |
| `WEB-FCM-13` | Service worker unavailable handling | **NOT IMPLEMENTED** | UI only checks `"Notification" in window` (`NotificationsSettingsPages.tsx:22,96`), not `"serviceWorker" in navigator` or `"PushManager" in window`. |
| `WEB-FCM-14` | Invalid/expired browser token backend handling | **FAIL (Backend Accepts Arbitrary `device_type="web"` Strings)** | Tested live: `POST /api/v1/notifications/devices/register` with `device_type="web"` and fake `invalid_browser_push_token_...` returned `200 OK` (`is_active: true`) without validating FCM/WebPush format. |

---

## 3. Production HTTPS & Configuration Audit Notes
- **HTTPS Requirement:** Browsers require a secure context (`https://`, or `http://localhost` / `http://127.0.0.1` in local dev) for `ServiceWorkerContainer` & `PushManager`. Currently Web runs over Vite HTTP dev without production HTTPS termination configured in repo runtime.
- **VAPID Public Key & Messaging SW:** Completely absent from `web/env.production.example` and `web/src/`.
