# GeoPulse — Google Cloud API Error Investigation, FCM Repair & API Cleanup Audit

**Firebase / Google Cloud Project ID:** `com-geopulse-app-1b5ef`  
**Firebase Project Number:** `778573362646`  
**Android Package:** `com.geopulse.app`  
**Audit Date:** 2026-12-07  
**Preserved Baseline Verification:**  
- Frozen tag `v1.0.0-rc1`: `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` (unchanged)  
- Release APK (`app/build/outputs/apk/release/app-release.apk`) SHA-256: `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (unchanged)

---

## 1. Executive Summary

- **FCM 100% Error Root Cause:** The 96 `Firebase Cloud Messaging API` errors (`100%` error rate in Google Cloud Console) were **not** caused by invalid Firebase credentials, project mismatch, IAM permissions, or a broken FCM backend integration. Both Android ([app/google-services.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/google-services.json)) and the Admin SDK credentials (`FIREBASE_CREDENTIALS` pointing outside the repository to `firebase-admin.json`) target the identical project `com-geopulse-app-1b5ef`, and real FCM HTTP v1 pushes succeed with `HTTP 200`.
- **Why 100% Errors Repeated:**
  1. Earlier runs of [backend/test_fcm_notifications.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/test_fcm_notifications.py) connected to the active PostgreSQL database (`geopulse_db`) with `FIREBASE_CREDENTIALS` enabled and persisted synthetic malformed device tokens (`fcm_test_token_pixel...`, `fcm_test_token_farme...`) as `is_active = True`.
  2. When live notifications or scheduler runs fired against `geopulse_db`, Firebase Admin rejected those malformed tokens with `InvalidArgumentError` (`INVALID_ARGUMENT`, `HTTP 400`).
  3. Previously, [backend/services/fcm_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/fcm_service.py) returned `status="failed"` without classifying `HTTP 400 InvalidArgumentError` as a permanent invalid token, and [backend/services/notification_scheduler.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/notification_scheduler.py) only deactivated `status == "unregistered"`. As a result, broken test tokens stayed active in PostgreSQL and repeatedly generated `HTTP 400` errors on subsequent runs.
- **Repairs Completed & Verified:**
  - Updated `fcm_service.py` and `notification_scheduler.py` to classify permanent token failures (`404 UnregisteredError`/`NotFoundError`, `403 SenderIdMismatchError`, `400 InvalidArgumentError`) vs non-deactivating auth/permission errors (`401`, `403 PermissionDeniedError`) vs bounded transient retries (`429`, `500`, `503`, `504`), mask tokens/hide message bodies in logs, and immediately deactivate bad/unregistered tokens (`is_active = False`).
  - Patched `test_fcm_notifications.py` to run under `is_simulation_mode -> True` so unit tests never transmit dummy tokens to `fcm.googleapis.com`.
  - Fixed Android logged-out/cross-user notification leaks by clearing local notifications on sign-out in [UserSession.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/UserSession.kt) / [NotificationRepository.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/NotificationRepository.kt) and blocking logged-out `onMessageReceived` in [GeoPulseFirebaseMessagingService.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/GeoPulseFirebaseMessagingService.kt).
  - Verified live post-fix HTTP v1 delivery on `emulator-5554` (`app-debug.apk`) with real message ID `projects/com-geopulse-app-1b5ef/messages/0:1796613835520040%6df009686df00968`, automatic deactivation of a co-registered malformed token (`status="invalid_token"`), and zero cross-account leak after logout.
- **API Cleanup Posture:** No Google Cloud API was disabled automatically. Only 3 APIs (`Firebase Cloud Messaging API`, `Firebase Installations API`, `FCM Registration API`) are strictly **REQUIRED** by runtime code; foundational GCP platform/observability APIs (`CONDITIONAL`) must be retained; unused serverless/database/AI APIs (`UNUSED`) are proposed for manual Cloud Console disabling **only after user review and approval**; remaining unqueried slots (`UNKNOWN`, because `gcloud` CLI is absent on host) must never be disabled blindly.

---

## 2. Actual FCM Error Diagnosis

| Diagnostic Dimension | Observed Evidence | Finding |
| :--- | :--- | :--- |
| **Android Client Identity** | `app/google-services.json`: `project_id = com-geopulse-app-1b5ef`, `project_number = 778573362646`, `package_name = com.geopulse.app`, `oauth_clients: 0` | Valid Android Firebase client config matching project `com-geopulse-app-1b5ef`. |
| **Backend Admin Credentials** | Env `FIREBASE_CREDENTIALS` -> `firebase-admin.json` outside repo: `project_id = com-geopulse-app-1b5ef`, masked email `fireba***@com-geopulse-app-1b5ef.iam.gserviceaccount.com`, `has_private_key = True` | Valid service account for the exact same project (`com-geopulse-app-1b5ef`). No project or credential mismatch. |
| **PostgreSQL Delivery Audit (`geopulse_db`)** | Queried `notification_deliveries` and `registered_devices` spanning `2026-11-30` to `2026-12-07` | **`150`** rows with `status='failed'` (`"The registration token is not a valid FCM registration token"`) and **`31`** rows with `status='unregistered'` (`"Token unregistered or app uninstalled"`). |
| **Repeat-Offender Devices in `geopulse_db`** | `device_id=1` (`fcm_test_token_pixel...`, `is_active=True`) had `65` failures; `device_id=2` (`fcm_test_token_farme...`, `is_active=True`) had `53` failures; remaining `32` failed + `30` unregistered came from earlier runs | `118` of the `150` failed rows came repeatedly from two dummy test tokens left active in `geopulse_db`. |
| **Live Firebase Exception Taxonomy Check** | Direct Admin SDK call with `"fcm_test_token_pixel10pro_abc123xyz"` against `com-geopulse-app-1b5ef` | Raised `InvalidArgumentError` (`code = INVALID_ARGUMENT`, `http_status = 400`). |
| **Firebase Installations API Telemetry** | Cloud Console metric: `Firebase Installations API: 3 requests, 0% errors` | Confirmed Android SDK initialization and FIS auth succeeded cleanly; errors occurred only at `messages:send` for invalid tokens. |

---

## 3. Root Cause & Evidence

1. **Test-to-Live Pollution (`backend/test_fcm_notifications.py`):** Test execution previously ran against `geopulse_db` without forcing `fcm_service.is_simulation_mode = True`, inserting synthetic tokens (`fcm_test_token_pixel...`, `fcm_test_token_farme...`) and triggering live HTTP v1 requests to `https://fcm.googleapis.com/v1/projects/com-geopulse-app-1b5ef/messages:send`.
2. **Incomplete Error Classification (`backend/services/fcm_service.py`):** Firebase Admin `HTTP 400 InvalidArgumentError` (malformed registration token) fell into generic failure handling (`status="failed"`) instead of flagging `should_deactivate=True` (`status="invalid_token"`).
3. **Incomplete Deactivation in Scheduler (`backend/services/notification_scheduler.py`):** Line 345 previously only deactivated devices when `status == "unregistered"`, leaving `status == "failed"` devices with `is_active = True` forever so every subsequent evaluation loop re-hit Google's FCM endpoint with the same invalid tokens.
4. **Cross-cutting Hardening Gaps Found During Audit:**
   - [backend/models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py) (`NotificationEventModel.confidence`) was `String(32)`, risking truncation/DB errors on longer diagnostic strings.
   - [.gitignore](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.gitignore) lacked `*firebase-admin*.json` and `*service-account*.json` ignore rules.
   - On Android, logging out did not clear local notification stores/tray or stop `GeoPulseFirebaseMessagingService.onMessageReceived()` when unauthenticated, enabling cross-account notification leakage if Farmer B logged in on the same device after Farmer A.

---

## 4. Changes Made

| File | Change Summary |
| :--- | :--- |
| [backend/services/fcm_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/fcm_service.py) | Added `_mask_token()`, `_extract_http_status()`, and unified `_classify_fcm_exception()` covering `404`/`UnregisteredError`/`NotFoundError` (`unregistered`, `should_deactivate=True`), `403 SenderIdMismatchError` (`unregistered`, `should_deactivate=True`), `400 InvalidArgumentError` on registration token (`invalid_token`, `should_deactivate=True`), `401`/`403` auth & permission errors (no retry/no deactivate), and `429`/`500`/`503`/`504` transient errors with bounded backoff `_TRANSIENT_BACKOFF_SECONDS = (0.5, 1.5)`; applied across single & multicast sends and scrubbed sensitive payload/title/body from simulation logs. |
| [backend/services/notification_scheduler.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/notification_scheduler.py) | Updated line 345 to deactivate `device.is_active = False` when `status in ("unregistered", "invalid_token") or push_res.get("should_deactivate")`; clamped `confidence` to `[:32]` when persisting to protect existing `VARCHAR(32)` PostgreSQL tables. |
| [backend/models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py) | Widened `NotificationEventModel.confidence` from `String(32)` to `String(80)`. |
| [backend/test_fcm_notifications.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/test_fcm_notifications.py) | Patched `services.fcm_service.is_simulation_mode -> True` in `TestIntelligentNotifications` so unit runs never hit live `fcm.googleapis.com` with dummy tokens; updated `test_07_delivery_audit_log` to accept `"invalid_token"`. |
| [backend/test_fcm_real_integration.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/test_fcm_real_integration.py) | Added `test_10_http_error_classification_and_transient_retries` verifying `400`, `401`, `403`, `503` retry recovery, and bounded `429` retry exhaustion. |
| [.gitignore](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.gitignore) | Added `*firebase-admin*.json`, `*service-account*.json`, `*service_account*.json` patterns. |
| [NotificationRepository.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/NotificationRepository.kt) | Added `clearLocalData(context)` to clear `liveNotifications` state and `geopulse_notifications` SharedPreferences. |
| [UserSession.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/network/UserSession.kt) | `clearSession(context)` now invokes `NotificationRepository.clearLocalData(context)` and `NotificationManagerCompat.from(context).cancelAll()`. |
| [GeoPulseFirebaseMessagingService.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/GeoPulseFirebaseMessagingService.kt) | Added `if (!UserSession.isLoggedIn(applicationContext)) return` guard inside `onMessageReceived()`. |

---

## 5. Before / After Test Results

| Suite / Verification Step | Before Repair (Baseline Audit) | After Final Edits (Current Run) |
| :--- | :--- | :--- |
| **PostgreSQL `geopulse_db` / Live FCM Error Taxonomy** | `150` `failed` (`HTTP 400 InvalidArgumentError`) + `31` `unregistered` (`HTTP 404`); `device_id=1,2` stayed `is_active=True` | `HTTP 400 InvalidArgumentError` classified as `invalid_token` (`should_deactivate=True`) and deactivated in DB on evaluation. |
| **Targeted FCM & Security Unit Suites** (`test_fcm_notifications.py`, `test_fcm_real_integration.py`, `test_production_delivery_closure.py`, `test_final_release_security.py`) | `test_10_http_error_classification_and_transient_retries` did not exist; `test_fcm_notifications.py` lacked live-send suppression | **`Ran 34 tests in 16.539s — OK`** (`0` failures, `0` skipped, all assertions intact). |
| **Full Backend Syntax & Test Discovery Sweep (`backend/test_*.py`)** | Not run together post-edit | `python -m compileall -q .` (`rc=0`); across **24** `test_*.py` files: **19 `unittest` modules ran 222 tests total — `TOTAL_FAILED_MODULES: 0`** (*note: 5 standalone non-`unittest` scripts reported `Ran 0 tests` under `python -m unittest`*). |
| **Android Build, Unit Tests & Lint** | Pre-repair `UserSession` / `FCMService` leaked notifications across logout | `.\gradlew.bat assembleDebug testDebugUnitTest` (`BUILD SUCCESSFUL in 28s`) and `.\gradlew.bat testDebugUnitTest lintDebug --no-daemon` (`BUILD SUCCESSFUL in 1m 20s`). |
| **Android Emulator Multi-User Push Isolation** | Logged-out push leaked (`qa_fcm_08c_logged_out_push_leak.png`) and Farmer B bell showed Farmer A alert (`qa_fcm_09_farmer_b_inapp_leak.png`) | Verified post-fix: `tray_cleared_on_logout: true`, `farmer_a_leaked_into_farmer_b: false` (`qa_pf_02_farmer_b_clean_bell.png`). |

---

## 6. Real Notification Verification Evidence

Executed post-fix end-to-end against local isolated FastAPI (`127.0.0.1:8002`, PostgreSQL `geopulse_qa_test`) and `Pixel_10_Pro` (`emulator-5554`, `app-debug.apk`):

- **Firebase Project:** `com-geopulse-app-1b5ef`
- **Registered Emulator Token (Masked):** `eP5x3HlBRr...FpofWs` (`device_id=8`)
- **Co-registered Malformed Token:** synthetic bad token (`device_id=9`)
- **Trigger Endpoint:** `POST /api/v1/notifications/evaluate?field_id=...&bypass_quiet_hours=true` -> **`HTTP 200`**, `notifications_generated: 1`
- **Delivery Results Recorded (`2026-12-07T03:23:28Z`):**
  1. `device_id=8` (real emulator): `status="sent"`, real FCM HTTP v1 Message ID **`projects/com-geopulse-app-1b5ef/messages/0:1796613835520040%6df009686df00968`**, `error_message=null`, `real_token_still_active=true`, `tray_received_real_eval_push=true`.
  2. `device_id=9` (malformed token): `status="invalid_token"`, `fcm_message_id=null`, `error_message="The registration token is not a valid FCM registration token"`, `bad_token_deactivated_automatically=true`.
- **Visual Evidence Artifacts:**
  - Live tray push after fix: [qa_pf_01_live_eval_tray.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_pf_01_live_eval_tray.png)
  - Clean Farmer B bell after Farmer A logout (`farmer_a_leaked_into_farmer_b: false`): [qa_pf_02_farmer_b_clean_bell.png](file:///C:/Users/SCAD%20LAB/.gemini/antigravity/brain/6c5c0eea-ae91-4d92-be0b-8b3cc702481a/fcm_pwd_evidence/qa_pf_02_farmer_b_clean_bell.png)

---

## 7. Google Cloud API Classification Table (39 Enabled API Slots)

*Methodology note:* Inspected [gradle/libs.versions.toml](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/gradle/libs.versions.toml) (`firebaseBom=33.12.0`, `firebase-messaging`, `firebase-analytics`), [app/google-services.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/google-services.json), [backend/requirements.txt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/requirements.txt) (`firebase-admin>=6.0.0`, `psycopg2-binary>=2.9.0`), and [.github/workflows](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/.github/workflows). Because `gcloud` CLI is not installed on this Windows host, the 33 Cloud Console APIs evaluated against the codebase are listed explicitly below alongside slots `#34–#39` marked `UNKNOWN` until verified in Cloud Console / `gcloud services list --enabled`.

| # | Google Cloud / Firebase API Name | Classification | Evidence & Justification | Action |
| :-: | :--- | :--- | :--- | :--- |
| 1 | `Firebase Cloud Messaging API` (`fcm.googleapis.com`) | **REQUIRED** | Core backend push HTTP v1 delivery via `firebase-admin`. | Keep Enabled |
| 2 | `Firebase Installations API` (`firebaseinstallations.googleapis.com`) | **REQUIRED** | Used by Android `firebase-messaging` & `firebase-analytics` (`3 requests, 0% errors`). | Keep Enabled |
| 3 | `FCM Registration API` (`fcmregistrations.googleapis.com`) | **REQUIRED** | Required by Android Firebase Messaging / Play Services for FCM token registration & refresh. | Keep Enabled |
| 4 | `Firebase Management API` (`firebase.googleapis.com`) | **CONDITIONAL** | Firebase project/app configuration & Console management plane. | Keep Enabled |
| 5 | `Google Cloud APIs` (`cloudapis.googleapis.com`) | **CONDITIONAL** | Foundational umbrella service dependency in Google Cloud projects. | Keep Enabled |
| 6 | `Service Usage API` (`serviceusage.googleapis.com`) | **CONDITIONAL** | Required by GCP Console and CLI to inspect/enable/disable project APIs & quotas. | Keep Enabled |
| 7 | `Service Management API` (`servicemanagement.googleapis.com`) | **CONDITIONAL** | Foundational GCP service metadata/management dependency. | Keep Enabled |
| 8 | `Cloud Resource Manager API` (`cloudresourcemanager.googleapis.com`) | **CONDITIONAL** | Project metadata, IAM policy, and Console resource hierarchy access. | Keep Enabled |
| 9 | `Cloud Logging API` | **CONDITIONAL** | GCP Console audit/API logs & operational visibility. | Keep Enabled |
| 10 | `Cloud Monitoring API` | **CONDITIONAL** | Powers the Console API request/error charts (used here to detect the 96 FCM errors). | Keep Enabled |
| 11 | `Token Service API` (`securetoken.googleapis.com`) | **CONDITIONAL** | Firebase client ID/installations token exchange sibling; retain unless verified zero traffic over 30d. | Keep Enabled (Verify First) |
| 12 | `Google Cloud Storage JSON API` | **CONDITIONAL** | Default `storage_bucket` entry exists in `google-services.json`, though zero Storage SDK imports exist in code. | Verify Empty Bucket Before Disabling |
| 13 | `Cloud Storage API` | **CONDITIONAL** | Same as #12 — sibling Storage control/data API. | Verify Empty Bucket Before Disabling |
| 14 | `Cloud Storage` | **CONDITIONAL** | Same as #12 — legacy/umbrella Storage entry. | Verify Empty Bucket Before Disabling |
| 15 | `Identity Toolkit API` | **UNUSED** | GeoPulse uses custom PBKDF2-HMAC-SHA256 + local JWT auth (`0` Firebase Auth SDK imports or OAuth clients). | Propose Manual Disable |
| 16 | `Firebase App Distribution API` | **UNUSED** | APKs distributed via GitHub Actions/Releases; unused in `.github/workflows/*.yml`. | Propose Manual Disable |
| 17 | `Firebase Hosting API` | **UNUSED** | `GeoPulse-Web` uses Vite + Nginx (`0` `firebase.json` Hosting deployments). | Propose Manual Disable |
| 18 | `Firebase Remote Config API` | **UNUSED** | Zero Remote Config SDK dependencies in Android or Web. | Propose Manual Disable |
| 19 | `Firebase Remote Config Realtime API` | **UNUSED** | Zero Remote Config usage in codebase. | Propose Manual Disable |
| 20 | `Firebase Rules API` | **UNUSED** | No Firestore, Realtime DB, or Storage security rules deployed/referenced in repo. | Propose Manual Disable |
| 21 | `BigQuery API` | **UNUSED** | Zero `google-cloud-bigquery` dependency or queries in backend/CI. | Propose Manual Disable |
| 22 | `Cloud Datastore API` | **UNUSED** | Persistence is local/managed PostgreSQL (`psycopg2-binary`), zero Datastore/Firestore deps. | Propose Manual Disable |
| 23 | `Cloud SQL` | **UNUSED** | `DATABASE_URL` points to standard PostgreSQL (`psycopg2-binary`); zero Cloud SQL Auth Proxy configs. | Propose Manual Disable |
| 24 | `Cloud Pub/Sub API` | **UNUSED** | Zero Pub/Sub SDK imports or event topics in backend. | Propose Manual Disable |
| 25 | `Gemini for Google Cloud API` | **UNUSED** | GeoPulse intelligence uses deterministic rules (`UnifiedIntelligenceService`); zero Gemini Cloud API calls. | Propose Manual Disable |
| 26 | `Dataform API` | **UNUSED** | Zero data-warehouse SQL pipelines in repo. | Propose Manual Disable |
| 27 | `Cloud Dataplex API` | **UNUSED** | Zero data-catalog / lakehouse integrations. | Propose Manual Disable |
| 28 | `Analytics Hub API` | **UNUSED** | Zero BigQuery data-exchange integrations. | Propose Manual Disable |
| 29 | `Cloud Testing API` | **UNUSED** | CI runs GitHub-hosted `./gradlew testDebugUnitTest`, not Firebase Test Lab. | Propose Manual Disable |
| 30 | `Cloud Runtime Configuration API` | **UNUSED** | Config comes from `.env` and `BuildConfig`, zero GCP Runtime Config calls. | Propose Manual Disable |
| 31 | `App Topology API` | **UNUSED** | Zero App Hub/topology instrumentation in repo. | Propose Manual Disable |
| 32 | `Cloud Trace API` | **UNUSED** | Zero OpenTelemetry / Cloud Trace exporter in `backend/requirements.txt`. | Propose Manual Disable |
| 33 | `Telemetry API` | **UNUSED** | Zero GCP Telemetry API usage in codebase (`firebase-analytics` uses Google Analytics/Installations). | Propose Manual Disable |
| 34–39 | *Remaining 6 unnamed Console-enabled APIs (`#34`–`#39`)* | **UNKNOWN** | Cannot enumerate without `gcloud` CLI or Cloud Console export (`gcloud` not installed on workstation). Likely Analytics / IAM / billing / default Firebase companion APIs. | **DO NOT DISABLE** until exported & verified (`0` 30-day traffic) |

---

## 8. APIs Recommended for Disabling & Reasons

Only the **19 `UNUSED` APIs (`#15`–`#33`)** above are candidates for manual Cloud Console disabling (none disabled automatically):

- **Unused Auth & Firebase Products (`Identity Toolkit API`, `Firebase App Distribution API`, `Firebase Hosting API`, `Firebase Remote Config API`, `Firebase Remote Config Realtime API`, `Firebase Rules API`):** GeoPulse authenticates users with FastAPI custom PBKDF2-HMAC-SHA256 + JWT (`oauth_clients: 0` in `google-services.json`), ships APKs via Gradle/GitHub Actions, serves `GeoPulse-Web` via Vite/Nginx, and stores data in PostgreSQL rather than Firestore/RTDB. Disabling eliminates unused auth/database/hosting attack surface.
- **Unused Google Cloud Data, AI, Messaging & Test APIs (`BigQuery API`, `Cloud Datastore API`, `Cloud SQL`, `Cloud Pub/Sub API`, `Gemini for Google Cloud API`, `Dataform API`, `Cloud Dataplex API`, `Analytics Hub API`, `Cloud Testing API`, `Cloud Runtime Configuration API`, `App Topology API`, `Cloud Trace API`, `Telemetry API`):** Zero packages, credentials, or workflow steps in the entire repository reference any of these services. Disabling reduces console noise and prevents accidental billing exposure.
- **Storage APIs (`#12`–`#14`):** Marked `CONDITIONAL` pending a quick Console check that the default Firebase Storage bucket contains zero objects.

---

## 9. APIs That Must Remain Enabled

- **Strictly Required (`REQUIRED`):**
  1. `Firebase Cloud Messaging API` (`fcm.googleapis.com`)
  2. `Firebase Installations API` (`firebaseinstallations.googleapis.com`)
  3. `FCM Registration API` (`fcmregistrations.googleapis.com`)
- **Foundational / Observability Guardrails (`CONDITIONAL` — Keep Enabled):**
  - `Firebase Management API`, `Google Cloud APIs`, `Service Usage API`, `Service Management API`, `Cloud Resource Manager API`, `Cloud Logging API`, `Cloud Monitoring API`, and `Token Service API` (unless 30-day metrics prove zero usage). Note: disabling `Service Usage API` or `Cloud Monitoring API` would break API management and the very error telemetry used to diagnose this incident.

---

## 10. Manual GCP Console / Database Cleanup Actions Requiring User Approval

1. **Export & Inspect Remaining Unknown APIs (`#34–#39`) Before Disabling Anything:**
   ```bash
   gcloud services list --enabled --project=com-geopulse-app-1b5ef
   ```
   Confirm `0 requests (30d)` and no Firebase Analytics / IAM / Billing dependency before disabling any `UNUSED` entry (`#15–#33`) or `Storage` entry (`#12–#14`).
2. **One-Time PostgreSQL Hygiene on Production/Local `geopulse_db` (Optional — Automatic on Next Eval):**
   Although the repaired scheduler now automatically marks malformed/unregistered tokens inactive (`is_active = false`), you may immediately purge legacy seeded test rows in `geopulse_db` after reviewing:
   ```sql
   UPDATE registered_devices
   SET is_active = false
   WHERE is_active = true
     AND (length(fcm_token) < 80 OR fcm_token LIKE 'fcm_test_token_%');
   ```
3. **Database Schema Note for `geopulse_db`:** `NotificationEventModel.confidence` was widened in `backend/models.py` to `String(80)`, while `notification_scheduler.py` also clamps writes at `[:32]` for existing PostgreSQL tables created before this change. If desired, run an `ALTER TABLE notification_events ALTER COLUMN confidence TYPE VARCHAR(80);` migration during your next planned DB maintenance window.
4. **Reset/Monitor Cloud Console Metrics:** After approving any API cleanup and deactivating dummy rows in `geopulse_db`, trigger one real evaluation and confirm `Firebase Cloud Messaging API` transitions from `100% errors` to `2xx` success in Cloud Monitoring.

---

## 11. Remaining Limitations & Unresolved Issues

- **Emulator vs. Physical Device:** Real HTTP v1 end-to-end delivery was verified live on `emulator-5554` (`Pixel_10_Pro` AVD with Play Services, `app-debug.apk`). A physical Android handset (OEM battery optimization / Doze behavior) and web VAPID browser push were not re-tested inside this session.
- **Unresolved Pre-Existing Audit Items (Out of Scope of GCP/FCM Repair):**
  - Background notifications rendered directly by Android's system tray when `notification` payload is present bypass in-app Tamil translation helpers unless localized server-side.
  - Password reset still lacks a dedicated `/reset-password` Web page and reusable-token protections identified in the earlier Forgot Password audit (`GeoPulse-Web` + backend auth audit).
- **`gcloud` CLI Absent on Host:** Complete live export of all 39 Console-enabled APIs (`#34–#39`) requires running `gcloud services list --enabled --project=com-geopulse-app-1b5ef` in an authenticated Google Cloud shell or workstation with Cloud SDK installed.
