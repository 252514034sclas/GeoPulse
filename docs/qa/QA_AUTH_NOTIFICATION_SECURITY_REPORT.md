# GeoPulse — Shared Authentication & Notification Security Audit Report

> **Audit Date:** 2026-12-07 | **Scope:** Phase 4 (Cross-Platform Notification Isolation) & Phase 7 (Shared Backend Security across FCM, Device Tokens, Forgot/Reset Password & Sessions)

---

## 1. Cross-Platform Notification Isolation (Phase 4 Matrix)

| Step | Scenario Tested | Status | Verified Result & Evidence |
|---|---|---|---|
| 1–4 | Farmer A vs Farmer B API isolation (`GET /notifications`, `POST /notifications/evaluate?field_id=...`) | **PASS** | Farmer A evaluation generated notice on `Field A (ID 13)`; Farmer B calling `/evaluate?field_id=13` received `403 Access denied: Field does not belong to authenticated farmer.` |
| 5–6 | Log Farmer A out -> Log Farmer B in on **same Android emulator** | **FAIL (`P0` LEAK)** | `POST /devices/unregister` set Farmer A's DB row `is_active = False` (`PASS`), and Farmer B login updated `user_id` to Farmer B (`PASS`). **HOWEVER:** `UserSession.clearSession()` never cleared in-memory `NotificationRepository.liveNotifications`, causing Farmer A's alerts (`Unsafe Spraying Conditions: QA FCM Field A`, `QA Logged-Out Private Alert`) to display inside Farmer B's notification sheet ([qa_fcm_09_farmer_b_inapp_leak.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_fcm_09_farmer_b_inapp_leak.png)). |
| 7–8 | Logged-out device push exposure | **FAIL (`P0/P1`)** | Dispatching push `0:1796612508113614%6df009686df00968` while signed out (`LoginActivity`) still rendered `"Confidential: QA FCM Field A needs urgent urea"` on Android tray (`qa_fcm_08c_logged_out_push_leak.png`). |
| 9–10 | Field-specific push + tap routing | **PASS (foreground/open) / PARTIAL (background)** | Tapping `"QA Background Weather Alert"` opened `Screen28Activity`; `MainActivity.kt:137-143` verifies `UserSession.isFieldOwned()` before selecting `FIELD_ID`! |
| Cross | Farmer A vs Web Push isolation | **NOT IMPLEMENTED (Web Push)** | Web uses polling REST API (`GET /notifications`) scoped strictly by bearer JWT `user.id`, cleared on `logout()` (`AuthContext.tsx:85-95`). No Web Push subscription exists. |

---

## 2. Shared Backend Security Matrix (Phase 7)

| Security Check | Method / Input | Status | Verified Evidence (`qa_fcm_pwd_backend_results.json`) |
|---|---|---|---|
| Missing Firebase Admin credentials | `FIREBASE_CREDENTIALS=""`, `FIREBASE_CREDENTIALS_JSON=""` | **PASS** | Safely entered `is_simulation_mode=True`, `credentials_configured=False`, `active_credential_source="NONE_SIMULATION"`. |
| Invalid Firebase JSON / missing key path | Bad JSON string / `C:\nonexistent_qa_firebase_key.json` | **PASS** | Safely captured `JSONDecodeError` / missing file in `credential_validation_error` without throwing or leaking secrets. |
| Invalid Android FCM token sent to real Firebase | Synthetic token via live `com-geopulse-app-1b5ef` | **FAIL (DB Deactivation Gap)** | Firebase HTTP v1 rejected token (`status="failed"`, `"The registration token is not a valid FCM registration token"`), yet `notification_scheduler.py:345` only deactivates `status=="unregistered"`, leaving permanent invalid tokens `is_active=True`. |
| Invalid browser token registration (`device_type="web"`) | `"invalid_browser_push_token_..."` | **FAIL** | Backend accepted `200 OK` (`is_active=True`) because `/devices/register` checks only `len >= 20` and no whitespace. |
| Malformed device token (`short`, spaces) | `"short"`, `"abc def ..."` | **PASS** | Rejected with `422 Unprocessable Entity`. |
| Unauthenticated notification / device requests | No `Authorization` header | **PASS** | `GET /notifications`, `POST /notifications/evaluate`, `POST /notifications/devices/register` all returned `401`. |
| Unauthorized device-token unregister | Farmer B attempts `unregister` on Farmer A token | **PASS** | Returned `{"status":"not_found"}`; did NOT deactivate Farmer A's token. |
| **Cross-user device-token reassignment / takeover** | Farmer B submits Farmer A's existing `fcm_token` to `/devices/register` | **NEEDS REVIEW / RISK** | `_refresh_device_record()` (`main.py:2109`) returns `200` and silently transfers `device.user_id` to Farmer B without invalidating Farmer A or requiring physical proof of device token change. (Expected on shared device, risky if a token string leaks.) |
| SMTP unavailable / connection refused | Unset env & `127.0.0.1:59999` closed port | **PASS** | Returned `DELIVERY_UNAVAILABLE` (`email_sent=False`) & `(False, "[WinError 10061]...")`. Never fabricated delivery. |
| **Forgot-password account enumeration** | Registered vs unregistered email with SMTP active (`main.py:276-302`) | **FAIL** | Registered email returns `status="SUCCESS", email_sent=true`; unknown email returns `status="REQUEST_ACCEPTED", email_sent=false`. |
| Invalid / tampered / expired / wrong-scope reset token | Tested on `POST /api/v1/auth/reset-password` | **PASS** | All rejected with `400 Invalid or expired password reset token.` |
| **Reset token replay (single-use enforcement)** | Same valid reset JWT submitted twice (`WEB-PWD-09`) | **FAIL (CRITICAL)** | Second submission returned **`200 PASSWORD_RESET`** and overwrote password (`login_reused_token_hijack_password=200`). |
| **Weak password policy** | `"password"` (6 chars) on `/reset-password` | **FAIL** | Accepted `200 PASSWORD_RESET`; only rejects `< 6` chars. |
| **Session revocation on password reset** | Old pre-reset bearer JWT hitting `GET /api/v1/auth/me` | **FAIL** | Returned `200 OK` after password change! `backend/main.py:319-321` updates `hashed_password` without bumping a `token_version` / invalidating active sessions. |
| Rate-limit exhaustion & concurrent resets | `7` concurrent `POST /forgot-password` calls | **PASS** | `[200, 200, 200, 200, 200, 429, 429]` enforced `5 req / 60s`. |
| Password storage hashing | `hash_password` (`auth_service.py:74-84`) | **PASS** | PBKDF2-HMAC-SHA256, `600,000` iterations, `16-byte` `os.urandom` salt. |
| PostgreSQL `notification_events.confidence` overflow (observed on prior Tamil QA run) | `evaluate` when irrigation deficit hits `agricultural_decision_engine.py:179` | **FAIL (`P0` DB)** | Writes 40-char `"Moderate (Weather & Soil Model Estimate)"` into `String(32)` (`models.py:255`), triggering PostgreSQL `HTTP 500` on irrigation alerts. |
