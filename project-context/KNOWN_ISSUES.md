# GEOPULSE — KNOWN ISSUES & LIMITATIONS

**Last Updated:** November 30, 2026  
**Repository:** `252514034sclas/GeoPulse`  
**Current Status:** Authoritative Issue Register for December 2, 2026 Evaluation  

---

## 1. NOTIFICATION & SCHEDULER SUBSYSTEM STATUS

In accordance with the November 30, 2026 notification delivery closure audit and real FCM push integration mission, the exact status of the notification and scheduler subsystem is documented below:

| Capability / Component | Verified Status | Detailed Operational Reality |
|---|---|---|
| **Weather Decision Generation** | **Implemented & Tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water deficit, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil & English Advisories** | **Implemented & Tested** | Decision engine outputs dual-language advisories answering the 4 farmer questions: What to do, When to do it, Why to do it, and Consequence of ignoring (e.g. *மருந்து தெளிக்க சாதகமற்ற வானிலை*). |
| **Android Notification Channels** | **Implemented & Tested** | 5 exact channels configured: `geopulse_critical` (IMPORTANCE_HIGH), `geopulse_weather` (IMPORTANCE_HIGH), `geopulse_irrigation` (IMPORTANCE_DEFAULT), `geopulse_crop_health` (IMPORTANCE_DEFAULT), and `geopulse_agronomy` (IMPORTANCE_DEFAULT). |
| **Android 13+ Permissions & Single-Top** | **Implemented & Tested** | Runtime `POST_NOTIFICATIONS` requested on API 33+. Deep-link intents route via `onNewIntent` with `FLAG_ACTIVITY_SINGLE_TOP` to eliminate duplicate activities. |
| **PostgreSQL Persistence** | **Implemented & Tested** | Generated advisories and delivery tracking logs are committed to `notification_events` and `notification_deliveries` tables with foreign keys and deduplication hashes. |
| **Multi-Worker Advisory Locking** | **Implemented & Tested** | PostgreSQL session-level distributed advisory lock (`SELECT pg_try_advisory_lock(88291044)`) prevents concurrent workers from running duplicate evaluations. |
| **Scheduler Restart Recovery** | **Implemented & Tested** | Scheduler queries `NotificationEventModel.created_at` on startup to recover `_last_run_at` and `_last_daily_run_date`, preventing duplicate morning runs after server restarts. |
| **Quiet-Hours Emergency Bypass** | **Implemented & Tested** | CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW and MEDIUM routine advisories are suppressed during quiet hours. |
| **FCM HTTP v1 Configuration** | **Implemented / Tested in Simulation** | Environment variable credential loading (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) verified. Real-time status reported at `GET /api/v1/notifications/fcm/status`. Multicast delivery supported. |
| **Stale Token Deactivation** | **Implemented & Tested** | When FCM returns unregistered or entity-not-found errors, the device token is deactivated (`is_active = False`) in PostgreSQL to prevent dead delivery attempts. |
| **Multi-Device Delivery per Farmer** | **Implemented & Tested** | Farmers can register multiple devices (phones, tablets); notification evaluations automatically dispatch to all active registered devices. |
| **Live Remote FCM Delivery** | **Pending production credentials and cloud verification** | Backend operates in `SIMULATION_MODE`. No production Google Service Account key is configured in the environment. Real FCM messages are NOT transmitted across the public internet to Google FCM servers. |
| **In-Process Scheduler** | **Implemented & Tested** | Asynchronous in-process timer daemon running inside Uvicorn, evaluating daily at 06:00 IST in `Asia/Kolkata`. |
| **External Cloud Scheduler** | **Not deployed** | Dedicated cloud cron/scheduler infrastructure (e.g., AWS EventBridge, GCP Cloud Scheduler, Celery Beat) is not deployed in this environment. |
| **Emulator Notification UI** | **Verified** | Tested on `emulator-5554` (`sdk_gphone16k_x86_64`); in-app Alert Center (Screen 10) successfully renders active bilingual advisories. |
| **Physical Fleet Delivery** | **Pending** | Multi-device physical fleet acceptance testing remains pending live production rollout. Tested on individual test phone via ADB bridge. |

---

## 2. SCIENTIFIC & PHYSICAL LIMITATIONS

| ID | Domain | Limitation Description | Impact & Severity | Mitigation Strategy |
|---|---|---|---|---|
| **SCI-01** | Remote Sensing | **Monsoon Cloud Occlusion:** Heavy cloud cover (>80% cloud pixels) during active monsoon periods prevents optical Sentinel-2 MSI surface reflectance observation. | High (Seasonal) | SCL (Scene Classification Layer) cloud masking automatically filters corrupted pixels. When optical cloud interference exceeds 30%, the system rejects optical observation and activates the continuous FAO-56 Soil Water Balance fallback engine. |
| **SCI-02** | Remote Sensing | **Optical/SWIR Penetration Depth:** Optical and short-wave infrared (SWIR Band 11 / 1.6 µm) sensors perceive only an optical skin depth of the foliage canopy and topsoil layer. They cannot penetrate 30–120 cm into the root zone. | Medium | Clarified scientific provenance across all endpoints and UI cards. NDMI is accurately labeled as "Canopy Liquid Water Content Index". Root-zone moisture is hydrologically modeled using FAO-56 Penman-Monteith water balance. |
| **SCI-03** | Hydrology | **Precipitation Forecast Uncertainty:** Meteorological rain forecasts represent numerical model probabilities (PoP), not guaranteed water arrival. | High | The irrigation engine implements probabilistic effective rainfall discounting: $P_{\text{prob}} = P_{\text{forecast}} \times (\text{PoP} / 100)$, deducts 3.2 mm initial abstraction ($I_a$), and caps infiltration at available root storage deficit. |
| **SCI-04** | Soil Physics | **Soil Texture Heterogeneity:** Available Water Capacity (AWC) is calibrated across 12 standard USDA/FAO soil classes. Sub-field variance and compaction hardpans cannot be detected from orbit. | Low-Medium | Provides soil texture selection parameter across irrigation and fertilizer engines. Recommends local extension soil testing where high compaction is suspected. |
| **SCI-05** | Remote Sensing | **Static Fallback Raster Cache:** Legacy prototypes previously fell back to static Field 1 results for all fields. | **RESOLVED** | **Strict Field ID Gating:** Raster cache payload is validated; any entry from a mismatched field ID is strictly rejected. No cross-field fallback. |
| **SCI-06** | Remote Sensing | **ISRO LISS-III Constant Reflectance:** Prototypes previously returned hardcoded reflectance constants (0.054, 0.584, 0.83). | **RESOLVED** | Hardcoded reflectance completely eliminated. Online=N products return `ORDER_REQUIRED` with official portal link; Online=Y products process downloaded GeoTIFFs. |
| **SCI-07** | Remote Sensing | **ISRO Bhoonidhi STAC Intersects Gateway Bug:** APISIX 3.9.1 gateway returns empty HTTP 200 body when GeoJSON `intersects` geometry is sent in the search body. | **RESOLVED** | Adapter sends STAC `bbox` to server and performs exact Shapely polygon intersection filtering client-side. Zero JSON decode errors. |
| **SCI-08** | Remote Sensing | **EOS-04 C-band SAR Regional Scale:** Level-3 Geo-coded Soil Moisture (`STGCSMHTD`) is 500m grid resolution (watershed scale, 1-5 cm depth). | Low (Field Scale) | Real scene metadata retrieved from Bhoonidhi STAC. Uncalibrated moisture values are strictly reported as `measured_value: null` and `data_type: UNAVAILABLE`; field irrigation couples with 10m FAO-56 water balance. Zero fabricated moisture numbers. |

---

## 3. ANDROID CLIENT & RUNTIME ISSUES

| ID | Component | Finding / Issue | Severity | Status / Resolution |
|---|---|---|---|---|
| **NET-01** | `ApiClient.kt` / `GeoComponents.kt` | **Base URL Reversion on App Restart:** Setting Host IP previously reverted to default localhost on process death. | **RESOLVED** | Automatic `SharedPreferences` persistence implemented via `setAndPersistBaseUrl()`. Re-loaded on app initialization. |
| **NET-02** | `ApiClient.kt` | **Read Timeout:** Previous 6s read timeout caused `SocketTimeoutException` on slow external STAC queries. | **RESOLVED** | Increased to 15 seconds with configurable backoff in `ApiClient.kt`. |
| **API-01** | `backend/main.py` | **`interpret_ndvi` Null Crash:** Missing NDVI or `None` previously crashed with `TypeError: '>=' not supported`. | **RESOLVED** | Handled `None`, `NaN`, `Inf`, and invalid strings safely in `satellite_engine.py`. Emits explicit `No Satellite Observation` / `Unavailable` state. |
| **API-02** | `backend/main.py` | **Copernicus Adapter Static Method Call:** `query_latest_scene()` previously invoked statically without instance. | **RESOLVED** | Adapter explicitly instantiated (`adapter = CopernicusSentinelAdapter()`) across all endpoints. |
| **SEC-01** | `AndroidManifest.xml` | **`android:allowBackup="false"`:** Disabled to prevent unauthorized ADB backup extraction of application data. | Low | **RESOLVED** in manifest. |
| **SEC-02** | `network_security_config.xml` | **Cleartext Traffic Scope:** Whitelisting local development IPs (`10.0.2.2`, `172.23.176.200`, `127.0.0.1`) only for debug builds; production builds enforce HTTPS. | High | **RESOLVED**. Configured in `app/src/debug/res/xml/network_security_config.xml`. |
| **SEC-04** | `ForgotPasswordActivity` | **Password Reset Email Delivery:** UI transparently states email delivery is unconfigured on server and prompts to contact administrator. Never fabricates delivery. | Medium | **RESOLVED**. Implemented `/api/v1/auth/forgot-password`. |
| **SEC-06** | `backend/main.py` | **API Rate Limiting:** Sliding-window rate limiting active on `/login` and `/register`. | Medium | **RESOLVED**. Enforced via `InMemoryRateLimiter`. |
| **SEC-07** | `auth_service.py` | **PBKDF2 Password Hashing:** 600,000 iterations enforced with automatic database migration. | Medium | **RESOLVED**. Enforced via `auth_service.py`. |
| **MAP-01** | `InteractiveSatelliteFarmMap.kt` | **Map Fullscreen Expansion:** Zero-recreation edge-to-edge fullscreen map view with Android system back button support. | Medium | **RESOLVED**. Fully operational. |


---

## 4. REGRESSION RISKS & EVALUATION SAFEGUARDS

1. **MapLibre Native OpenGL Surface:** Compose must preserve MapView lifecycle hooks (`onStart`, `onResume`, `onPause`, `onStop`, `onDestroy`) during fullscreen transitions to prevent EGL surface destruction crashes.
2. **PostgreSQL 18 Fail-Fast:** `database.py` will raise `RuntimeError` if PostgreSQL 18 is not running. Always start the PostgreSQL server before launching Uvicorn.
3. **ADB Reverse Rule:** Always execute `adb reverse tcp:8000 tcp:8000` when connecting a physical phone over USB before launching the demonstration.
