# GeoPulse — Android Firebase Cloud Messaging (FCM) QA Report

> **Audit Date:** 2026-12-07 | **Platform:** GeoPulse Android (`com.geopulse.app`, `minSdk=26`, `targetSdk=37`)  
> **Device Tested:** Android Emulator `Pixel_10_Pro` (`emulator-5554`, Google Play Services `26.45.31`) connected to isolated QA FastAPI (`127.0.0.1:8002` -> `adb reverse tcp:8000 tcp:8002`) & PostgreSQL `geopulse_qa_test`.  
> **Firebase Project:** `com-geopulse-app-1b5ef` (Live Firebase Admin SDK `6.9.0`, `is_simulation_mode = false`).  
> **Physical Device Testing:** No physical handset was tested during this run (`emulator-5554` only).

---

## 1. Android FCM Verdict: **FAIL (Conditional Delivery Works, Blocked by P0 Cross-User & Logged-Out Notification Leaks)**

Live Google Firebase HTTP v1 push notifications **genuinely deliver** to `emulator-5554` in foreground, background, and OS-killed states with working notification channels (`geopulse_*`) and tap deep linking. However, **two P0/P1 privacy & localization defects** prevent sign-off:
1. **`P0` Cross-Account Notification Leak (`AND-FCM-11`):** In-memory singleton `NotificationRepository.liveNotifications` is never cleared on logout or user switch, leaking Farmer A's private farm alerts into Farmer B's UI after login on the same device.
2. **`P0/P1` Logged-Out Private Push Exposure (`AND-FCM-14`):** `GeoPulseFirebaseMessagingService.onMessageReceived` does not verify active login state (`UserSession.isLoggedIn`), exposing private field notifications even when signed out.
3. **`P1` Background Client Localization Bypass (`AND-FCM-05`):** Because backend sends top-level `notification=messaging.Notification(...)`, Android's FCM SDK renders system tray banners directly when backgrounded, bypassing `onMessageReceived()` (so client-side `title_ta` / `message_ta` fallback and `NotificationRepository` persistence do not run until app sync).

---

## 2. Architecture & Channel Verification

- **Token Lifecycle (`MainActivity.kt:86-90`, `Screen7Activity.kt:77-81`, `GeoPulseFirebaseMessagingService.kt:67-135`):** Retrieves token from `FirebaseMessaging.getInstance().token`, defers backend upload while unauthenticated, registers upon entering `Screen7Activity`, deactivates via `POST /api/v1/notifications/devices/unregister` on Sign Out.
- **Live Verified Notification Channels (`dumpsys notification --noredact`):**
  - `geopulse_critical` (`IMPORTANCE_HIGH`, ID `4`, LED/vibrate) — Critical / SevereWeather
  - `geopulse_weather` (`IMPORTANCE_HIGH`, ID `4`, vibrate) — Weather / Spraying / WindAlert / Rain
  - `geopulse_irrigation` (`IMPORTANCE_DEFAULT`, ID `3`, vibrate) — Irrigation Reminders
  - `geopulse_crop_health` (`IMPORTANCE_DEFAULT`, ID `3`) — Crop Health Updates
  - `geopulse_agronomy` (`IMPORTANCE_DEFAULT`, ID `3`) — Farming Activity Reminders (Manifest default)
- **Android 13+ Runtime Permission (`POST_NOTIFICATIONS`):** Requested dynamically in both `MainActivity.kt:78-81` and `Screen7Activity.kt:69-72`, caught safely in `GeoPulseFirebaseMessagingService.kt:332-336`.

---

## 3. Android FCM Test Matrix (`AND-FCM-01` through `AND-FCM-14`)

| ID | Test Case | Status | Live Evidence & Observed Behavior |
|---|---|---|---|
| `AND-FCM-01` | Fresh app installation (`pm clear`) | **PASS** | `MainActivity` & `GeoPulseFCM` retrieved Play Services FCM token (`cGnwk_AoQJ...ODZzqw`) at `08:26:13.712` and cleanly deferred registration while unauthenticated. |
| `AND-FCM-02` | Authenticated device association | **PASS** | After Farmer A login (`qa_fcm_a_1796612092@geopulse.test`), `Screen7Activity` registered `cGnwk_AoQJ...ODZzqw` in PostgreSQL `device_tokens` (`device_id=7, user_id=19, is_active=True`). |
| `AND-FCM-03` | Token refresh | **NEEDS REVIEW** | `onNewToken` (`GeoPulseFirebaseMessagingService.kt:202-206`) & backend `_refresh_device_record` verified by code audit and backend API (`200`), though Play Services token rotation cannot be arbitrarily forced on emulator without waiting weeks or deleting GMS instance ID. |
| `AND-FCM-04` | App foreground push delivery | **PASS** | Sent live FCM HTTP v1 (`0:1796612342433274%6df009686df00968`, `geopulse_irrigation`, `field_id=13`). `onMessageReceived` logged at `08:28:38.820`; tray banner + in-app bell card rendered immediately ([qa_fcm_02_fg_tray.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_02_fg_tray.png), [qa_fcm_03_fg_inapp_bell.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_03_fg_inapp_bell.png)). |
| `AND-FCM-05` | App background tray delivery | **PARTIAL / FAIL (i18n)** | App in background (`NexusLauncher`): Firebase delivered `0:1796612359895998%6df009686df00968` to system tray ([qa_fcm_04_bg_tray.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_04_bg_tray.png)). **Gap:** `onMessageReceived` did NOT run (`logcat_onMessageReceived_in_bg=false`), bypassing client `title_ta` localization and local `NotificationRepository` caching. |
| `AND-FCM-06` | App closed normally (`am kill`) | **PASS (with OS caveat)** | After `HOME` + `am kill com.geopulse.app`, Firebase delivered `0:1796612376731673%6df009686df00968` (`geopulse_crop_health`) to tray ([qa_fcm_06_closed_app_tray.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_06_closed_app_tray.png)). **Limitation:** Android `force-stop` puts the package in `stopped=true` state where OS blocks FCM receivers until manual relaunch. |
| `AND-FCM-07` | Notification tapped routing | **PASS** | Tapping `"QA Background Weather Alert"` in shade routed `MainActivity` -> `Screen28Activity` (`Weather & Crop Warning Center`) with `Field A` context ([qa_fcm_05_tap_dest.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_05_tap_dest.png)). |
| `AND-FCM-08` | Permission denied (`POST_NOTIFICATIONS`) | **PASS** | Revoked `POST_NOTIFICATIONS`; live push `0:1796612395943508%6df009686df00968` produced **zero crashes** (`FATAL EXCEPTION=false`) and was suppressed from tray (`denied_tray_contains_new=false`). |
| `AND-FCM-09` | Invalid token handling | **FAIL (Backend Cleanup Gap)** | Firebase HTTP v1 rejected malformed synthetic token with `"The registration token is not a valid FCM registration token"` (`status="failed"`). **Bug:** `notification_scheduler.py:345` only deactivates `status == "unregistered"`, leaving malformed `"failed"` tokens `is_active=True` in DB. |
| `AND-FCM-10` | Logout device deactivation | **PASS** | Tapping `Sign Out` deactivated `device_tokens.is_active = False` in PostgreSQL and navigated to `LoginActivity` ([qa_fcm_08b_logged_out_screen.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_08b_logged_out_screen.png)). |
| `AND-FCM-11` | Login with Farmer B (isolation) | **FAIL (P0 SECURITY LEAK)** | After Farmer A logged out and Farmer B (`qa_fcm_b_...`) signed in on the same app process, opening the bell showed **Farmer A's private notifications** (`"Unsafe Spraying Conditions: QA FCM Field A"`, `"QA Logged-Out Private Alert"`) from un-cleared singleton `NotificationRepository.liveNotifications` ([qa_fcm_09_farmer_b_inapp_leak.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_09_farmer_b_inapp_leak.png)). |
| `AND-FCM-12` | Duplicate delivery control | **PARTIAL** | Backend `notification_scheduler` deduplicates scheduled events via `deduplication_key` and sets Android background `tag`. Foreground `displaySystemNotification` omits `.setTag()` (`notification_id.hashCode()` replaces identical IDs only). |
| `AND-FCM-13` | No network / offline recovery | **PASS** | Tested `svc wifi/data disable` ([qa_fcm_10_offline_state.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_10_offline_state.png)); no crash and connectivity restored cleanly. Note: pre-auth deferred token only retries on `Screen7Activity.onCreate` / `onNewToken`, not via WorkManager if device stays offline during login. |
| `AND-FCM-14` | Logged-out / expired session | **FAIL (Privacy Exposure)** | Sent push `0:1796612508113614%6df009686df00968` while user was logged out on `LoginActivity`. App posted `"Confidential: QA FCM Field A needs urgent urea"` directly to system tray and saved it into `NotificationRepository` ([qa_fcm_08c_logged_out_push_leak.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_08c_logged_out_push_leak.png)). |
