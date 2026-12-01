# Changelog

All notable changes to the **GeoPulse** precision agriculture platform will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

---

## [Unreleased]

### Planned
- Dedicated cloud cron scheduler deployment (AWS EventBridge / GCP Cloud Scheduler) for background evaluations.
- Multi-device physical fleet acceptance rollout across farmer cohorts in Tamil Nadu.
- Live production Google Cloud service account provisioning for remote FCM push delivery.

---

## [1.1.0] - 2026-11-30

### Added
- **ISRO / NRSC Bhoonidhi Satellite Ingestion:** Official integration with the Bhoonidhi STAC gateway (`https://bhoonidhi-api.nrsc.gov.in`).
  - Dynamic discovery of 63 live collections (`ResourceSat-2_LISS3_L2`, `ResourceSat-2A_LISS3_L2`, `EOS-04_SAR-MRS_L2A`, `EOS-04_SAR-MRS_L2B`, `EOS-04_SAR-MRS_SM`).
  - Memory-mapped GeoTIFF window extraction and UTM Zone 44N projection for 23.5m LISS-III bands (B2 Green, B3 Red, B4 NIR, B5 SWIR).
  - Accurate derivation of uncalibrated DN-ratio NDVI and NDMI indices with zero-fill and 10-bit saturation masking.
  - Automated database persistence of verified Bhoonidhi observations into `models.SatelliteRecordModel`.
  - Duplicate download avoidance mechanism re-using verified local archives to shield against Bhoonidhi gateway rate limits.
- **AI Agricultural Prediction & Fallback Engine:** Multi-source agricultural intelligence system operating independently of optical satellite availability.
  - Continuous FAO-56 Soil Water Balance tracking root-zone water depletion ($D_r$), Readily Available Water ($RAW$), and dynamic phenological $K_c$.
  - Growing Degree Day (GDD) thermal time modeling for crop phenology and projected harvest windows.
  - Stull (2011) psychrometric Delta T ($\Delta T = T_{dry} - T_w$) and wind drift evaluation for pesticide/fertilizer spray windows.
  - Vegetation trend trajectory analysis enforcing a strict $\ge 2$ scene guard (no single-scene extrapolation).
- **Automated GitHub Releases & APK Distribution:**
  - Automated release workflow (`.github/workflows/release-publish.yml`) triggered by semantic version tags (`v*.*.*`).
  - Secure keystore restoration and v2 APK signature verification with immediate credential shredding.
  - Automated SHA-256 generation, changelog extraction, and artifact publishing.
  - Comprehensive open-source contributor onboarding guide (`CONTRIBUTING.md`).
- **Real FCM Push Notification Delivery Subsystem:**
  - 5 configured Android notification channels: `geopulse_critical`, `geopulse_weather`, `geopulse_irrigation`, `geopulse_crop_health`, `geopulse_agronomy`.
  - Runtime `POST_NOTIFICATIONS` permission check on Android 13+ (API 33+).
  - Single-top deep-link intent routing via `onNewIntent` and `FLAG_ACTIVITY_SINGLE_TOP`.
  - In-process asyncio background scheduler running daily at 06:00 IST in `Asia/Kolkata`.
  - Distributed PostgreSQL advisory locks (`pg_try_advisory_lock(88291044)`) preventing multi-worker race conditions.
  - Scheduler restart recovery tracking `_last_run_at` and `_last_daily_run_date` across server restarts.

### Changed
- **Bhoonidhi STAC Gateway Compatibility:** Switched to server-side bounding box (`bbox`) queries with client-side Shapely polygon intersection to prevent APISIX 3.9.1 empty response crashes.
- **Cross-Platform Setup Documentation:** Completely rewritten `README.md`, `BACKEND_SETUP.md`, `ANDROID_SETUP.md`, and `LOCAL_DEVELOPMENT.md` removing machine-specific paths and adding Windows, macOS, and Linux instructions.
- **Zero-Setup Quick Start:** Added explicit SQLite (`sqlite:///./geopulse.db`) default configuration for instant developer evaluation without installing PostgreSQL.

### Fixed
- **`interpret_ndvi` Null Crash:** Protected against `None`, `NaN`, `Inf`, and invalid strings in `satellite_engine.py`, returning explicit `No Satellite Observation` status without throwing `TypeError`.
- **Copernicus Sentinel Adapter Instantiation:** Fixed missing instance call by explicitly instantiating `CopernicusSentinelAdapter()` across all satellite routes.
- **Multi-Source Keyword Argument:** Added `collections` parameter to `IsroBhoonidhiAdapter.search_field()` to prevent `TypeError` during multi-collection STAC queries.
- **Base URL Reversion:** Implemented persistent storage in Android `SharedPreferences` via `setAndPersistBaseUrl()`, preventing URL reset on app death.
- **HTTP Read Timeouts:** Increased Retrofit read timeout to 15 seconds with exponential backoff for slow external satellite gateways.

### Security
- **PBKDF2 Password Hashing:** Upgraded password hashing to OWASP-recommended 600,000 rounds with automatic legacy migration.
- **Zero Secrets Enforcement:** Added `.gitignore` rules for `backend/data/`, satellite GeoTIFFs, and ZIP archives.
- **API Rate Limiting:** Enforced sliding-window rate limiting on `/login`, `/register`, and `/satellite/bhoonidhi/download`.

### Known Limitations
- **EOS-04 C-band SAR Soil Moisture:** Level-3 Soil Moisture (`STGCSMHTD`) is a regional 500m grid product ($1 - 5\text{ cm}$ surface depth). GeoPulse strictly returns `measured_value: null` and `data_type: UNAVAILABLE` when uncalibrated, coupling field irrigation advice with 10m FAO-56 hydrological water balance modeling.
- **Monsoon Cloud Occlusion:** Active monsoon cloud cover (>30%) occludes optical Sentinel-2 imagery; system automatically triggers continuous FAO-56 water balance fallback.
- **Firebase Simulation Mode:** The committed `google-services.json` contains a development template. Remote push delivery requires provisioning a genuine Google Cloud service account key.

---

## [1.0.0-rc1] - 2026-11-23

### Added
- **Initial Frozen Release Candidate:**
  - Tag: `v1.0.0-rc1` (commit `2083d56afe126cc6d5182013f7c388b1cd5599ac`).
  - Signed release APK: `app-release.apk` (SHA-256: `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`).
  - Signing Certificate: `464070a93c24bfd9bf67f4b6e9f777cf470aec4009ea3c710c3d8e8f849f8143` (`CN=GeoPulse Production Release`).
- **30 Practical Farmer Screens:** Jetpack Compose UI covering field boundaries, weather forecasts, spray safety windows, irrigation demands, crop health, mandi market prices, and expense tracking.
- **Bilingual Localization:** 100% UI coverage in Tamil (தமிழ்) and English with instant runtime switching.
- **MapLibre Native GIS Map:** High-resolution satellite basemaps and interactive parcel polygon tracing.
- **FastAPI Core:** Initial REST API with 61 endpoints, PostgreSQL 18 + PostGIS spatial modeling, and JWT authentication.
