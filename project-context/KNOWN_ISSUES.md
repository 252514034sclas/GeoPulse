# GEOPULSE — KNOWN ISSUES & LIMITATIONS

**Last Updated:** November 30, 2026  
**Repository:** `252514034sclas/GeoPulse`  
**Current Status:** Authoritative Issue Register for December 2, 2026 Evaluation  

---

## 1. NOTIFICATION & SCHEDULER SUBSYSTEM STATUS

In accordance with the November 30, 2026 notification delivery closure audit, the exact status of the notification and scheduler subsystem is documented below:

| Capability / Component | Verified Status | Detailed Operational Reality |
|---|---|---|
| **Weather Decision Generation** | **Reported tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water deficit, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil & English Advisories** | **Reported tested** | Decision engine outputs dual-language advisories with authentic agricultural terminology (e.g. *மருந்து தெளிக்க சாதகமற்ற வானிலை*). |
| **PostgreSQL Persistence** | **Reported tested** | Generated advisories and delivery tracking logs are committed to `notification_events` and `notification_deliveries` tables with foreign keys and deduplication hashes. |
| **Multi-Worker Advisory Locking** | **Reported tested** | PostgreSQL session-level distributed advisory lock (`SELECT pg_try_advisory_lock(88291044)`) prevents concurrent workers from running duplicate evaluations. |
| **Scheduler Restart Recovery** | **Reported tested** | Scheduler queries `NotificationEventModel.created_at` on startup to recover `_last_run_at` and `_last_daily_run_date`, preventing duplicate morning runs after server restarts. |
| **Quiet-Hours Emergency Bypass** | **Reported tested** | CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW and MEDIUM routine advisories are suppressed during quiet hours. |
| **FCM HTTP v1 Configuration** | **Implemented / tested in simulation** | Environment variable credential loading (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) verified. Real-time status reported at `GET /api/v1/notifications/fcm/status`. |
| **Live Remote FCM Delivery** | **Pending production credentials and cloud verification** | Backend operates in `SIMULATION_MODE`. No production Google Service Account key is configured in the environment. Real FCM messages are NOT transmitted across the public internet to Google FCM servers. |
| **In-Process Scheduler** | **Implemented / tested** | Asynchronous in-process timer daemon running inside Uvicorn, evaluating daily at 06:00 IST in `Asia/Kolkata`. |
| **External Cloud Scheduler** | **Not deployed** | Dedicated cloud cron/scheduler infrastructure (e.g., AWS EventBridge, GCP Cloud Scheduler, Celery Beat) is not deployed in this environment. |
| **Emulator Notification UI** | **Reported verified** | Tested on `emulator-5554` (`sdk_gphone16k_x86_64`); in-app Alert Center (Screen 10) successfully renders active bilingual advisories. |
| **Physical Fleet Delivery** | **Pending** | Multi-device physical fleet acceptance testing remains pending live production rollout. Tested on individual test phone via ADB bridge. |

---

## 2. SCIENTIFIC & PHYSICAL LIMITATIONS

| ID | Domain | Limitation Description | Impact & Severity | Mitigation Strategy |
|---|---|---|---|---|
| **SCI-01** | Remote Sensing | **Monsoon Cloud Occlusion:** Heavy cloud cover (>80% cloud pixels) during active monsoon periods prevents optical Sentinel-2 MSI surface reflectance observation. | High (Seasonal) | SCL (Scene Classification Layer) cloud masking automatically filters corrupted pixels. When optical cloud interference exceeds 35%, the system tags the scene as cloudy and falls back to modeled FAO-56 Soil Water Balance calculations. |
| **SCI-02** | Remote Sensing | **Optical/SWIR Penetration Depth:** Optical and short-wave infrared (SWIR Band 11 / 1.6 µm) sensors perceive only a microscopic optical skin depth of the foliage canopy and topsoil layer. They cannot penetrate 30–120 cm into the root zone. | Medium | Clarified scientific provenance across all endpoints and UI cards. NDMI is accurately labeled as "Canopy Liquid Water Content Index". Root-zone moisture is hydrologically modeled using FAO-56 Penman-Monteith water balance. |
| **SCI-03** | Hydrology | **Precipitation Forecast Uncertainty:** Meteorological rain forecasts represent numerical model probabilities (PoP), not guaranteed water arrival. | High | The irrigation engine implements probabilistic effective rainfall discounting: $P_{\text{prob}} = P_{\text{forecast}} \times (\text{PoP} / 100)$, deducts 4.0 mm initial abstraction ($I_a$), and caps infiltration at available root storage deficit. Advisory prompts: "Re-evaluate soil moisture 24h after rainfall ceases." |
| **SCI-04** | Soil Physics | **Soil Texture Heterogeneity:** Available Water Capacity (AWC) is generalized across 12 standard USDA/FAO soil classes (e.g., 170 mm/m for loam, 80 mm/m for sand). Sub-field variance and compaction hardpans cannot be detected from orbit. | Low-Medium | Provides soil texture selection parameter across irrigation and fertilizer engines. Recommends local extension soil testing where high compaction is suspected. |
| **SCI-05** | Remote Sensing | **Static Fallback Raster Cache:** When live STAC reflectance bands are not downloaded, Copernicus adapter falls back to `real_raster_results.json`, which contains verified data for Field 1 (`North Sector Alpha`). Other fields receive Field 1's values in fallback mode. | Medium | Explicitly labeled as cached fallback in `SATELLITE_DATA_METHODOLOGY.md`. Full dynamic tile downloading requires cloud tile processing workers. |
| **SCI-06** | Remote Sensing | **ISRO LISS-III Constant Reflectance:** `isro_bhoonidhi_adapter.py` uses fixed optical band constants (`b3_red=0.054`, `b4_nir=0.584`), returning NDVI 0.83 for every ISRO observation. | Medium | Explicitly documented in `SATELLITE_DATA_METHODOLOGY.md`. Full dynamic band calculation requires live Bhoonidhi STAC raster download credentials. |

---

## 3. ANDROID CLIENT & RUNTIME ISSUES

| ID | Component | Finding / Issue | Severity | Status / Workaround |
|---|---|---|---|---|
| **NET-01** | `ApiClient.kt` / `GeoComponents.kt` | **Base URL Reversion on App Restart:** Setting Host IP (`http://172.23.176.200:8000/`) in settings updates `ApiClient.baseUrl` in memory only without calling `setAndPersistBaseUrl()`. Process kill causes app to revert to `http://127.0.0.1:8000/`. | High (P0 for evaluation) | **Workaround for Demo:** Execute `adb reverse tcp:8000 tcp:8000` via USB cable so phone connects via `127.0.0.1:8000/` without needing to re-configure host IP on restart. |
| **NET-02** | `ApiClient.kt` | **Strict 6-Second Read Timeout:** OkHttp `readTimeout` is set to 6 seconds. If external APIs (such as ISRO Bhoonidhi STAC) take >6 seconds, client aborts with `SocketTimeoutException`. | Medium (P1) | Recommended fix: Increase `readTimeout` to 15 seconds in `ApiClient.kt`. |
| **API-01** | `backend/main.py` | **`interpret_ndvi` Null Crash:** In `get_field_satellite_health`, `scene.get("crop_health_index", 0.72)` evaluates to `None` when STAC returns `{"crop_health_index": None}`, causing `interpret_ndvi(None)` to raise `TypeError: '>=' not supported`. | High (P0 for evaluation) | Recommended fix: Default `raw_ndvi` to `0.72` if `None`. Workaround for demo: Display Map view and Crop Health summary card rather than opening secondary screen. |
| **API-02** | `backend/main.py` | **Copernicus Adapter Static Method Call:** `get_live_copernicus_satellite` calls `CopernicusSentinelAdapter.query_latest_scene()` without instantiating the class, shifting arguments and raising `TypeError: missing 'max_lat'`. | High (P0 for evaluation) | Recommended fix: Instantiate `adapter = CopernicusSentinelAdapter()` before calling method. |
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
