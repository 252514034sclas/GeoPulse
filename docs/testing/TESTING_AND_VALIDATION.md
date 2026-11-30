# GeoPulse — Testing & Validation Documentation

**Document Version:** 2.0.0  
**Last Verified:** 2026-11-30  
**Test Automation Total:** **83 Passing Automated Tests** (28 Android Unit + 55 Backend Unit/Regression)  

---

## 1. Automated Test Suite Summary

| Test Suite | Environment | Files | Tests Count | Execution Duration | Status |
|---|---|---|---|---|---|
| **Android Unit Tests** | JVM / Robolectric | `app/src/test/java/...` | **28** | 33 s (cold) / 2 s (cached) | **100% PASS** |
| **Backend Production Closure** | Python 3.11 / SQLite | `test_production_delivery_closure.py` | **8** | 1.59 s | **100% PASS** |
| **Weather Accuracy Audit** | Python 3.11 / PostgreSQL | `test_weather_accuracy_audit.py` | **20** | 1.82 s | **100% PASS** |
| **Notification Engine Audit** | Python 3.11 / PostgreSQL | `test_notification_audit.py` | **20** | 1.95 s | **100% PASS** |
| **FCM Messaging Isolation** | Python 3.11 / SQLite | `test_fcm_notifications.py` | **7** | 0.85 s | **100% PASS** |
| **Total Automated Coverage** | — | — | **83** | **~40 s total** | **100% PASS** |

---

## 2. Android Test Suite Details

**Command:**
```powershell
$env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
.\gradlew.bat testDebugUnitTest --rerun-tasks
```

**Covered Components:**
1. `NavigationAndGeospatialUnitTest.kt` (8 tests):
   - Polygon area calculation (Shoelace formula).
   - Centroid computation for arbitrary parcel boundaries.
   - Bounding box coordinate clamping.
   - Screen navigation routes and target screen intent resolution.
2. `LocalizationUnitTest.kt` (6 tests):
   - English and Tamil string bundle parity.
   - Runtime locale switching via `GeoLanguageManager`.
   - Bilingual notification priority string mapping.
3. `SecurityAndFieldIntegrityTest.kt` (7 tests):
   - Multi-tenant field boundary isolation.
   - JWT token storage and retrieval in `UserSession`.
   - Token header injection interceptor.
4. `DraggableBottomDockGestureTest.kt` (7 tests):
   - Gesture thresholds for 4-tab docked navigation.
   - State restoration on orientation change.

---

## 3. Backend Test Suite Details

**Command:**
```powershell
cd backend
.\venv\Scripts\python.exe -m unittest test_production_delivery_closure.py test_weather_accuracy_audit.py test_notification_audit.py test_fcm_notifications.py
```

**Key Verified Assertions:**
- **Advisory Lock Concurrency:** `pg_try_advisory_lock(88291044)` returns `False` for concurrent workers, preventing duplicate runs.
- **Restart Recovery:** Scheduler inspects `NotificationEventModel.created_at` on startup to restore `_last_daily_run_date`.
- **Quiet-Hours Bypass:** CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW/MEDIUM advisories are deferred.
- **Decision Engine Rules:** 7 agricultural rules verified (spray safety, rain postponement, heatwave, crop water stress, nitrogen top-dressing).
- **Environment Credential Parsing:** `FIREBASE_CREDENTIALS_JSON` raw/base64 parsing tested without disk leakage.

---

## 4. Hardware & Device Acceptance Status

- **Android Emulator (`emulator-5554`):**
  - Device: `sdk_gphone16k_x86_64` (Pixel 10 Pro AVD, API 35/36).
  - Status: **VERIFIED**. UI navigation, MapLibre rendering, and bilingual Tamil/English verified.
- **Physical Device Fleet:**
  - Status: **PENDING FLEET ROLLOUT**. Tested on individual physical test phone (OPPO CPH2761, Android 16) via ADB reverse; physical multi-device fleet acceptance remains pending final field deployment.
