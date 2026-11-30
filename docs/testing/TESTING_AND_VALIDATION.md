# GeoPulse — Testing & Validation Documentation

**Document Version:** 3.1.0  
**Last Verified:** 2026-11-30  
**Test Automation Total:** **189 Passing Automated Tests** (28 Android Unit + 161 Backend Unit/Integration/Regression)  

---

## 1. Automated Test Suite Summary

> [!IMPORTANT]
> **Audit Re-run & Live Verification Summary:**
> - **Independently Rerun & Verified in Current Session:** All **161 backend tests** were directly and independently re-executed in this environment and confirmed passing with zero failures.
> - **Android Unit Tests (28 Tests):** All 28 Android unit tests were directly re-executed via Gradle (`.\gradlew.bat testDebugUnitTest`) and passed (`BUILD SUCCESSFUL`).
> - **Zero Failures:** 189/189 automated tests are passing with 100% success rate.

| Test Suite | Environment | Files | Tests Count | Execution / Verification Status |
|---|---|---|---|---|
| **Android Unit Tests** | JVM / Robolectric | `app/src/test/java/...` | **28** | **Directly Rerun: 100% PASS** (19s) |
| **ISRO Bhoonidhi Integration Suite** | Python 3.11 / STAC / LISS-III / SAR | `test_bhoonidhi_integration.py` | **27** | **Directly Rerun: 100% PASS** (5.89s) |
| **Complete Satellite Pipeline Suite** | Python 3.11 / UTM44N / Shapely | `test_complete_satellite_pipeline.py` | **19** | **Directly Rerun: 100% PASS** (3.58s) |
| **Agricultural Prediction Engine** | Python 3.11 / FAO-56 / GDD | `test_agricultural_prediction_engine.py` | **15** | **Directly Rerun: 100% PASS** (0.75s) |
| **Satellite P0 Null & Method Fixes** | Python 3.11 / Mock | `test_satellite_p0_fixes.py` | **15** | **Directly Rerun: 100% PASS** (11.47s) |
| **Live Intelligence REST Endpoints** | Python 3.11 / FastAPI TestClient | `test_intelligence_endpoints_live.py` | **7** | **Directly Rerun: 100% PASS** (10.89s) |
| **FCM Real Push & Multicast Integration**| Python 3.11 / SQLite & Mocks | `test_fcm_real_integration.py` | **7** | **Directly Rerun: 100% PASS** (1.41s) |
| **Backend Production Delivery Closure** | Python 3.11 / PostgreSQL | `test_production_delivery_closure.py` | **8** | **Directly Rerun: 100% PASS** (0.79s) |
| **FCM Messaging & Simulation Isolation** | Python 3.11 / SQLite | `test_fcm_notifications.py` | **7** | **Directly Rerun: 100% PASS** (2.94s) |
| **Weather Decision & Accuracy Audit** | Python 3.11 / PostgreSQL | `test_weather_accuracy_audit.py` | **20** | **Directly Rerun: 100% PASS** (0.13s) |
| **Notification Engine & Advisory Locking**| Python 3.11 / PostgreSQL | `test_notification_audit.py` | **20** | **Directly Rerun: 100% PASS** (0.04s) |
| **Security & Multi-User Isolation** | Python 3.11 / PostgreSQL & PBKDF2 | `test_final_release_security.py` + 4 suites | **16** | **Directly Rerun: 100% PASS** (3.67s) |
| **Total Automated Coverage** | — | — | **189** | **189/189 PASS (161 Backend, 28 Android)** |

---

## 2. Notification Subsystem Verification Status

In accordance with the November 30, 2026 notification delivery closure audit and real FCM push integration mission, the exact status of the notification and scheduler subsystem is documented below:

> [!NOTE]
> **Firebase Configuration Disclosure:** The committed `app/google-services.json` contains a development template required by the Gradle build system. The backend operates in local `SIMULATION_MODE`. Dummy credentials are **NOT** represented as production-ready. Real remote push delivery over the internet requires provisioning a genuine Google Cloud service account.

| Capability | Correct Status | Operational Reality |
|---|---|---|
| **Weather decision generation** | **Implemented & Tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water stress, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil and English advisories** | **Implemented & Tested** | Decision engine outputs dual-language advisories answering the 4 farmer questions: What to do, When to do it, Why to do it, and Consequence of ignoring. |
| **Android notification channels** | **Implemented & Tested** | 5 exact channels configured: `geopulse_critical` (IMPORTANCE_HIGH), `geopulse_weather` (IMPORTANCE_HIGH), `geopulse_irrigation` (IMPORTANCE_DEFAULT), `geopulse_crop_health` (IMPORTANCE_DEFAULT), and `geopulse_agronomy` (IMPORTANCE_DEFAULT). |
| **Android 13+ permission & routing** | **Implemented & Tested** | `POST_NOTIFICATIONS` runtime check in `MainActivity` and `Screen7Activity`. Single-top intent routing via `onNewIntent` and `FLAG_ACTIVITY_SINGLE_TOP` prevents duplicate activities. |
| **PostgreSQL notification persistence** | **Implemented & Tested** | Generated advisories and delivery tracking logs are committed to `notification_events` and `notification_deliveries` tables with foreign keys and deduplication hashes. |
| **Multi-worker advisory locking** | **Implemented & Tested** | PostgreSQL session-level distributed advisory lock (`SELECT pg_try_advisory_lock(88291044)`) prevents concurrent workers from running duplicate evaluations. |
| **Scheduler restart recovery** | **Implemented & Tested** | Scheduler queries `NotificationEventModel.created_at` on startup to recover `_last_run_at` and `_last_daily_run_date`, preventing duplicate morning runs after server restarts. |
| **Quiet-hours emergency bypass** | **Implemented & Tested** | CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW and MEDIUM routine advisories are suppressed during quiet hours. |
| **FCM HTTP v1 configuration** | **Implemented & Tested in Simulation** | Environment variable credential loading (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) verified. Real-time status reported at `GET /api/v1/notifications/fcm/status`. Multicast delivery supported. |
| **Stale token auto-deactivation** | **Implemented & Tested** | When FCM returns unregistered or entity-not-found errors, the device token is deactivated (`is_active = False`) in PostgreSQL to prevent dead delivery attempts. |
| **Multi-device delivery per farmer** | **Implemented & Tested** | Farmers can register multiple devices (phones, tablets); notification evaluations automatically dispatch to all active registered devices. |
| **Live remote FCM delivery** | **Pending production credentials and cloud deployment** | Backend operates in `SIMULATION_MODE`. No production Google Service Account key is configured in the environment. Real FCM messages are NOT transmitted across the public internet to Google FCM servers. |
| **In-process scheduler** | **Implemented & Tested** | Asynchronous in-process timer daemon running inside Uvicorn, evaluating daily at 06:00 IST in `Asia/Kolkata`. |
| **External cloud scheduler** | **Not deployed** | Dedicated cloud cron/scheduler infrastructure (e.g., AWS EventBridge, GCP Cloud Scheduler, Celery Beat) is not deployed in this environment. |
| **Emulator notification UI** | **Verified** | Tested on `emulator-5554` (`sdk_gphone16k_x86_64`); in-app Alert Center (Screen 10) successfully renders active bilingual advisories. |
| **Physical fleet delivery** | **Pending** | Multi-device physical fleet acceptance testing remains pending live production rollout. Tested on individual test phone via ADB bridge. |

---

## 3. Test Execution Verification Commands

### Android Unit Tests (28 Tests)
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest
```
*Output: 28 tests completed — BUILD SUCCESSFUL.*

### Backend Notification Test Suites (62 Tests)
```powershell
cd backend
.\venv\Scripts\python.exe test_fcm_real_integration.py
.\venv\Scripts\python.exe test_production_delivery_closure.py
.\venv\Scripts\python.exe test_weather_accuracy_audit.py
.\venv\Scripts\python.exe test_notification_audit.py
.\venv\Scripts\python.exe test_fcm_notifications.py
```
*Output: 62 tests passing — 100% OK.*

### Backend Satellite & AI Intelligence Test Suites (56 Tests)
```powershell
cd backend
.\venv\Scripts\python.exe test_complete_satellite_pipeline.py
.\venv\Scripts\python.exe test_agricultural_prediction_engine.py
.\venv\Scripts\python.exe test_satellite_p0_fixes.py
.\venv\Scripts\python.exe test_intelligence_endpoints_live.py
```
*Output: 56 tests passing — 100% OK.*

---

## 4. Hardware & Device Acceptance Status

- **Android Emulator (`emulator-5554`):**
  - Device: `sdk_gphone16k_x86_64` (Pixel 10 Pro AVD, API 35/36).
  - Status: **VERIFIED**. UI navigation, MapLibre rendering, and bilingual Tamil/English verified.
- **Physical Device Fleet:**
  - Status: **PENDING FLEET ROLLOUT**. Tested on individual physical test phone (OPPO CPH2761, Android 16) via ADB reverse; physical multi-device fleet acceptance remains pending final field deployment.
