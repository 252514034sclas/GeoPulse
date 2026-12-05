# GeoPulse — Testing & Validation Documentation

**Last Verified:** 2026-12-03  
**Verified Coverage:** **34 Android Unit Tests** + **125 CI Offline Backend Tests** (12 modules, SQLite) / **162 Backend Unit & Integration Tests** (16 modules, PostgreSQL 18) + **24 Live API Domain Checks**

---

## 1. Automated Test Suite Summary

All counts below reflect directly observed executions on the current branch (`fix/zero-open-defect-eval`):

| Suite / Command | Environment | Count & Result | Notes |
|---|---|---|---|
| **Android Unit Tests** (`./gradlew testDebugUnitTest`) | JVM (`app/src/test/java/...`) | **34 / 34 PASS** (6 suites) | Covers gestures, localization, navigation/geospatial, secondary screen honesty, and field security |
| **Android Lint** (`./gradlew lintDebug`) | Android SDK 37 / AGP 9.4.1 | **0 Errors** (216 warnings) | Checked cleanly in Gradle build |
| **Backend Compilation** (`python -m compileall -q backend/`) | Python 3.11 | **Exit 0** | Clean bytecode compile across all modules |
| **CI Offline Backend Suite** (`.github/workflows/backend.yml`) | Isolated empty SQLite + CI `SECRET_KEY` | **125 ran -> OK (`skipped=1`)** | 12 offline modules; 1 expected SQLite skip for `test_concurrent_worker_duplicate_prevention` (PostgreSQL advisory lock) |
| **Full Backend `unittest` Suite** | Local PostgreSQL 18 + `.env` | **162 / 162 PASS** (`0` skipped) | 16 modules (12 CI suites + `test_empty_and_multi_field_state.py`, `test_multi_user_isolation.py`, `test_complete_satellite_pipeline.py`, `test_agricultural_prediction_engine.py`) |
| **Live API Domain Suite** (`python test_api.py`) | Local FastAPI/Uvicorn + PostgreSQL 18 | **24 / 24 PASS** | Exercises dynamic registration, parcel creation, weather, FAO-56, mandi honesty, Bhoonidhi, and registry endpoints |

---

## 2. Running Tests Locally (Contributor Commands)

### Backend (No PostgreSQL Needed for CI Offline Subset)

```bash
cd backend
python -m unittest test_data_integrity_security.py test_production_delivery_closure.py test_fcm_notifications.py test_fcm_real_integration.py test_satellite_p0_fixes.py test_scientific_rigor.py test_weather_accuracy_audit.py test_open_meteo_no_fabrication.py test_provider_health_honesty.py test_notification_audit.py test_final_release_security.py test_field_security_regression.py
```

> **Tip:** Set `DATABASE_URL=sqlite:///./test.db` and `SECRET_KEY=<random-string>` in `backend/.env` or shell environment variables before running tests locally.

### Android

```bash
# Windows:
.\gradlew.bat testDebugUnitTest lintDebug --no-daemon

# macOS / Linux:
./gradlew testDebugUnitTest lintDebug --no-daemon
```

---

## 3. Notification & External Provider Verification Boundaries

- **Firebase Client & HTTP v1 Push:** `app/google-services.json` is configured for Firebase project `com-geopulse-app-1b5ef`. End-to-end Firebase HTTP v1 push delivery (`is_simulation_mode: false`) was verified on Android emulator `emulator-5554` (`sdk_gphone16k_x86_64`) with external local service-account credentials. Multi-device physical fleet acceptance testing remains pending.
- **Zero-Credentials Contributor Mode:** Without `FIREBASE_CREDENTIALS*` environment variables, the backend automatically operates in `SIMULATION_MODE` and passes all offline FCM tests without needing Google Cloud credentials.
- **Unconfigured Optional Providers:** When `DATA_GOV_IN_API_KEY`, `BHOONIDHI_*`, or SMTP settings are absent, endpoints return honest `UNAVAILABLE`, `NOT_CONFIGURED`, or `DELIVERY_UNAVAILABLE` states. ISRO EOS-04 SAR soil moisture remains `NOT_IMPLEMENTED`.
