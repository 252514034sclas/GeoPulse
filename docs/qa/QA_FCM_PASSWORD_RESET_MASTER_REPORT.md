# GeoPulse — FCM & Forgot Password Master QA Audit Report

> **Audit Date:** 2026-12-07 | **Auditor:** Independent QA Engineer  
> **Repositories Audited:** `GeoPulse` (`app/`, `backend/`) and `GeoPulse-Web` (`web/`)  
> **Evidence Archive:** `C:\Users\SCAD LAB\.gemini\antigravity\brain\6c5c0eea-ae91-4d92-be0b-8b3cc702481a\fcm_pwd_evidence\` (`15` live screenshots) & `scratch/qa_fcm_pwd_backend_results.json`, `qa_android_fcm_live_results.json`, `qa_android_fcm_isolation_results.json`, `qa_android_pwd_results.json`.  
> **Execution Rule Compliance:** Zero production code modified during this baseline audit; frozen `v1.0.0-rc1` tag and release APK untouched; no fake SMTP or mocked FCM deliveries counted as live proof.

---

## 1. Separate Capability Verdicts (Executive Determination)

| Capability | Final Verdict | Why (Exact Evidence Summary) |
|---|---|---|
| **1. Android FCM** | **FAIL (Delivery Works, P0 Isolation Bugs)** | Real Firebase HTTP v1 (`com-geopulse-app-1b5ef`) delivered live notifications to `Pixel_10_Pro` (`emulator-5554`) in foreground, background, and `am kill` states with working channels & tap routing. **Fails acceptance** due to **P0 in-memory cross-user leak (`AND-FCM-11`)**, **logged-out tray exposure (`AND-FCM-14`)**, background `onMessageReceived` Tamil bypass (`AND-FCM-05`), uncleaned `failed` invalid tokens (`AND-FCM-09`), and PostgreSQL `VARCHAR(32)` crash on irrigation notifications (`TAM-001`). Physical phone hardware not attached/tested (`NOT TESTED`). |
| **2. Web FCM (Web Push)** | **NOT IMPLEMENTED** | Zero `firebase` JS SDK, zero service worker (`sw.js` / `firebase-messaging-sw.js`), zero VAPID key config, zero Web device registration calls. Only synchronous foreground `new Notification()` on manual button click exists while tab is open (`NotificationsSettingsPages.tsx:58`). |
| **3. Android Password Reset** | **FAIL / INCOMPLETE** | `ForgotPasswordActivity` submits `/auth/forgot-password`, handles offline cleanly, and truthfully displays `DELIVERY_UNAVAILABLE` when SMTP is unset. **Fails end-to-end** because SMTP is unconfigured (`BLOCKED`), **no reset screen or deep link exists in Android or Web (`NOT IMPLEMENTED`)**, and backend reset tokens are **reusable (`FAIL`)**. |
| **4. Web Password Reset** | **FAIL / INCOMPLETE** | `ForgotPasswordPage` renders cleanly in Chrome & Edge and honestly reports `DELIVERY_UNAVAILABLE`. **Fails end-to-end** because `/reset-password` route does not exist (`App.tsx` redirects to `/login`; backend `/reset-password` `GET` returns `404`), SMTP is unconfigured (`BLOCKED`), backend reset tokens are **reusable (`FAIL`)**, weak 6-char `"password"` passes (`FAIL`), old JWTs stay active (`FAIL`), and `main.py` leaks account existence when SMTP is enabled (`FAIL`). |

---

## 2. Shared Infrastructure Confirmation

- Android (`app/`) and Web (`web/`) **share the exact same FastAPI authentication and notification backend** (`/api/v1/auth/register`, `/login`, `/logout`, `/forgot-password`, `/reset-password`, `/api/v1/notifications*`, `/api/v1/notifications/devices/*`).
- Android registers real FCM device tokens via `GeoPulseFirebaseMessagingService` -> PostgreSQL `device_tokens`; Web polls `/api/v1/notifications` only and registers nothing.
- Existing automated suites executed read-only cleanly during audit:
  - Backend FCM & Security unit suite (`test_fcm_notifications.py`, `test_fcm_real_integration.py`, `test_final_release_security.py`): **`25` tests ran, `25` passed (`16.006s`)** (SQLite + mocked HTTP v1 / disabled SMTP).
  - Web Vitest suite (`GeoPulseWeb.test.tsx`): **`18` tests ran, `18` passed (`944ms`)**.

---

## 3. Real Delivery & Audit Evidence Summary (Phase 8)

- **Firebase Project:** `com-geopulse-app-1b5ef` (Admin SDK `6.9.0`, `is_simulation_mode: false`)
- **Emulator Device (`emulator-5554`, Google Play Services `26.45.31`):** Masked Token `cGnwk_AoQJ...ODZzqw` (`device_id=7`, initially `user_id=19` Farmer A -> deactivated on Sign Out -> reassigned to `user_id=20` Farmer B)
- **Live Firebase Message IDs Confirmed on Tray:**
  - Foreground (`geopulse_irrigation`): `projects/com-geopulse-app-1b5ef/messages/0:1796612342433274%6df009686df00968` (`2026-12-07 08:28 IST`)
  - Background (`geopulse_weather`): `projects/com-geopulse-app-1b5ef/messages/0:1796612359895998%6df009686df00968` (`2026-12-07 08:29 IST`) -> Tap opened `Screen28Activity`
  - App closed via `am kill` (`geopulse_crop_health`): `projects/com-geopulse-app-1b5ef/messages/0:1796612376731673%6df009686df00968` (`2026-12-07 08:29 IST`)
  - Permission denied (`POST_NOTIFICATIONS` revoked): `0:1796612395943508%6df009686df00968` -> gracefully suppressed without crash
  - Logged-out tray exposure (`LoginActivity` active): `0:1796612508113614%6df009686df00968` -> **FAIL** leaked `"Confidential: QA FCM Field A needs urgent urea"` to tray & `NotificationRepository`
- **Password Reset Live Timestamps (`2026-12-07 08:24–08:33 IST`):**
  - `POST /api/v1/auth/forgot-password` (Android & API): `200 {"status": "DELIVERY_UNAVAILABLE", "email_sent": false}` (honest disclosure; SMTP unset in `.env`)
  - Ephemeral closed-port SMTP failure (`127.0.0.1:59999`): `(False, "[WinError 10061]...")`
  - `POST /api/v1/auth/reset-password` replay test: **1st & 2nd reuse of same token both returned `200 PASSWORD_RESET`** (`login_reused_token_hijack_password=200`); `pre_reset_bearer_still_valid_status=200`.

---

## 4. Prioritized Defect & Fix Proposals (Awaiting User Approval Before Implementation)

1. **`P0` Fix Android Cross-User & Logged-Out Notification Leak (`AND-FCM-11`, `AND-FCM-14`):**
   - Clear `NotificationRepository.liveNotifications` + user-scoped `read_notification_ids` inside `UserSession.clearSession()` and cancel GeoPulse tray notifications (`NotificationManagerCompat.from(ctx).cancelAll()`) on logout.
   - Guard `GeoPulseFirebaseMessagingService.onMessageReceived` with `if (!UserSession.isLoggedIn(applicationContext)) return`.
2. **`P0` Make Password-Reset Tokens Single-Use, Hashed, Non-Enumerating & Session-Revoking (`WEB-PWD-02/03/09/15`, `AND-PWD-09/12`):**
   - Create a DB `password_reset_tokens` table storing `token_hash` (SHA-256 of `secrets.token_urlsafe(32)`), `expires_at` (e.g., `15–30 min`), `used_at`, and `user_id`; invalidate prior unused tokens per user on new request, atomically mark `used_at` on reset, increment `user.token_version` to revoke old sessions, unify `/forgot-password` JSON response when SMTP is enabled (removing `email_sent: true vs false` enumeration), enforce stronger password policy, and normalize `claims["sub"]` case.
3. **`P0/P1` Build Actual `/reset-password` Web Route & Android Reset Flow / App Link (`WEB-PWD-05`, `AND-PWD-04/05`):**
   - Add `<Route path="/reset-password" element={<ResetPasswordPage />} />` in `web/src/App.tsx` (with password + confirm password validation calling `POST /api/v1/auth/reset-password`), update `PASSWORD_RESET_URL_BASE` to the Web `/reset-password` URL, and optionally add Android App Link handling in `ForgotPasswordActivity`.
4. **`P1` Fix FCM Background Tamil Delivery & Invalid Token Cleanup (`AND-FCM-05`, `AND-FCM-09`, `TAM-001`):**
   - Either send `data`-only FCM payloads to Android (so `onMessageReceived` always builds localized tray & persists to `NotificationRepository`) OR sync background notifications on `Screen28Activity`/`Screen7Activity` open and send localized `title`/`body` strictly per DB `user.preferred_language`.
   - Deactivate permanently malformed/invalid device tokens (`status == "failed"` with permanent FCM error codes like `invalid-argument` / `unregistered`) in `notification_scheduler.py`, and widen `NotificationEventModel.confidence` from `String(32)` to `String(80)`.
5. **`P1/Optional` Implement Web Push (if required by product scope):**
   - Add Firebase Web Messaging or native VAPID Push (`pywebpush` + `web/public/sw.js` + `VITE_VAPID_PUBLIC_KEY`) behind HTTPS if closed-tab browser push is desired.

---

## 5. Companion Detailed Reports
- [QA_FCM_ANDROID_REPORT.md](./QA_FCM_ANDROID_REPORT.md)
- [QA_FCM_WEB_REPORT.md](./QA_FCM_WEB_REPORT.md)
- [QA_FORGOT_PASSWORD_ANDROID_REPORT.md](./QA_FORGOT_PASSWORD_ANDROID_REPORT.md)
- [QA_FORGOT_PASSWORD_WEB_REPORT.md](./QA_FORGOT_PASSWORD_WEB_REPORT.md)
- [QA_AUTH_NOTIFICATION_SECURITY_REPORT.md](./QA_AUTH_NOTIFICATION_SECURITY_REPORT.md)
