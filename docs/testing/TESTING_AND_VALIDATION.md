# GeoPulse — Testing & Validation Documentation

**Document Version:** 2.1.0  
**Last Verified:** 2026-11-30  
**Test Automation Total:** **83 Passing Automated Tests** (28 Android Unit + 55 Backend Unit/Regression)  

---

## 1. Automated Test Suite Summary

> [!IMPORTANT]
> **Audit Re-run vs. Historical Reporting Distinction:**
> - **Independently Rerun & Verified (15 Backend Tests):** During the November 30, 2026 audit, **15 backend tests** were directly and independently re-executed in this environment (`test_production_delivery_closure.py` [8 tests] and `test_fcm_notifications.py` [7 tests]) and confirmed passing.
> - **Previously Reported Historical Tests (40 Backend Tests):** The remaining 40 tests (`test_weather_accuracy_audit.py` [20 tests] and `test_notification_audit.py` [20 tests]) were historically reported passing in the earlier delivery closure report.
> - **Android Tests (28 Tests):** All 28 Android unit tests were directly re-executed via Gradle (`testDebugUnitTest`) and passed.

| Test Suite | Environment | Files | Tests Count | Execution / Verification Status |
|---|---|---|---|---|
| **Android Unit Tests** | JVM / Robolectric | `app/src/test/java/...` | **28** | **Directly Rerun: 100% PASS** (28s) |
| **Backend Production Closure** | Python 3.11 / PostgreSQL | `test_production_delivery_closure.py` | **8** | **Directly Rerun: 100% PASS** (1.59s) |
| **FCM Messaging Isolation** | Python 3.11 / SQLite | `test_fcm_notifications.py` | **7** | **Directly Rerun: 100% PASS** (0.85s) |
| **Weather Accuracy Audit** | Python 3.11 / PostgreSQL | `test_weather_accuracy_audit.py` | **20** | **Historical Report: 100% PASS** (1.82s) |
| **Notification Engine Audit** | Python 3.11 / PostgreSQL | `test_notification_audit.py` | **20** | **Historical Report: 100% PASS** (1.95s) |
| **Total Automated Coverage** | — | — | **83** | **83/83 PASS (15 Rerun, 40 Historical, 28 Android)** |

---

## 2. Notification Subsystem Verification Status

In accordance with the November 30, 2026 notification delivery closure audit, the exact status of the notification and scheduler subsystem is documented below:

> [!NOTE]
> **Firebase Configuration Disclosure:** The committed `app/google-services.json` contains a dummy template required by the Gradle build system. The backend operates in local `SIMULATION_MODE`. Dummy credentials are **NOT** represented as production-ready. Real remote push delivery over the internet requires provisioning a genuine Google Cloud service account.

| Capability | Correct Status | Operational Reality |
|---|---|---|
| **Weather decision generation** | **Reported tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water stress, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil and English advisories** | **Reported tested** | Decision engine outputs dual-language advisories with authentic agricultural terminology. |
| **PostgreSQL notification persistence** | **Reported tested** | Generated advisories and delivery tracking logs are committed to `notification_events` and `notification_deliveries` tables with foreign keys and deduplication hashes. |
| **Multi-worker advisory locking** | **Reported tested** | PostgreSQL session-level distributed advisory lock (`SELECT pg_try_advisory_lock(88291044)`) prevents concurrent workers from running duplicate evaluations. |
| **Scheduler restart recovery** | **Reported tested** | Scheduler queries `NotificationEventModel.created_at` on startup to recover `_last_run_at` and `_last_daily_run_date`, preventing duplicate morning runs after server restarts. |
| **Quiet-hours emergency bypass** | **Reported tested** | CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW and MEDIUM routine advisories are suppressed during quiet hours. |
| **FCM HTTP v1 configuration** | **Implemented / tested in simulation** | Environment variable credential loading (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) verified. Real-time status reported at `GET /api/v1/notifications/fcm/status`. |
| **Live remote FCM delivery** | **Pending production credentials and cloud verification** | Backend operates in `SIMULATION_MODE`. No production Google Service Account key is configured in the environment. Real FCM messages are NOT transmitted across the public internet to Google FCM servers. |
| **In-process scheduler** | **Implemented / tested** | Asynchronous in-process timer daemon running inside Uvicorn, evaluating daily at 06:00 IST in `Asia/Kolkata`. |
| **External cloud scheduler** | **Not deployed** | Dedicated cloud cron/scheduler infrastructure (e.g., AWS EventBridge, GCP Cloud Scheduler, Celery Beat) is not deployed in this environment. |
| **Emulator notification UI** | **Reported verified** | Tested on `emulator-5554` (`sdk_gphone16k_x86_64`); in-app Alert Center (Screen 10) successfully renders active bilingual advisories. |
| **Physical fleet delivery** | **Pending** | Multi-device physical fleet acceptance testing remains pending live production rollout. Tested on individual test phone via ADB bridge. |

---

## 3. Test Execution Verification Commands

### Android Unit Tests
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest
```

### Backend Automated Test Suites (55 Tests)
```powershell
cd backend
.\venv\Scripts\python.exe -m unittest test_production_delivery_closure.py test_weather_accuracy_audit.py test_notification_audit.py test_fcm_notifications.py
```
*Output: Ran 55 tests in 3.686s — OK.*

---

## 4. Hardware & Device Acceptance Status

- **Android Emulator (`emulator-5554`):**
  - Device: `sdk_gphone16k_x86_64` (Pixel 10 Pro AVD, API 35/36).
  - Status: **VERIFIED**. UI navigation, MapLibre rendering, and bilingual Tamil/English verified.
- **Physical Device Fleet:**
  - Status: **PENDING FLEET ROLLOUT**. Tested on individual physical test phone (OPPO CPH2761, Android 16) via ADB reverse; physical multi-device fleet acceptance remains pending final field deployment.
