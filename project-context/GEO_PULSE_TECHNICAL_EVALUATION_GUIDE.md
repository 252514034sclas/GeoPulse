# GeoPulse — Complete Technical Evaluation Preparation Guide

> **Prepared:** 2026-12-08 (Read-Only Source Code Audit)  
> **Repository State:** Branch `fix/android-map-data-layout-bugs` (HEAD `9ae9248e40df8c0c2b58bf6304c31ecb2880dc2f`; contains uncommitted fixes and documentation across 31 modified + 35 untracked files).  
> **Frozen Release Baseline Preserved:** Tag `v1.0.0-rc1` (`2f54e627bf4de272bebd04ec730a6aa32cc2a4ae`) | Release APK SHA-256 `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`.  
> **Accuracy Guarantee:** Every class, function, endpoint, database column, formula, test count, bug, and limitation below was verified directly in the GeoPulse source tree. Unimplemented or unverified items are labeled explicitly.

---

## Table of Contents
1. [Project Overview](#1-project-overview)
2. [Android Application](#2-android-application)
3. [Web Application](#3-web-application)
4. [Backend (FastAPI)](#4-backend-fastapi)
5. [Database & Migrations (PostgreSQL / SQLite / Alembic)](#5-database--migrations-postgresql--sqlite--alembic)
6. [GIS & Satellite Remote Sensing](#6-gis--satellite-remote-sensing)
7. [Weather & Agricultural Science](#7-weather--agricultural-science)
8. [AI & Intelligence (Honest Audit)](#8-ai--intelligence-honest-audit)
9. [Firebase & Notifications (FCM)](#9-firebase--notifications-fcm)
10. [Security Architecture & Limitations](#10-security-architecture--limitations)
11. [Testing, CI/CD & Deployment Status](#11-testing-cicd--deployment-status)
12. [104 Technical Viva Questions & Answers](#12-104-technical-viva-questions--answers)
13. [Important Evaluation Panel Questions](#13-important-evaluation-panel-questions)
14. [Concise One-Page Memorisation Sheet](#14-concise-one-page-memorisation-sheet)

---

## 1. Project Overview

### Problem Statement
Smallholder farmers—particularly across Tamil Nadu and South India—face high day-to-day operational risk from unseasonal heat/wind squalls, erratic rainfall, depleting groundwater, and chemical spray drift. Existing consumer farm apps frequently either fabricate synthetic "NDVI / soil moisture" figures during cloud cover or provider outages, offer generic crop advice without parcel boundaries or soil/stage context, or expose English-only workflows that are difficult for regional farmers to act upon.

### Objectives
1. **Parcel-True Geospatial Onboarding:** Let farmers trace real farm parcels on satellite/hybrid maps, verify agricultural land suitability before registration, and export RFC 7946 GeoJSON boundaries.
2. **Evidence-Grounded Agronomy & Meteorology:** Combine Sentinel-2 L2A / ISRO LISS-III Earth observation, Open-Meteo numerical weather forecasts, FAO-56 water balance equations, Stull (2011) psychrometric spray safety, and ICAR/TNAU agronomic rules into clear daily actions.
3. **Zero-Fabrication Data Honesty:** Explicitly separate measured, user-reported, model-estimated, historical, and unavailable states so the app never passes off guessed values as live sensor readings.
4. **Bilingual Accessibility (English & Tamil):** Deliver core UI workflows, agricultural alerts, and guided recommendations in both English and Tamil (`தமிழ்`) across Android and Web clients sharing a single FastAPI backend.

### Target Users
- **Smallholder Farmers (Primary):** Plot boundary mapping, daily watering/spraying decisions, Tamil alerts, Soil Health Card overrides, physical check-ins, and mandi reference prices.
- **Agronomists & Agricultural Extension Researchers (Secondary):** Multi-source STAC/COG provenance inspection, FAO-56 water-balance metrics, crop calendars, and open-source GIS workflows.

### Main Features (Implemented vs. Partial/Planned)
| Feature Area | Implemented Status | Where Implemented | Notes / Caveats |
|---|---|---|---|
| **JWT Auth & Password Reset** | Implemented (Password Reset email requires SMTP) | `backend/services/auth_service.py`, `backend/main.py` | Returns `DELIVERY_UNAVAILABLE` honestly when SMTP is not configured (`backend/.env` has no SMTP vars). |
| **Interactive Polygon Drawing & Land Validation Gate** | Implemented | `MapLibreGisMap.kt`, `FieldMapLibre.tsx`, `land_validation_service.py` | Has `used_mirror` `NameError` bug in `_fetch_osm_evidence` (`land_validation_service.py:298`) and lacks DEM/slope/water/forest OSM queries. |
| **Multi-Source Satellite & COG Windowing** | Implemented (Metadata + Pixel COG cache/worker) | `raster_processing_service.py`, `bhoonidhi_raster_service.py`, `multi_source_satellite_service.py` | EOS-04 SAR soil moisture/indices return `NOT_IMPLEMENTED`. Live `multi-source` does not auto-download Sentinel-2 COGs unless cached. |
| **FAO-56 Water Balance & Paddy vs. Upland Irrigation** | Implemented | `irrigation_engine.py`, `unified_intelligence_service.py` | Uses Open-Meteo ET0 / NRCS CN=80 effective rain on `/irrigation`, but `AgriculturalDecisionEngine` passes hardcoded `et0=4.8`. |
| **Open-Meteo Live Weather & Spray Safety** | Implemented | `open_meteo_adapter.py`, `weather_engine.py`, `agricultural_prediction_engine.py` | Includes 7-day forecast, ERA5 92-day archive, Stull (2011) $\Delta T$, wind gust caps. |
| **Fertilizer, Sowing & Knowledge Guides** | Implemented | `fertilizer_calculator.py`, `seed_sowing_engine.py`, `agri_knowledge_service.py` | ICAR/TNAU tables + Soil Health Card NPK overrides. |
| **Bilingual EN/TA UI & FCM Push Alerts** | Implemented (Android FCM; Web foreground browser `Notification` only) | `GeoLanguageManager.kt`, `GeoPulseFirebaseMessagingService.kt`, `fcm_service.py`, `NotificationsSettingsPages.tsx` | Web has no Firebase SDK/service worker push; physical Android hardware GMS delivery not yet verified (`emulator-5554` only). |
| **Market Rates & Farm Budget** | Partially Implemented | `agmarknet_adapter.py`, `main.py` | Live AGMARKNET requires API key; `/api/v1/budget/summary` uses hardcoded `total_acres * 820.0` placeholder revenue. |
| **Account Deletion** | Not Implemented | `GeoStrings.kt` (`screen30Subtitle` text only) | Advertised in Android Screen 30 subtitle string, but no backend/UI delete-account flow exists. |

### What Makes GeoPulse Different
1. **Explicit Provenance Tiering:** Responses tag data as `MEASURED`, `USER_REPORTED`, `MODEL_ESTIMATED`, `HISTORICAL`, `AI_INFERRED` (heuristic/rule inference), or `UNAVAILABLE` instead of silently showing synthetic defaults.
2. **Lightweight Zero-GDAL Raster Pipeline:** Streams compressed Sentinel-2 Cloud-Optimized GeoTIFF (COG) byte-range tiles via `tifffile` + `zlib` + `shapely.contains_xy` + custom pure-Python Transverse Mercator (`latlon_to_utm`), avoiding heavy `GDAL`/`rasterio` native binary installs.
3. **Soil Health Card & Farmer Check-In Overrides:** Farmers log standing water, rain, manual soil feel, or Soil Health Card N-P-K tests (`POST /api/v1/fields/{id}/observations`), immediately recalibrating model estimates without paid IoT hardware.
4. **Land Suitability Rejection Before Agronomy:** Prevents non-agricultural buildings/commercial roofs from generating misleading irrigation or crop plans (`HTTP 422` when `BUILT_UP` or `MIXED`).

### Complete System Architecture
```mermaid
flowchart TB
    subgraph Clients["Shared Multi-Platform Clients"]
        AND["Android Native Client\nKotlin 2.2.10 · Jetpack Compose · MapLibre 11.11\nRetrofit 2 + OkHttp 4 · Firebase Messaging 33.12"]
        WEB["GeoPulse-Web Client (web/, separate repo)\nReact 19 · TypeScript 5.7 · Vite 6\nTanStack Query · MapLibre GL 5 · Recharts"]
    end

    subgraph Backend["FastAPI Backend (Python 3.11+ · Port 8000 · backend/main.py)"]
        API["80 Route Decorators\nCustom HS256 JWT + PBKDF2-SHA256 (600k)\nInMemoryRateLimiter · Strict Anti-IDOR"]
        DOM["Agronomic & Intelligence Services\nIrrigationEngine (FAO-56) · FertilizerCalculator\nSeedSowingEngine · AgriculturalDecisionEngine\nUnifiedIntelligenceService · AgriculturalPredictionEngine"]
        GEO["GIS & Raster Services\nGeospatialEngine · LandValidationService\nRasterProcessingService · BhoonidhiRasterService"]
        SCHED["NotificationSchedulerService (asyncio 30s loop, IST)\nFirebase Admin SDK (HTTP v1 + Retry/Deactivate)"]
    end

    subgraph Data["Persistence Layer (backend/database.py)"]
        PG[("PostgreSQL 18 (Prod / Strict Fail-Fast)\n17 SQLAlchemy Models · pg_try_advisory_lock(88291044)\n4 Alembic Migrations (+ startup phase1 helper)")]
        SQL[("SQLite geopulse.db (CI / Dev Fallback)")]
    end

    subgraph External["External APIs & Cloud Services"]
        OM["Open-Meteo Forecast & ERA5 Archive (Keyless)"]
        STAC["Microsoft Planetary Computer STAC + SAS\nSentinel-2 L2A & ESA WorldCover 10m COGs (Keyless)"]
        OSM["OpenStreetMap Overpass Mirrors"]
        ISRO["ISRO NRSC Bhoonidhi STAC / LISS-III (Credentials)"]
        NASA["NASA POWER Agroclimatology"]
        AGM["AGMARKNET / data.gov.in (API Key)"]
        FCM["Firebase Cloud Messaging HTTP v1 (com-geopulse-app-1b5ef)"]
        SMTP["SMTP Server (Password Reset, optional)"]
    end

    AND -- "HTTPS / JSON + Bearer JWT" --> API
    WEB -- "HTTPS / JSON + Bearer JWT" --> API
    FCM -- "Push Notification + Data" --> AND
    API --> DOM
    API --> GEO
    SCHED --> DOM
    SCHED --> FCM
    API --> PG
    API --> SQL
    SCHED --> PG
    GEO --> STAC
    GEO --> OSM
    GEO --> ISRO
    DOM --> OM
    DOM --> NASA
    DOM --> AGM
    API --> SMTP
```

---

## 2. Android Application

### Kotlin & Jetpack Compose Architecture
- **Stack (`gradle/libs.versions.toml`, `app/build.gradle.kts`):** Kotlin `2.2.10` with Compose compiler plugin, AGP `9.4.1`, `minSdk = 26`, `compileSdk = 37`, `targetSdk = 37`, `versionCode = 1`, `versionName = "1.0"`, Java 11 bytecode.
- **Core Libraries:** Compose BOM `2026.02.01`, `activity-compose:1.13.0`, `core-ktx:1.19.1`, `lifecycle-runtime-ktx:2.11.0`, `material-icons-extended`, `retrofit:2.11.0`, `converter-gson:2.11.0`, `okhttp3:logging-interceptor:4.12.0`, `org.maplibre.gl:android-sdk:11.11.0`, Firebase BOM `33.12.0` (`firebase-analytics`, `firebase-messaging`).
- **Bootstrap (`app/src/main/java/com/geopulse/app/GeoPulseApplication.kt`):** `GeoPulseApplication.onCreate()` calls `ApiClient.initFromContext(this)`, `UserSession.initSession(this)`, and `ThemePreferences.init(this)`. No Hilt/Koin DI framework or Room local SQLite database is used; state relies on Compose state, Retrofit/repository calls, singleton managers, and `SharedPreferences`.

### Activities & Navigation
- **Manifest (`app/src/main/AndroidManifest.xml`):** `allowBackup="false"`, `@xml/network_security_config`, `FileProvider` (`${applicationId}.fileprovider` over `files/exports/`). Only `MainActivity` is `android:exported="true"`; all other 30 activities are `exported="false"`.
- **Entry & Auth Activities:**
  - `MainActivity.kt`: Headless intent router (`onCreate`, `onNewIntent`). Initializes theme, language, API client, session, and FCM notification channels; requests `POST_NOTIFICATIONS` on Android 13+; registers FCM token via `GeoPulseFirebaseMessagingService.registerDeviceWithBackend`. `handleNotificationRouting` checks `ALLOWED_DESTINATIONS`, ensures `isLoggedIn || isPublicDestination`, validates `FIELD_ID` against `UserSession.isFieldOwned`, and strips `auth_token`, `token`, `user_id`, `email`, `password`, `api_key` before forwarding extras (else opens `SplashActivity`).
  - `SplashActivity.kt`: 1800ms logo pulse -> `Screen7Activity` if logged in, else `WelcomeActivity`.
  - `WelcomeActivity.kt` & `OnboardingActivity.kt`: EN/TA toggle, 3-step animated onboarding -> `LoginActivity`.
  - `LoginActivity.kt`, `CreateAccountActivity.kt`, `ForgotPasswordActivity.kt`: Call `ApiClient.service.login`, `register`, and `GeoPulseRepository.requestPasswordReset`. `CreateAccountActivity` collects full name, farm name, email, and password (`phone` in `RegisterRequestDto` is not exposed in UI). `ForgotPasswordActivity` surfaces `ForgotPasswordResponseDto.message` and `emailSent` without faking success.
- **Primary 4-Tab Shell (`Screen7Activity.kt`):**
  - Renders a `Column` containing an optional offline connectivity banner (`ConnectivityManager`) and a 4-page `HorizontalPager` (`weight(1f)`) stacked cleanly above `DraggableBottomDock`:
    - Page 0: `PremiumHomeScreen` (`ui/premium/PremiumComponents.kt`)
    - Page 1: `FullGisMapTab` (`Screen7Activity.kt:382`)
    - Page 2: `FullAdvisoryTab` (`Screen7Activity.kt:1385`)
    - Page 3: `FullProfileSettingsTab` (`Screen7Activity.kt:1956`)
  - Supports `TARGET_TAB` routing in `onNewIntent`, triggers `NotificationRepository.syncWithBackend`, seeds task/weather alerts locally, and handles logout (`unregisterDeviceWithBackend` -> `UserSession.clearSession` -> `LoginActivity`).
- **Tab Mirror & Secondary Screens (`Screen8Activity.kt`–`Screen30Activity.kt`):**
  - `Screen8Activity`, `Screen9Activity`, `Screen10Activity`: Standalone wrappers rendering `FullGisMapTab`, `FullAdvisoryTab`, and `FullProfileSettingsTab` directly for deep-links and backstack navigation.
  - `Screen11Activity`–`Screen30Activity`: Each is a thin `ComponentActivity` invoking `GeoDetailScreenContent(...)` (`GeoComponents.kt:4551`), which routes by substring match on title (`GeoComponents.kt:4621-4648`):
    - `Screen11` Vegetation Health (`getSatelliteHealth`) | `Screen12` Soil Moisture (`getSatelliteMoisture`) | `Screen13` Irrigation Timing (`getIrrigationPlan`) | `Screen14` Weather & Spraying (`getWeatherCurrent`, `getSprayWindow`, `getWeatherHistory`) | `Screen15` Pest Advisory (static IPM checklist) | `Screen16` Yield Estimator (`SecondaryScreenHelper.evaluateYieldEstimate`) | `Screen17` Field Boundary (`FieldBoundarySummarizer.summarize`) | `Screen18` Crop Calendar (`getSowingRecommendation`) | `Screen19` Field Operations (`evaluateFieldWorkability`) | `Screen20` Fertilization Plan (`calculateFertilizer`) | `Screen21` Harvest & Storage (static `<14%` storage guide) | `Screen22` Farm Budget (read-only `getBudgetSummary`) | `Screen23` My Fields (`getFields`) | `Screen24` Satellite History (single `getSatelliteHealth` point; does **not** call `/satellite/history/{id}`) | `Screen25` Organic Soil (`evaluateOrganicSoil`) | `Screen26` Agronomist Chat (`askAgronomist`, `getCropAdvisory`, quick dry/moist `submitObservation`, Kisan Call Center `tel:18001801551`) | `Screen27` Market Commodity (`getMandiRates`, `getMarketGuidance`) | `Screen28` Notification Center (title `"Weather & Crop Warning Center"` matches `"Warning"` at `GeoComponents.kt:4623`) | `Screen29` App Settings & Map Config | `Screen30` Data Privacy & RFC 7946 GeoJSON Export (`FileProvider`).
  - **Unused Legacy Code:** `BaseScreenActivity.kt`, `HotspotData.kt`, and `GeoComponents.kt:GeoBottomBar` (lines 316–346) remain from an earlier prototype and are unused.

### UI Components, Theme & Localization
- **Theme (`ui/theme/Color.kt`, `Theme.kt`, `Type.kt`):** `ThemePreferences` (`SYSTEM`, `LIGHT`, `DARK`) persisted in `"geopulse_theme_prefs"`. Palette: Deep Pine `#101510`, Leaf Green `#2E7D32`, Lime `#4CAF50`, Light surface `#F8F9F5`. `WindowCompat.getInsetsController` manages system bar contrast.
- **Reusable Components (`GeoComponents.kt`, `ui/premium/PremiumComponents.kt`):** `glassSurface`, `GeoTopBar`, `MetricChip`, `DraggableBottomDock` (finger-drag interpolation + velocity `>= 450 px/s` snap via `calculateDragTargetPage`), `ExpandableScientificDetails`, `EmptyFieldStateCard`, `FieldSelectorHeader`. (`QuickActionsSection` at `PremiumComponents.kt:1129` and `FieldIntelligenceSummaryCard` at `GeoComponents.kt:4771` are dead/unreferenced composables.)
- **Bilingual EN/TA (`util/GeoLanguageManager.kt`, `GeoStrings.kt`, `SecondaryScreenModels.kt`):** `GeoLanguageManager.currentLanguage` (`mutableStateOf`) updates Compose trees reactively, persists to `"geopulse_language_prefs"`, syncs `UserSession.setLanguage` and Android `Configuration.setLocale`.

### API Communication, Auth & Session Management
- **`ApiClient.kt`:** `DEFAULT_PRODUCTION_URL = "https://api.geopulse.app/"`, `DEFAULT_DEV_LOOPBACK = "http://127.0.0.1:8000/"` (used by default when `BuildConfig.DEBUG == true`). Persists custom URL in `"geopulse_network_config"` (blocks `http://` in release builds). Injects `Authorization: Bearer <token>`, logs `HttpLoggingInterceptor.Level.BASIC` (currently even in release), timeouts: 10s connect / 45s read / 30s write. **Gap:** No HTTP `401` interceptor to clear expired sessions automatically.
- **`GeoPulseApiService.kt` & `GeoPulseRepository.kt`:** 29 Retrofit endpoints mapped to `NetworkModels.kt` DTOs. `GeoPulseRepository` catches exceptions gracefully and provides honest offline fallback DTOs (e.g., `fallbackLevel = 5` on soil moisture, `INSPECT_SOIL_FIRST` on irrigation) and distinguishes `FieldCreateOutcome.ValidationRejected` on HTTP 422 land-gate rejections.
- **`UserSession.kt`:** Stored in plain `MODE_PRIVATE` `SharedPreferences` (`"geopulse_user_session"`, not `EncryptedSharedPreferences`). On account switch (`previousUserId > 0 && previousUserId != user.id`), `saveSession` wipes `NotificationRepository`, cancels system tray notifications, removes `KEY_SELECTED_FIELD_ID` and `KEY_OWNED_FIELD_IDS`, and binds `NotificationRepository.bindToUser(context, user.id)`.

### Maps & Field Drawing
- **`MapConfig.kt`:** 5 `BasemapType`s (`SATELLITE` Esri World Imagery, `HYBRID` Esri + Reference overlay, `STREETS` OSM, `DARK_GIS` Carto Dark Matter GL, `LIGHT_GIS` Carto Positron GL). Default camera `(13.0645, 80.2060)`.
- **`GeospatialMath.kt`:** `sanitizeOpenRing`, `calculateGeodesicArea` (spherical excess $R=6,371,008.8\text{ m}$), `hasSelfIntersection` ($O(n^2)$ segment intersection), `latLngListToWkt` (`POLYGON ((lon lat, ...))`), `parseWktToLatLngList`, `parseGeoJsonGeometryToLatLngList`, `getCentroid`, `calculatePerimeterMeters` (Haversine), `FieldBoundarySummarizer`.
- **`InteractiveSatelliteFarmMap.kt` & `MapLibreGisMap.kt`:** Wrap `MapLibre` `MapView` lifecycle, call `requestDisallowInterceptTouchEvent` to prevent `HorizontalPager` gesture interception, clamp zoom at `maxZoomPreference(16.5)` so Esri tiles stay sharp, render GeoJSON polygons (amber outlines if invalid/self-intersecting), capture tap vertices in draw mode (`200 ms` / `1e-6°` dedup), and check `LocationManager.getLastKnownLocation` cleanly on permission grant/denial.

### Known Android Bugs & Technical Debt
1. **Missing `401` session expiration interceptor** in `ApiClient.kt` (expired tokens trigger catch/offline fallbacks silently).
2. **Debug host IP (`http://172.23.176.200:8000/`) button in `GeoComponents.kt:4099`** is blocked by `app/src/debug/res/xml/network_security_config.xml`, which only allows cleartext for `10.0.2.2`, `127.0.0.1`, `localhost`.
3. **Unpersisted / stubbed settings UI:** `FullProfileSettingsTab` (`Screen7Activity.kt:1964-1967, 2132, 2172`) stores notification toggle, area unit, and temp unit only in Compose `remember` state; `AppSettingsSyncModule` (`GeoComponents.kt:3973`) assigns `ThemePreferences.themeMode` without calling `updateThemeMode()`, and rebuilds Retrofit on every keystroke (`GeoComponents.kt:4064`).
4. **Hardcoded draw metadata (`Screen7Activity.kt:766-770`):** Android polygon creation hardcodes `"My Parcel ${zones.size + 1}"` and `"Paddy (Rice)"` (unlike Web's full form).
5. **Partial Tamil coverage:** Several secondary modules (`PestAdvisoryModule`, `HarvestStorageModule`, `FarmBudgetModule`, `MyFieldsModule`, `SatelliteHistoryModule`, `NotificationCenterModule`, `CropCalendarModule`, `FullProfileSettingsTab`) retain English copy.
6. **Release hardening gaps:** R8 optimization disabled (`optimization { enable = false }` in `app/build.gradle.kts:63-65`), plain `SharedPreferences` for JWT, `Level.BASIC` HTTP logging active in release, and `LoginActivity`/`CreateAccountActivity` falling back to `UserDto(id = -1)` if `user` is null.

---

## 3. Web Application

### React & TypeScript Architecture
- **Repository Separation:** Lives in `web/`, `.gitignore`d from the main `GeoPulse` repository and tracked in `GeoPulse-Web`. Uses the exact same FastAPI backend (`/api/v1/*`) and PostgreSQL schema.
- **Stack (`web/package.json`, `web/vite.config.ts`, `web/nginx.conf`):** React `19.0.0`, TypeScript `~5.7.2`, Vite `6.1.0` (dev proxy `/api` & `/health` -> `http://127.0.0.1:8000`; manual vendor chunks `vendor-react`, `vendor-query`, `vendor-charts`, `vendor-maplibre`), `@tanstack/react-query ^5.66.0`, `axios ^1.7.9`, `react-router-dom ^7.1.5`, `maplibre-gl ^5.1.0`, `recharts ^2.15.1`, `lucide-react ^0.475.0`, Tailwind CSS `^3.4.17` (`darkMode: "class"`). `nginx.conf` provides SPA fallback, `/api/` reverse proxy, and security headers.

### Components, Pages & Routing
- **Routing (`web/src/App.tsx`):** All authenticated routes are lazy-loaded via `React.lazy` and wrapped in `ProtectedRoute`:
  - Public: `/login`, `/register`, `/forgot-password` (`AuthPages.tsx`).
  - Protected: `/dashboard` (`DashboardPage.tsx`), `/fields` (`FieldsPage.tsx`), `/satellite` (`SatelliteYieldPage.tsx`), `/irrigation` (`IrrigationSoilPage.tsx`), `/weather` (`WeatherPage.tsx`), `/nutrition-market` (`NutritionMarketPage.tsx`), `/advisory` (`AdvisoryPage.tsx`), `/notifications` (`NotificationsPage`), `/settings` (`SettingsPage`) (both in `NotificationsSettingsPages.tsx`).
- **Core Reusable Components (`web/src/components/`):**
  - `Layout.tsx`: Responsive shell with fixed desktop sidebar (`lg:w-64`), mobile drawer, sticky topbar (`தமிழ்`/`EN` toggle, dark mode, active field selector), `OfflineBanner`, `CropAdviceSubNav` (`/advisory`, `/irrigation`, `/satellite`), and 5-tab mobile bottom nav (`Home`, `My Fields`, `Advice`, `Weather`, `Alerts`).
  - `FieldMapLibre.tsx`: Interactive MapLibre GL JS component (`SATELLITE`, `HYBRID`, `STREETS` via OSM/Esri) with explicit `Marking Corners` vs `Pan & Zoom Only` mode toggle.
  - `LandValidationCard.tsx`, `RecommendationCard.tsx`, `InfoBadge.tsx`, `MotionPrimitives.tsx` (respects `prefers-reduced-motion` via `usePrefersReducedMotion`, `AnimatedNumber`, `ContextualWeatherIcon`, `CropArtBanner`, `DashboardSkeleton`).
- **Styling (`web/src/index.css`):** Deep-emerald glossy glassmorphism CSS tokens (`.gp-card`, `.gp-card-interactive`, `.gp-glass-panel`, `.gp-hero`, `.gp-gloss-inset`, `.gp-btn-primary`, `.gp-btn-secondary`, `.gp-shimmer`, `.gp-badge-attention`).

### State Management, API Integration & Authentication
- **Client (`web/src/api/client.ts`):** `resolveApiBaseUrl()` reads `VITE_API_BASE_URL` or defaults to same-origin `""`. Request interceptor reads `localStorage.getItem("geopulse_web_token")` for `Authorization: Bearer`. Response interceptor catches **HTTP 401**, clears `localStorage`, and invokes registered `AuthContext.clearSession`.
- **Context (`web/src/context/AuthContext.tsx`):** Holds `user`, `token`, `selectedFieldId` (`geopulse_selected_field_id`), `language` (`geopulse_web_lang`), `darkMode` (`geopulse_web_dark`), `isOnline` (`navigator.onLine` + window `online`/`offline` listeners), and bilingual `t(en, ta)` helper. Validates stored JWT at startup via `GET /api/v1/auth/me`.
- **Server Cache:** TanStack Query (`useQuery`, `useMutation`, `queryClient.invalidateQueries`) caches all API responses per key (`["fields"]`, `["dashboard"]`, `["notifications"]`, etc.).
- **Web Notification Constraint:** `NotificationsPage` uses `/api/v1/notifications*` endpoints (including `PUT /api/v1/notifications/preferences`) and triggers browser `new Notification(...)` foreground popups on manual evaluation if `Notification.permission === "granted"`, **explicitly disclosing** that Web lacks Firebase SDK/service-worker closed-screen push.
- **Web Gaps vs. Android:** `FieldsPage` relies on backend `/validate-land` & `/draw` for self-intersection/geodesic checks instead of computing client-side polygon geometry checks before upload; `DashboardPage` quick-create skips pre-validation `/validate-land` and lets `/fields/draw` reject invalid sites.

---

## 4. Backend (FastAPI)

### Architecture (`backend/main.py`, `schemas.py`, `services/`, `adapters/`)
- **Entrypoint:** `FastAPI(title="GeoPulse API", version="2.0.0")` in `backend/main.py` (~2,935 lines, **80 route decorators** across 9 functional groups — monolithic `main.py` without separate `APIRouter` modules, delegating business logic into 20 modules under `backend/services/` and 5 external adapters under `backend/adapters/`).
- **Dependencies (`backend/requirements.txt`):** 16 packages (`fastapi`, `uvicorn`, `pydantic`, `sqlalchemy`, `psycopg2-binary`, `httpx`, `alembic`, `python-dotenv`, `firebase-admin`, `shapely`, `numpy`, `tifffile`, `pyproj` [unused], `pillow`, `PyJWT` [unused], `requests`).

### Request-Response Lifecycle, Error Handling & Startup
1. **Module Load (`main.py:76-126`):** Calls `models.Base.metadata.create_all(bind=engine)`, runs `apply_phase1_schema_migrations()` (adds `fields.soil_type` & `users.token_version` if absent), and mounts `CORSMiddleware` reading `CORS_ALLOWED_ORIGINS` (defaults to localhost `:5173`, explicitly strips wildcard `*` when `allow_credentials=True`).
2. **Startup (`@app.on_event("startup")`, `main.py:171-188`):** Validates `SECRET_KEY` fail-fast via `validate_secret_configuration()`, re-runs `create_all` & `apply_phase1_schema_migrations()`, initializes Firebase Admin SDK (`initialize_firebase()`), and starts `notification_scheduler` daemon (`asyncio` loop). Shutdown cancels scheduler cleanly.
3. **Request Flow:** CORS -> Route match -> FastAPI/Pydantic validation (`schemas.py` -> automatic `422` on type mismatch) -> Dependency injection (`get_db` yields SQLAlchemy `Session`; `get_current_user_strict` or `require_admin_or_internal`) -> Rate limit check (`rate_limiter.check(...)` -> `429`) -> Ownership check (`get_field_with_ownership` -> `404`/`403`) -> Domain service / external adapter -> Pydantic `response_model` serialization -> `finally: db.close()`.
4. **Latent `logger` Defect in `backend/main.py`:** `main.py` never defines a module-level `logger` variable, yet calls `logger.error`/`logger.warning` inside catch blocks on lines **961, 1760, 1976, 2044, and 2693** — any exception entering those catch blocks raises `NameError`.

### Key API Endpoint Groups (`backend/main.py`)
1. **Health & Providers:** `/health`, `/api/v1/health`, `/api/v1/providers/health` (live synchronous probes across 5 providers via `ProviderHealthMonitor`), `/api/v1/providers/registry` (8-provider static catalog).
2. **Auth & Profile:** `POST /api/v1/auth/register`, `login`, `logout`, `forgot-password`, `reset-password`, `GET/PUT /api/v1/auth/me`.
3. **Dashboard:** `GET /api/v1/dashboard` (`DashboardSummaryResponse`).
4. **Fields, GIS & Observations:** `GET/POST /api/v1/fields`, `POST /api/v1/fields/draw`, `GET /api/v1/fields/geojson`, `POST /api/v1/fields/validate-land`, `POST /api/v1/fields/{id}/validate-land`, `GET/PUT/DELETE /api/v1/fields/{id}`, `POST /api/v1/fields/spatial-query`, `GET /api/v1/fields/{id}/irrigation`, `sowing-recommendation`, `satellite-live`, `POST/GET /api/v1/fields/{id}/observations`.
5. **Satellite & Adapters:** `GET /api/v1/satellite/health/{id}`, `moisture/{id}`, `history/{id}`, `multi-source/{id}`; `GET /api/v1/satellite/bhoonidhi/collections`; `POST /api/v1/satellite/bhoonidhi/search`, `download`, `order`, `auth-test` (`require_admin_or_internal`); `GET /api/v1/adapters/isro`, `/adapters/nasa-power`.
6. **Weather:** `GET /api/v1/weather`, `/weather/current`, `/weather/spray-window`, `/weather/history`, `/weather/live`.
7. **Agronomy, Mandi, Tasks, Budget:** `GET/POST /api/v1/advisory/tasks`, `POST /tasks/{id}/complete`, `GET /api/v1/mandi/rates`, `/rates/{commodity}`, `/prices`, `POST /api/v1/fertilizer/calculate`, `GET /api/v1/budget/summary`, `GET/POST /api/v1/budget/expenses`, `GET /api/v1/knowledge/crop-advisory`, legacy `/alerts`, `/vegetation-health`, `/soil-moisture`.
8. **Notifications & FCM:** `POST /api/v1/notifications/devices/register`, `unregister`, `GET/PUT /preferences`, `GET /deliveries`, `GET /fcm/status`, `GET /scheduler/status`, `POST /scheduler/trigger` (admin/internal), `POST /evaluate`, `POST /read-all`, `GET /notifications`, `GET /notifications/{id}`, `POST /notifications/{id}/read`.
9. **Intelligence:** `GET /api/v1/intelligence/field-status/{id}`, `irrigation-prediction/{id}`, `water-stress-risk/{id}`, `crop-growth/{id}`, `spraying-suitability`, `vegetation-trend/{id}`, `unified/{id}`, `yield-estimate/{id}`, `POST /agronomist-ask`, `GET /market-guidance`.

---

## 5. Database & Migrations (PostgreSQL / SQLite / Alembic)

### Connection Policy (`backend/database.py`)
- Loads `backend/.env` at import time (`DEFAULT_DB_PATH` is `sqlite:///./geopulse.db`).
- Normalizes `postgres://` and `postgresql://` prefixes to `postgresql+psycopg2://`.
- **PostgreSQL Strict Fail-Fast:** Configures `pool_size=10`, `max_overflow=20`, `pool_timeout=30`, `pool_recycle=3600`, `pool_pre_ping=True`, and executes `SELECT 1` immediately. If PostgreSQL fails to connect, `database.py` raises `RuntimeError` — zero silent fallback to SQLite.

### ORM Schema (`backend/models.py`, 17 SQLAlchemy Classes / Tables)
| Table Name | Model Class | Key Columns & Foreign Keys | Relationships / Integrity Notes |
|---|---|---|---|
| `users` | `UserModel` | `id`, `email` (unique), `hashed_password`, `token_version` (default `1`), `preferred_language`, `theme_preference` | `cascade="all, delete-orphan"` to fields, tasks, expenses, devices, prefs, notifications, observations, reset tokens. |
| `password_reset_tokens` | `PasswordResetTokenModel` | `id`, `user_id` (`FK users.id CASCADE`), `token_hash` (64-char unique), `expires_at`, `used_at`, `invalidated_at` | Atomic single-use reset state. **Not in Alembic.** |
| `fields` | `FieldModel` | `id`, `user_id` (`FK users.id`), `name`, `crop_type`, `area_acres`, `soil_type`, `latitude`, `longitude`, `boundary` (WKT `Text`), `land_validation_status` (`index=True`), `land_validation_*` | Owns `satellite_records`, `alerts`, `observations`, `validation_records`; `notifications` preserved with `SET NULL`. |
| `satellite_records` | `SatelliteRecordModel` | `id`, `field_id` (`FK fields.id`), `recorded_date`, `ndvi_value`, `ndwi_value`, `chlorophyll_spad`, `canopy_cover_pct`, `health_status`, `is_sample` | Stores NDVI / NDMI time series. |
| `weather` | `WeatherModel` | `id`, `location`, `temperature_c`, `humidity_percent`, `precipitation_mm`, `wind_speed_kmh`, `spray_safe`, `data_source` | Singleton cache row updated by `main.py`. |
| `soil_moisture` | `SoilMoistureModel` | `id`, `field_id` (`Integer, index=True` — **no `ForeignKey`**), `moisture_percentage`, `depth_cm`, `data_source` | Missing FK constraint to `fields.id`. |
| `alerts` | `AlertModel` | `id`, `field_id` (`FK fields.id`), `severity`, `message`, `category`, `is_resolved` | Unresolved alerts feed `/dashboard`. |
| `advisory_tasks` | `AdvisoryTaskModel` | `id`, `user_id` (`FK users.id`), `field_id` (`FK fields.id`), `task_type`, `title`, `priority`, `is_completed` | Owned farmer checklist items. |
| `mandi_prices` | `MandiPriceModel` | `id`, `commodity`, `mandi_name`, `state`, `min_price`, `max_price`, `modal_price`, `recorded_date` | Benchmark/DB mandi table. |
| `farm_expenses` | `FarmExpenseModel` | `id`, `user_id` (`FK users.id`), `field_id` (`FK fields.id`), `category`, `amount`, `expense_date` | Used by fertilizer history & budget summary. |
| `fertilizer_guides` | `FertilizerGuideModel` | `id`, `crop_type`, `vigor_tier`, `urea_kg_per_acre`, `dap_kg_per_acre`, `mop_kg_per_acre` | Optional reference guide table. |
| `registered_devices` | `DeviceTokenModel` | `id`, `user_id` (`FK users.id CASCADE`), `fcm_token` (`String(512)` unique), `device_type`, `is_active` | Tracks active mobile FCM push tokens. |
| `notification_preferences` | `NotificationPreferenceModel` | `id`, `user_id` (`FK users.id CASCADE` unique), `quiet_hours_*`, `language`, 6 category booleans, `min_priority` | 1-to-1 with user. |
| `notification_events` | `NotificationEventModel` | `id`, `user_id` (`FK CASCADE`), `field_id` (`FK SET NULL`), `category`, `priority`, `deduplication_key`, `title_en/ta`, `message_en/ta`, `confidence` (`String(80)`), `is_read`, `expires_at` | **Confirmed Alembic width drift (`32` vs `80`).** |
| `notification_deliveries` | `NotificationDeliveryModel` | `id`, `event_id` (`FK CASCADE`), `device_id` (`FK SET NULL`), `status`, `fcm_message_id`, `error_message` | Per-device push audit log. |
| `farmer_observations` | `FarmerObservationModel` | `id`, `user_id` (`FK CASCADE`), `field_id` (`FK CASCADE`), `observation_type`, `observed_value`, `payload_json`, `information_type` | Physical farmer check-ins & Soil Health Card tests. |
| `field_validations` | `FieldValidationRecordModel` | `id`, `user_id` (`FK CASCADE`), `field_id` (`FK CASCADE, nullable`), `boundary_wkt`, `status`, `suitability_score`, `building_*`, `sources_json` | Audit log for parcel suitability evaluations. |

### Alembic Revisions & Confirmed Schema Drift
Four migrations exist under `backend/alembic/versions/`:
1. `34cf2b656a5e_init_postgres_schema.py` — 10 core tables (`fields.soil_type` included).
2. `ac4eec925d5a_add_fcm_notifications_subsystem.py` — 4 notification tables (`confidence` created as `String(32)`).
3. `d4f92a11c8b2_add_farmer_observations.py` — `farmer_observations`.
4. `e7b3c91a4d10_add_land_validation_fields.py` — `fields.land_validation_*` columns + `field_validations`.

**Drift vs. `models.py` (Important Evaluation Talking Point):**
1. `users.token_version` is missing from all Alembic scripts (added at runtime by `apply_phase1_schema_migrations()` in `main.py`).
2. `password_reset_tokens` has no Alembic migration (created only via `Base.metadata.create_all`).
3. `notification_events.confidence` was widened to `String(80)` in `models.py:272`, while Alembic `ac4eec925d5a:79` remains `String(32)` (and `apply_phase1_schema_migrations()` does not alter it; `notification_scheduler.py:264` truncates `[:32]` at runtime).
4. `fields.land_validation_status` specifies `index=True` in `models.py:66`, omitted in `e7b3c91a4d10`.
5. `backend/scripts/migrate_sqlite_to_postgres.py` only migrates the original 10 tables and omits newer notification/observation/validation/reset tables and columns.

---

## 6. GIS & Satellite Remote Sensing

### Coordinates, GeoJSON & Polygon Geometry (`backend/services/geospatial_engine.py`)
- **CRS & Format:** Assumes WGS84 (`EPSG:4326`, `[lon, lat]` order in GeoJSON and `lon lat` in WKT).
- **`parse_polygon`:** Accepts GeoJSON `Polygon` or `Feature` (outer ring `coordinates[0]`, ignores holes) or WKT. Rejects fewer than 4 coordinates (`<3` distinct vertices), empty/non-Polygon shapes, non-positive area, and self-intersections (`poly.is_valid` / `shapely.validation.explain_validity`).
- **`calculate_geodesic_area` (`geospatial_engine.py:50-85`):**
  - **Unused dependency note:** `pyproj` is listed in `backend/requirements.txt` but **not imported anywhere**; `geospatial_engine.py` uses pure math spherical Earth ($R = 6,371,008.8\text{ m}$):
    $$\text{total} = \sum_{i=0}^{n-1} (\lambda_{i+1} - \lambda_i)\left(2 + \sin\phi_i + \sin\phi_{i+1}\right), \qquad A_{\text{m}^2} = \left|\text{total} \cdot \frac{R^2}{4}\right|$$
  - **Known Math Bug (`geospatial_engine.py:72`):** Because $\sum (\lambda_{i+1}-\lambda_i)\cdot 2 = 0$ on a closed loop, dividing by `4.0` instead of `2.0` returns **half of the standard spherical excess polygon area** (under-reporting area by ~2× on backend WKT draw calls vs. standard formulas).
  - Unit conversions: $A_{\text{ha}} = A_{\text{m}^2} / 10{,}000$, $\;A_{\text{acres}} = A_{\text{m}^2} / 4{,}046.8564224$. Perimeter is not calculated on backend (only on Android `GeospatialMath.kt`).

### Land Suitability Validation (`backend/services/land_validation_service.py`)
Validates drawn boundaries or synthesized square point-buffers (`[1,600, 400,000] m²`) projected via pure-Python WGS84->UTM (`latlon_to_utm` in `raster_processing_service.py`) across 3 concurrent `ThreadPoolExecutor` checks:
1. **OSM Overpass (`_fetch_osm_evidence`):** Races 4 mirrors (3s HTTP timeout, `0.0001°` bbox pad) for `way[building]`, `landuse`, `amenity`, `man_made=works`, `aeroway`, separating small farm sheds (`<220 m²` farm tags or `<120 m²` on plots `>=1000 m²`) from major buildings.
   - **Confirmed `NameError` Bug (`land_validation_service.py:298`):** References undefined `used_mirror` when building the return dict — raises `NameError` whenever an Overpass mirror returns successfully!
   - **Scope Gap:** Does not query OSM water (`natural=water`), forest (`landuse=forest`/`natural=wood`), protected boundaries, DEM/slope, or Copernicus CDSE OAuth.
2. **ESA WorldCover 10m COG (`_fetch_worldcover_evidence`):** Queries Planetary Computer STAC (`esa-worldcover`), signs COG SAS URL, reads GeoTIFF IFD (`bytes=0-262143`) via `tifffile`, byte-range fetches up to 4 compressed `uint8` tiles (`2×2`), computes pixel percentages inside `poly_geo` (Built-up `50`, Cropland `40`, Tree `10`, Grass/Shrub/Wetland `20/30/90/95/100`, Bare `60`, Water `80`).
3. **Sentinel-2 L2A Spectral Gate (`_fetch_sentinel_surface_evidence`, 45d):** Masks `SCL in (0, 1, 3, 8, 9, 10)`, skips if `cloud_pct > 50%`, calculates $\text{NDVI}$ and $\text{NDBI} = (\rho_{B11}-\rho_{B08})/(\rho_{B11}+\rho_{B08})$, `vegetated_pixel_pct` ($\text{NDVI} \ge 0.28$), and `impervious_spectral_pct` ($\text{NDBI} > 0 \land \text{NDVI} < 0.25$).

**Classification (`classify_evidence`):** Deterministic thresholds produce `UNAVAILABLE` (all 3 sources down), `BUILT_UP` (reject `422`), `UNCERTAIN` (`area < 100 m²` sub-pixel, cloudy/bare/water/weak evidence, reject `422`), `MIXED` (substantial built + substantial vegetation, reject `422`), or `AGRICULTURAL` (`major_b_cov < 5%`, `non_agri_osm < 20%`, `wc_built < 15%`, plus cropland/NDVI criteria -> allowed). Unvalidated/stale (`>30d`) fields are blocked from agronomy endpoints via `ensure_field_validated_for_analysis`.

### Sentinel-2 & ISRO Bhoonidhi Raster Processing
**Zero GDAL / Zero `rasterio`:** Both pipelines read GeoTIFFs using **`tifffile` + `numpy` + `zlib` + `shapely.contains_xy`** and project WGS84->UTM with custom Transverse Mercator math (`latlon_to_utm`, $a=6{,}378{,}137\text{ m}$, $1/f=298.257223563$, $k_0=0.9996$).

1. **Sentinel-2 L2A (`backend/services/raster_processing_service.py`):**
   - Queries Microsoft Planetary Computer STAC (`sentinel-2-l2a`, 60d lookback: `<45%` then `<75%` scene cloud cover).
   - Signs SAS URL, fetches `Range: bytes=0-131071` IFD header, fetches intersecting COG tiles via HTTP `Range`, decompresses `zlib` streams, and unpacks 15-bit packed Sentinel-2 tiles (`unpack_15bit`, 491,520 bytes -> `512×512` `uint16`), 16-bit, or 8-bit arrays.
   - **Cloud Masking (`SENTINEL_CLOUD_SCL_CLASSES`):** Masks 20m `SCL` classes `0` (no data), `1` (saturated/defective), `3` (cloud shadow), `8` (cloud medium prob), `9` (cloud high prob), `10` (thin cirrus); skips scene if field cloud cover `> 30%` (`DEFAULT_MAX_FIELD_CLOUD_PCT`) or fewer than 10 valid 10m pixels remain (`(b04_raw > 0) & (b08_raw > 0)`).
   - **Radiometry & Formulas:** For `s2:processing_baseline >= 4.0`, BOA reflectance $\rho = \max(0, (\text{DN} - 1000)/10000)$, else $\max(0, \text{DN}/10000)$. Aligns 20m `B11` & `SCL` to 10m `B04`/`B08` grid by nearest-center indexing:
     $$\text{NDVI} = \frac{\rho_{B08} - \rho_{B04}}{\rho_{B08} + \rho_{B04}}, \qquad \text{NDMI} = \frac{\rho_{B08} - \rho_{B11}}{\rho_{B08} + \rho_{B11}}$$
   - Outputs `mean_ndvi`, `mean_ndmi`, `crop_health_percentage = round(clamp(mean_ndvi * 100, 0, 100))`, cached in `backend/raster_cache/real_raster_results_field_{id}.json` (30d TTL).
2. **Copernicus Adapter (`backend/adapters/copernicus_adapter.py`):**
   - `authenticate()` obtains CDSE OAuth2 client-credentials JWT (`identity.dataspace.copernicus.eu`), but `query_latest_scene` / `query_historical_scenes` query **Planetary Computer STAC** (not CDSE STAC) and return verified raster cache if available (`MEASURED`) or `METADATA_ONLY` (`crop_health_index = None`).
   - **Confirmed Type Bug (`copernicus_adapter.py:268-269`):** `query_historical_scenes` returns a single `Dict` instead of a `List[Dict]` on cache hit, which fails `for s in scenes` iteration in `main.py`.
3. **ISRO Bhoonidhi & LISS-III (`isro_bhoonidhi_adapter.py`, `bhoonidhi_raster_service.py`):**
   - Authenticates via `POST /auth/token`, searches `ResourceSat-2/2A_LISS3_L2` (23.5m) & `EOS-04_SAR-MRS_*` using `bbox` + client-side Shapely intersection (workaround for APISIX `intersects` empty-body bug).
   - Downloads `Online=Y` ZIPs with strict integrity checks (`min_bytes=1_000_000`, `PK` magic, `zipfile.testzip()`, SHA-256). Computes uncalibrated 10-bit DN ratios (`(BAND4-BAND3)/(BAND4+BAND3)` and `(BAND4-BAND5)/(BAND4+BAND5)`, excluding `<=0` & `>=1023`, `radiometry="DN_RATIO_UNCALIBRATED"`, `cloud_mask_applied=False`).
   - **SAR Status:** `EOS-04_SAR-MRS` retrieval returns `status="NOT_IMPLEMENTED"`, `data_type="UNAVAILABLE"`.
4. **Multi-Source Selector (`multi_source_satellite_service.py`):** Prefers cached `MEASURED` rasters (`cloud_cover`, then spatial resolution) over `METADATA_ONLY`, never triggering blocking COG downloads automatically during list checks, and returning `UNAVAILABLE` if all sources fail.

---

## 7. Weather & Agricultural Science

### 7.1 External Meteorological, Climate & Market Feeds
| Provider & Adapter | Endpoint / Protocol | Key Variables & Units | Fallback / Limitations |
|---|---|---|---|
| **Open-Meteo NWP** (`backend/adapters/open_meteo_adapter.py`) | `api.open-meteo.com/v1/forecast` (keyless, 8s timeout, `Asia/Kolkata`, `forecast_days=7`) | `temperature_2m` (°C), `apparent_temperature` (°C), `relative_humidity_2m` (%), `precipitation`/`rain` (mm), `precipitation_probability` (%), `wind_speed_10m` & `wind_gusts_10m` (km/h), `wind_direction_10m` (°), `cloud_cover` (%), `uv_index`, `weather_code` (WMO 0–99), `et0_fao_evapotranspiration` (mm/day), `soil_moisture_0_to_7cm` & `7_to_28cm` ($\text{m}^3/\text{m}^3$); derived `rain_next_24h_mm`, `rain_next_48h_mm` | In-memory cache keyed by `round(lat,3),round(lon,3)` (flagged `is_stale=True` if `>24h`), else `UNAVAILABLE` with `None`. |
| **Open-Meteo ERA5 Archive** (`open_meteo_adapter.py`) | `archive-api.open-meteo.com/v1/archive` | Historical daily `1..92` days ending yesterday UTC | Returns empty/unavailable on failure. |
| **NASA POWER** (`backend/adapters/nasa_power_adapter.py`) | `power.larc.nasa.gov/api/temporal/daily/point` (`community="AG"`, 5-day lag) | Mean `ALLSKY_SFC_SW_DWN` ($\text{MJ/m}^2/\text{day}$), `T2M_MAX/MIN`, `PRECTOTCORR`, `RH2M` (`-999.0` fill filtered) | **Caveat:** If network fails, returns `CALIBRATED_FALLBACK` with static `19.4 MJ/m²/day` (only external adapter that uses a numeric fallback). |
| **AGMARKNET / data.gov.in** (`backend/adapters/agmarknet_adapter.py`) | `api.data.gov.in/resource/35985678-...` (`limit=100`, API key required) | Validated `min_price <= modal_price <= max_price` (INR/quintal) | Returns `[]` if unconfigured or unreachable; `price_change` & `trend` left `None`. |

### 7.2 Calculation Reference Table (Formulas, Inputs, Outputs, Units & Source Locations)

#### A. FAO-56 Root-Zone Water Balance & Irrigation Scheduling
- **Source:** `backend/services/irrigation_engine.py` -> `IrrigationEngine.calculate_irrigation(...)`
- **Scientific References:** FAO Irrigation & Drainage Paper No. 56 (Allen et al., 1998 — Table 12 crop $K_c$, Table 19 root depth $Z_r$, Table 22 depletion fraction $p$, Eq. 89 dynamic $p$ adjustment); USDA NRCS Curve Number (`CN = 80` initial abstraction $I_a = 0.05S \approx 3.2\text{ mm}$); soil Available Water Capacity (`AWC`, $\text{mm/m}$ across 13 textures from `sand: 80` to `black cotton: 205`, default `160`).
- **Inputs:** `crop_type`, `growth_stage` (`initial`, `mid_development`, `mid_flowering`, `late_maturity`), `area_ha` (ha), `soil_type`, `current_moisture_pct` (`0..100 %`), `et0_mm` (mm/day), `forecast_rain_48h_mm` (mm), `rain_prob_pct` (`0..100 %`), `method` (`drip` `0.90`, `subsurface_drip` `0.95`, `pivot` `0.85`, `sprinkler` `0.75`, `furrow` `0.60`, `flood` `0.55`, `default` `0.80`).
- **Exact Formulas:**
  $$\text{ET}_c = K_c \cdot \text{ET}_0 \quad (\text{mm/day})$$
  $$p_{\text{adj}} = \text{clamp}\!\left(p_{\text{table}} + 0.04\,(5.0 - \text{ET}_c),\; 0.10,\; 0.80\right)$$
  $$\text{TAW} = \text{AWC} \cdot Z_r \quad (\text{mm}), \qquad \text{RAW} = p_{\text{adj}} \cdot \text{TAW} \quad (\text{mm})$$
  $$D_r = \text{TAW}\left(1 - \frac{\text{clamp}(\text{moisture\_pct}, 0, 100)}{100}\right) \quad (\text{mm})$$
  $$E[P] = P_{48\text{h}} \cdot \frac{\text{PoP}}{100}, \qquad P_{\text{eff}} = \min\!\left(D_r,\; \max(0, E[P] - 3.2)\times 0.80\right) \quad (\text{mm})$$
  $$I_{\text{net}} = \max(0, D_r - P_{\text{eff}}) \quad (\text{mm}), \qquad I_{\text{gross}} = \frac{I_{\text{net}}}{\eta} \quad (\text{mm})$$
  $$V_{\text{L}} = \text{round}\!\left(\text{depth}_{\text{mm}} \cdot \text{area}_{\text{ha}} \cdot 10{,}000\right)\; \text{L}, \qquad V_{\text{m}^3} = \text{round}\!\left(\frac{V_{\text{L}}}{1000}, 1\right)\; \text{m}^3$$
- **Decision Tree:** `moisture >= 95%` -> `NO IRRIGATION NEEDED`; `P_48h >= 12.0 & PoP >= 55% & moisture >= 25%` OR `(P_eff >= D_r & P_eff > 5.0)` -> `WAIT FOR RAIN`; `D_r <= RAW or I_gross < 5.0` -> `NO IRRIGATION NEEDED`; else `IRRIGATION RECOMMENDED` (split into `ceil(I_gross / max_single_cycle_mm)` cycles 24h apart if exceeding method cycle limit). Note: `UnifiedIntelligenceService.resolve_irrigation` adds specialized bunded standing-water logic for paddy rice.

#### B. Spray Drift, Thermal Inversion & Evaporation ($\Delta T$) Safety
- **Sources:**
  - `backend/services/weather_engine.py` -> `evaluate_spray_safety(...)`
  - `backend/services/agricultural_prediction_engine.py` -> `compute_psychrometrics(...)` & `evaluate_spraying_suitability(...)`
- **Scientific References:** Stull, R. (2011), *Wet-Bulb Temperature from Relative Humidity and Air Temperature*, Journal of Applied Meteorology and Climatology; Magnus-Tetens saturation vapor pressure equation; standard boom-spray drift wind/gust thresholds.
- **Inputs:** `temp_c` ($T$, °C), `humidity_pct` ($\text{RH}$, %), `wind_kmh` (km/h), `wind_gusts_kmh` (km/h), `rain_prob_pct` (%), `operation_type` (`herbicide`, `fungicide`, `insecticide`, `foliar_nutrient`).
- **Psychrometric Formulas:**
  $$e_s(T) = 0.61078 \exp\!\left(\frac{17.27\,T}{T + 237.3}\right)\;(\text{kPa}), \qquad \text{VPD} = e_s(T)\left(1 - \frac{\text{RH}}{100}\right)\;(\text{kPa})$$
  $$T_w = T\arctan(0.151977\sqrt{\text{RH}+8.313659}) + \arctan(T+\text{RH}) - \arctan(\text{RH}-1.676331) + 0.00391838\,\text{RH}^{3/2}\arctan(0.023101\,\text{RH}) - 4.686035$$
  $$\Delta T = T - T_w \quad (^\circ\text{C})$$
- **Thresholds & Outputs:**
  - Herbicide: `wind <= 10.0 km/h`, `gusts <= 14.0 km/h`, `T <= 30.0 °C`, `PoP <= 25%`.
  - Fungicide: `wind <= 15.0 km/h`, `gusts <= 21.0 km/h`, `T <= 33.0 °C`, `PoP <= 15%`.
  - General: `wind <= 15.0 km/h`, `gusts <= 21.0 km/h`, `T <= 33.0 °C`, `PoP <= 25%`; minimum `T >= 12.0 °C`.
  - `wind < 3.0 km/h` (inversion risk) and `RH < 35%` trigger caution flags; $\Delta T > 10.0^\circ\text{C}$ blocks spraying in `evaluate_spraying_suitability` (`2.0 <= dT <= 8.0 °C` is optimal).

#### C. Fertilizer Dosage & Soil Health Card Adjustments
- **Sources:**
  - `backend/services/fertilizer_calculator.py` -> `calculate_fertilizer_dosage(...)`
  - `backend/services/unified_intelligence_service.py` -> `UnifiedIntelligenceService.resolve_fertilizer(...)`
- **Scientific References:** ICAR / TNAU Agronomic Nutrient Recommendations & Soil Test Crop Response (STCR) thresholds.
- **Inputs:** `crop_type`, `vigor_tier`, `area_acres`, `soil_type`, optional Soil Health Card `soil_test_npk` (`available_n`, `available_p`, `available_k` in kg/ha). (Note: `soil_dryness` argument in `calculate_fertilizer_dosage` is accepted in the signature but unused.)
- **Base Rates (kg/acre):** Corn/Maize `50 Urea, 35 DAP, 20 MOP`; Paddy/Rice `55, 35, 20`; Wheat `45, 30, 15`; Cotton `45, 25, 25`; Sugarcane `90, 45, 40`; Banana `135, 35, 185`; Soybean `15, 40, 25`; Groundnut `12, 35, 25`; default `40, 30, 20`.
- **Multipliers & Elemental Mass:**
  - Vigor adjustment applies **only to Urea**: `Optimal`/`High` -> `0.90×`, `Low`/`Stressed`/`Deficient` -> `1.15×`, `Moderate` -> `1.00×`.
  - Soil Health Card N/P/K multipliers (in `resolve_fertilizer`): N `<280` -> `1.15×`, `>=450` -> `0.75×`; P `<11` -> `1.15×`, `>=22` -> `0.75×`; K `<120` -> `1.15×`, `>=280` -> `0.75×`.
  - Totals = `rate_per_acre * area_acres` (kg). Elemental nutrients: $N = 0.46\,\text{Urea} + 0.18\,\text{DAP}$, $P_2O_5 = 0.46\,\text{DAP}$, $K_2O = 0.60\,\text{MOP}$. Sandy soils schedule 4 splits (Days `0, 20–25, 40–45, 60–65`); loam/clay use 3 splits (`0, 25–35, 50–60`).

#### D. Seed Sowing, Crop Growth (GDD) & Yield Estimates
- **Seed Sowing (`backend/services/seed_sowing_engine.py`, `SeedSowingEngine.VARIETY_DATABASE`):** Static ICAR/TNAU/KVK lookup for 8 crops (`Corn DKC 9108`, `Soybean JS 335`, `Wheat HD 2967`, `Paddy BPT 5204`, `Cotton MCU 5`, `Groundnut TMV 13`, `Urad VBN 8`, and vegetative `Banana Grand Naine G9` returning `0.0 kg/ha` & `~1,300 suckers/acre`). Computes `total_seed_kg = rate_kg_ha * area_ha` and `approx_25kg_bags = ceil(total_seed_kg / 25)`. Unlisted crops return `0.0 kg` safely instead of inventing grain rates.
- **Crop Knowledge (`backend/services/agri_knowledge_service.py`):** Static ICAR/TNAU extension guide for 7 crops covering sowing windows, critical irrigation DAS/DAT stages, and IPM-first pest advice.
- **Growth Stage / GDD (`agricultural_prediction_engine.py`, `predict_crop_growth_and_stage`):** Looks up `CROP_BASE_TEMPERATURES` and `CROP_GDD_STAGES`. *Limitation:* computes `accumulated_gdd = das * max(0, current_temp_c - base_temp)` using current temperature rather than summing historical daily thermal time, and estimates `days_to_harvest = max(0, 120 - das)`.
- **Decision Engine (`agricultural_decision_engine.py`, `evaluate_field`):** Runs 7 rules (rain irrigation deferral `>=5 mm`, FAO-56 irrigation with **hardcoded `et0=4.8 mm/day`**, spray safety, paddy/cotton DAS top-dressing reminders, NDVI `<0.42` stress within 14d, severe heat `>=38°C` / cold `<=15°C` / WMO `95/96/99` / squall `>=35 km/h` / deluge `>=40 mm`, and `>=25 mm` drainage check).
- **Market & Budget (`main.py`):** `/api/v1/mandi/rates` reads `MandiPriceModel`; `/api/v1/mandi/prices` tries `AgmarknetAdapter` then `UnifiedIntelligenceService.resolve_market`; `/api/v1/budget/summary` computes `expected_revenue = round(total_acres * 820.0, 2)` (placeholder constant).

---

## 8. AI & Intelligence (Honest Audit)

### Clear Technical Truth: Zero ML Models & Zero External LLMs
A full-repository search across `backend/requirements.txt`, `backend/*.py`, `backend/services/*.py`, `backend/adapters/*.py`, and `backend/scripts/*.py` verified **zero imports or usages** of `scikit-learn`, `RandomForest`, `xgboost`, `lightgbm`, `torch`, `tensorflow`, `keras`, `transformers`, `openai`, `anthropic`, or `google.generativeai`.

Every endpoint under `/api/v1/intelligence/*` is implemented by **deterministic scientific equations, domain rule engines, threshold classifiers, multi-tier data resolvers, and keyword-driven bilingual templates**. You should state this candidly to technical evaluators—it is a strength ("transparent, hallucination-free, agronomically auditable synthesis") rather than claiming black-box ML.

### Deterministic Formulas vs. Heuristic Inference (`agricultural_prediction_engine.py` & `unified_intelligence_service.py`)
| Endpoint / Function | Actual Mechanism | True Classification |
|---|---|---|
| `IrrigationEngine.calculate_irrigation` & `predict_irrigation_demand` | FAO-56 $K_c \cdot \text{ET}_0$, $D_r$, NRCS CN=80 rain, 6–12d linear decay `0.8 * ET0 / 10` | **Deterministic Physics Formula** |
| `predict_water_stress_risk` | Ratio `stress_ratio = D_r / RAW` + VPD (`>2.2`, `>2.8` kPa) tiers + heuristic `2.0x`/`3.5x` 7d/14d rain | **Deterministic Threshold + Heuristic Ratio** |
| `evaluate_spraying_suitability` | `evaluate_spray_safety` + Stull (2011) empirical $\Delta T$ | **Deterministic Meteorological Rules** |
| `predict_crop_growth_and_stage` | `das * max(0, T - T_base)` vs `CROP_GDD_STAGES` table | **Deterministic Thermal Lookup (Snapshot Approx.)** |
| `analyze_vegetation_trend` | Exact 2-point finite difference `(NDVI_curr - NDVI_prev) / delta_days * 7` | **Deterministic Finite Difference (Requires $\ge 2$ non-sample scenes)** |
| `resolve_soil_moisture` | 5-tier fallback: `soil_sensor` (`0.92`) -> `soil_moisture`/`rainfall` obs (`0.78`) -> Open-Meteo `rootzone` AWC scaling (`0.75`) -> DB model (`0.52`) -> NDMI linear mapping (`clamp((ndmi+0.3)/0.8*100, 15, 90)`, `0.40`, tagged `AI_INFERRED`) -> crop/soil baseline (`0.28`) | **Multi-Tier Deterministic Fallback & Linear Scaling** |
| `resolve_weather` | 4-tier fallback: Live Open-Meteo (`0.88`) -> cache (`0.72`) -> farmer weather obs (`0.68`) -> DB row (`0.48`) -> South India monthly climatology + NASA POWER (`0.45`/`0.30`) | **Multi-Tier Provider + Climatology Lookup** |
| `resolve_fertilizer`, `resolve_market`, `resolve_yield` | STCR NPK tiers; Agmarknet -> farmer obs -> DB avg -> static comparable bands; crop yield benchmark $\times$ NDVI step factor (`1.05`/`0.95`/`0.78`) or prior harvest (`0.88`–`1.10`) | **Deterministic Tables & Step Multipliers** |
| `UnifiedIntelligenceService._synthesize_ai_response` (`agronomist-ask`) | Substring keyword matcher across EN/TA tokens (`rain`, `water`, `organic`, `pest`, `spray`, `seed`, `weather`, `fertilizer`, `market`, `yield`, off-topic guard) assembling live outputs | **Rule-Based Bilingual Template Router (No LLM)** |

### Missing Data, Uncertainty Handling & Limitations
- Every `UnifiedIntelligenceService` response carries `information_type` (`MEASURED`, `USER_REPORTED`, `MODEL_ESTIMATED`, `HISTORICAL`, `AI_INFERRED`, `UNAVAILABLE`), `confidence_level`, `confidence_score`, `assumptions[]`, and `minimum_info_needed[]`.
- Unresolved limitations: `resolve_soil_moisture` maps NDMI to moisture linearly without soil-type calibration when falling back to Tier 4; `resolve_weather` climatology fallback uses a South India / Tamil Nadu table regardless of longitude/latitude if Open-Meteo & cache fail; `_synthesize_ai_response` relies on substring keyword matching and cannot answer nuanced agronomy questions outside its predefined topic branches.

---

## 9. Firebase & Notifications (FCM)

### FCM Architecture & Channels
- **Firebase Project:** `com-geopulse-app-1b5ef` (Android config in `app/google-services.json`, FCM HTTP v1 via `firebase-admin >= 6.0.0`).
- **5 Notification Channels** (matched across backend `fcm_service.py:_CHANNEL_MAP` and Android `GeoPulseFirebaseMessagingService.kt`):
  - `geopulse_critical` (`HIGH` / `Critical` / `SevereWeather`)
  - `geopulse_weather` (`HIGH` / `Weather` / `Spraying`)
  - `geopulse_irrigation` (`DEFAULT` / `Irrigation`)
  - `geopulse_crop_health` (`DEFAULT` / `CropHealth`)
  - `geopulse_agronomy` (`DEFAULT` / `Agronomy` / `Inspection` — also Manifest default)

### Backend Admin SDK, Error Classification & Scheduler
- **Initialization (`fcm_service.py:initialize_firebase`):** Reads `FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY` (raw or base64 JSON) or `FIREBASE_CREDENTIALS` / `GOOGLE_APPLICATION_CREDENTIALS` file path; validates `service_account` keys (`project_id`, `private_key`, `client_email`). Falls back cleanly to `is_simulation_mode() = True` without credentials (e.g., CI).
- **Error Handling & Retry (`_classify_fcm_exception`, `_TRANSIENT_BACKOFF_SECONDS = (0.5, 1.5)`):**
  - `404 UNREGISTERED` / `SenderIdMismatch` / `400 INVALID_ARGUMENT` (bad registration token) -> `should_deactivate=True`, no retry. `notification_scheduler.py:347-348` marks `device.is_active = False`.
  - `401 UNAUTHENTICATED` / `403 PERMISSION_DENIED` -> `auth_error` / `permission_denied`, `should_deactivate=False`, no retry.
  - `429 RESOURCE_EXHAUSTED` / `500/502/503/504` -> up to 2 backoff retries (`0.5s`, `1.5s`).
- **Token Registration Validation (`main.py:2231-2236`):** Rejects tokens `<20` chars or containing whitespace with `HTTP 422` (`_refresh_device_record` intentionally re-binds an existing device token to the new logged-in `user.id`).
- **Automated Scheduler (`notification_scheduler.py`):** 30s `asyncio` loop running `evaluate_all_active_users` once daily between `06:00` and `06:04` IST. Uses PostgreSQL session-level `SELECT pg_try_advisory_lock(88291044)` to prevent multi-worker duplicate alerts (`IN_MEMORY_EXCLUSIVE` on SQLite). Enforces deduplication keys within `expires_at`, category toggles, `min_priority`, and IST quiet hours (`CRITICAL`/`HIGH` bypass quiet hours). Reports `cloud_scheduler_operational: False` (`LOCAL_DEVELOPMENT_STANDALONE`).

### Android Integration, User Isolation & Logout Security
- **Token Lifecycle (`GeoPulseFirebaseMessagingService.kt`):** Registers FCM token on `onNewToken` and app startup (`MainActivity` / `Screen7Activity`) once authenticated (`5s` dedupe); saves locally in `"geopulse_fcm_prefs"`.
- **Foreground Gating & Isolation (`GeoPulseFirebaseMessagingService.kt:55-64, 228-239`):** `onMessageReceived` runs pure guard `shouldAcceptIncomingPush(isLoggedIn, sessionUserId, payloadTargetUserId)` comparing `UserSession` ID against payload `target_user_id`/`user_id` before saving to `NotificationRepository` (`ownerUserId`) or rendering locally. `UserSession.saveSession` clears `NotificationRepository` and cancels system notifications when switching accounts (`previousUserId > 0 && previousUserId != user.id`).
- **Logout Flow & Confirmed Architectural Caveat:**
  - `Screen7Activity` & `Screen10Activity` call `unregisterDeviceWithBackend` before `UserSession.clearSession` -> `NotificationRepository.clearLocalData`. Server `NotificationEventModel` history is **not deleted**, so re-logging in reloads advisories via `syncWithBackend` (`GET /api/v1/notifications?limit=50`).
  - **Caveat 1 (Hybrid `notification=` + `data=` payload):** `fcm_service.py` sends a top-level `messaging.Notification(title=..., body=...)` alongside `data=`. When Android is **backgrounded or killed**, Firebase SDK displays the OS tray notification directly without calling `onMessageReceived()`, bypassing `shouldAcceptIncomingPush`. Therefore, if a farmer logs out **while offline** (so `POST /devices/unregister` fails), backend `is_active` stays `True` and background pushes still appear in the tray while logged out.
  - **Caveat 2 (Local cache wipe):** `NotificationRepository.clearLocalData` clears `geopulse_notifications` SharedPreferences (`read_notification_ids_<uid>`), dropping offline/unsynced local read states and transient local-only alerts on logout.
  - **Web Difference:** `GeoPulse-Web` does **not** use Firebase SDK or Service Workers; it uses `/api/v1/notifications*` REST endpoints + browser foreground `Notification` popups only.

---

## 10. Security Architecture & Limitations

| Control Area | Actual Implementation | Verified Evidence / Source | Known Limitations / Gaps |
|---|---|---|---|
| **Password Hashing** | **PBKDF2-HMAC-SHA256**, `16`-byte random salt, **`600,000` iterations** (`pbkdf2:sha256:600000$...`). Legacy `100,000`-iter hashes auto-upgrade on login (`hmac.compare_digest`). **Not bcrypt.** | `auth_service.py:hash_password`, `verify_password`; `main.py:261-263` | Strong NIST/OWASP compliant KDF; no hardware peppering. |
| **JWT & Revocation** | Custom stdlib HMAC-SHA256 `HS256` (`7d` default expiry, max `30d`); `validate_secret_configuration` fails startup if `SECRET_KEY` missing/`<16` chars/placeholder. Payload carries **`tv` (`token_version`)**. | `auth_service.py`, `main.py:174` | `PyJWT` in `requirements.txt` is unused. `POST /auth/logout` does **not** increment `token_version` (`STATUTORY_EXPIRATION_ONLY`); only `reset-password` revokes active JWTs server-side. |
| **Password Reset** | `32`-byte URL-safe token (`secrets.token_urlsafe`), stored strictly as SHA-256 hex (`password_reset_tokens`), 30-min TTL, atomic single-use `UPDATE ... WHERE used_at IS NULL AND ...`. Unconfigured SMTP returns `DELIVERY_UNAVAILABLE`. | `auth_service.py`, `email_service.py`, `main.py:284-414` | Missing Alembic migration for `password_reset_tokens`; SMTP vars missing in `backend/.env` and `.env.example`. |
| **Authorization (IDOR)** | `get_current_user_strict` + `get_field_with_ownership` (`404`/`403`) across fields, observations, tasks, budget, satellite, notifications, and AI intelligence. `require_admin_or_internal` (`hmac.compare_digest` fail-closed `403`). | `main.py:129-150, 442-449`, `SecurityAndFieldIntegrityTest.kt` | **Confirmed gap:** Unauthenticated `/api/v1/adapters/isro` (`main.py:1790`) & `/adapters/nasa-power` (`main.py:1810`) query `FieldModel.first()` if `lat`/`lon` are omitted. |
| **Rate Limiting** | Sliding window `InMemoryRateLimiter` (thread-locked dict): `10/60s` login/register, `5/60s` forgot/reset, `3/300s` Bhoonidhi download; respects `TRUSTED_PROXIES` only for `X-Forwarded-For`. | `backend/services/rate_limiter.py`, `main.py` | Process-local only (breaks across multi-worker processes); `cleanup()` never scheduled; `validate-land`, `bhoonidhi/search`, and `notifications/evaluate` are not rate-limited. |
| **CORS & Secrets** | `CORS_ALLOWED_ORIGINS` parsed strictly; strips `*` when `allow_credentials=True`. `.gitignore` excludes `.env`, `*firebase-admin*.json`, `*service-account*.json`, `*.jks`, `keystore.properties`, `*.db`. | `main.py:107-126`, `.gitignore` | — |
| **Mobile Transport & Storage** | Release `network_security_config.xml` forbids cleartext; debug permits cleartext only on `10.0.2.2`, `127.0.0.1`, `localhost`; `allowBackup="false"`; `MainActivity` allowlists destinations & strips sensitive extras. | `AndroidManifest.xml`, `network_security_config.xml`, `MainActivity.kt` | JWT stored in plain `SharedPreferences` (not `EncryptedSharedPreferences`); `HttpLoggingInterceptor.Level.BASIC` enabled in release; release R8 disabled; no Android 401 handler. |

---

## 11. Testing, CI/CD & Deployment Status

### Automated Test Suites & CI Coverage
| Layer | Test Inventory | What CI Runs | Key Verified Gaps |
|---|---|---|---|
| **Backend (`Python unittest`)** | **25** `backend/test_*.py` files total | `.github/workflows/backend.yml` runs `compileall` + **14** of 25 test files against **SQLite** | **11 test files omitted from CI**, including `test_phase1_security_remediation.py` & `test_qa_acceptance_regressions.py`. CI uses SQLite (skips Postgres advisory-lock concurrency test). **Pre-commit Risk:** `test_fcm_notifications.py` & `test_fcm_real_integration.py` load `backend/.env` without overriding `DATABASE_URL` — locally writing dummy tokens into `geopulse_db`! `test_intelligence_endpoints_live.py:30` references wrong column name `password_hash`. |
| **Android Unit & Instrumented** | **7** JUnit files in `app/src/test/` (`37` tests recorded in `QA_MASTER_REPORT.md`); **1** template `ExampleInstrumentedTest.kt` | `.github/workflows/android.yml` runs `./gradlew testDebugUnitTest lintDebug` | `lint.abortOnError = false` & `checkReleaseBuilds = false` prevent Lint from breaking CI. **Zero** real Compose/Espresso instrumented UI tests exist. |
| **Web (`Vitest`)** | `web/src/test/GeoPulseWeb.test.tsx` (`18` tests recorded in `QA_MASTER_REPORT.md`) | `web/.github/workflows/ci.yml` runs `typecheck`, `npm test`, `npm run build` | Mocks `apiClient` & `onlineManager`; `setOffline()` browser E2E not tested in sandbox. |

### Release Pipeline & Baseline Preservation
- **Workflow (`.github/workflows/release-publish.yml`):** Triggers on tags matching `vX.Y.Z*`; verifies tag is an ancestor of `main`; runs `testDebugUnitTest`; requires `KEYSTORE_BASE64`, `KEYSTORE_PASSWORD`, `KEY_ALIAS`, `KEY_PASSWORD` secrets; builds `assembleRelease`, verifies APK size `>5 MB` & `apksigner`, generates `.sha256`, and publishes GitHub Release.
- **Frozen `v1.0.0-rc1` (`2f54e627bf4de272bebd04ec730a6aa32cc2a4ae`):** Signed release APK exists locally at `app/build/outputs/apk/release/app-release.apk` (SHA-256 `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`). *Build caveat:* `app/build.gradle.kts` sets `optimization { enable = false }` (R8 disabled).

### Emulator vs. Physical Device & Actual Deployment Status
- **Verified Testing Environment (`docs/qa/QA_MASTER_REPORT.md`, `QA_DEVICE_AND_BROWSER_MATRIX.md`, 2026-12-05 & `GOOGLE_CLOUD_FCM_AUDIT.md`, 2026-12-07):**
  - Backend QA baseline (`150` ran, `1` skipped, `0` failed in QA report), Web (`18` Vitest + `tsc && vite build`, `9/9` Chromium viewports `320×640` to `1920×1080`), and Android **Emulator `Pixel_10_Pro` (`emulator-5554`, `x86_64`, API 37.2)** running `app-debug.apk` via `adb reverse tcp:8000 tcp:8002` + live FCM HTTP v1 push verification on `emulator-5554`.
  - **Physical Hardware Status (`NOT TESTED` / `BLOCKED`):** In `QA_DEVICE_AND_BROWSER_MATRIX.md`, physical hardware phones had `None connected (NOT TESTED)` and **hardware GMS push / physical field GPS walk-testing remain `NOT TESTED` / `BLOCKED`** (QA verdict: `CONDITIONAL GO`). Do **not** claim background FCM push or field GPS polygon drawing was verified on a real farmer's physical handset across mobile data.
- **Actual Production Deployment Status:** **Local Development / Pre-Cloud Staging Only.** `notification_scheduler.py:521-522` explicitly reports `deployment_status = "LOCAL_DEVELOPMENT_STANDALONE"` and `cloud_deployment_status = "PENDING_PRODUCTION_INFRASTRUCTURE"`. Public HTTPS backend (`https://api.geopulse.app/`), managed cloud PostgreSQL, external cloud scheduler, and SMTP delivery are not yet provisioned.

---

## 12. 104 Technical Viva Questions & Answers

Every question below is grounded directly in GeoPulse's actual implementation and includes: **(1) Question**, **(2) Technically Accurate Answer**, **(3) Simple Student Explanation**, and **(4) Likely Follow-Up Question**.

### Category A — Beginner (Q1–Q8)

**Q1. What real-world problem does GeoPulse solve?**  
- **Technical Answer:** GeoPulse helps smallholder farmers avoid costly irrigation, spraying, and fertilizer mistakes caused by weather volatility and blind crop calendars by uniting polygon-validated parcel mapping (`POST /api/v1/fields/validate-land`), Sentinel-2/ISRO satellite monitoring, Open-Meteo forecasts, FAO-56 water balance (`IrrigationEngine`), and EN/TA advisories across Android and Web clients.  
- **Simple Explanation:** Farmers often water right before rain or spray during windy weather, wasting money and harming crops. GeoPulse combines satellite, weather, and soil math on their phone in English or Tamil so they know *what* to do today.  
- **Follow-up:** *Why isn't a generic district weather app enough for farmers?*

**Q2. What programming languages and frameworks power GeoPulse?**  
- **Technical Answer:** Android uses Kotlin `2.2.10`, Jetpack Compose (BOM `2026.02.01`), Retrofit `2.11.0`, and MapLibre Native `11.11.0`; Web (`web/`) uses TypeScript `~5.7.2`, React `19.0.0`, Vite `6.1.0`, Tailwind CSS, TanStack Query, and MapLibre GL `5.1.0`; Backend uses Python `3.11+` with FastAPI, SQLAlchemy `2.0+`, Alembic, PostgreSQL `18` / SQLite, `shapely`, `tifffile`, and `numpy`.  
- **Simple Explanation:** The mobile app is written in Kotlin, the website in TypeScript/React, and the brain on the server in Python (FastAPI) connected to a PostgreSQL database.  
- **Follow-up:** *Why choose native Kotlin + React instead of Flutter or React Native?*

**Q3. What are the two GitHub repositories and why is `web/` kept separate?**  
- **Technical Answer:** The main `GeoPulse` repository hosts Android (`app/`) and the FastAPI backend (`backend/`), with `web/` listed in `.gitignore:110` (0 tracked files) so the React app (`web/`) deploys cleanly to `GeoPulse-Web` while sharing the exact same `/api/v1/*` backend APIs.  
- **Simple Explanation:** Android and backend live in `GeoPulse`, while the farmer website has its own clean repository `GeoPulse-Web`, though both talk to the same FastAPI server.  
- **Follow-up:** *How do you keep TypeScript and Kotlin DTOs aligned when the API changes?*

**Q4. Which languages does GeoPulse support for farmers, and how is switching implemented?**  
- **Technical Answer:** English (`en`) and Tamil (`ta`). Android uses `GeoLanguageManager` (`currentLanguage` Compose `mutableStateOf`) paired with `GeoStrings` and `UserSession`; Web stores `language` in `AuthContext` (`localStorage` `"geopulse_web_lang"`) and helper `t(en, ta)`; backend returns dual `title_en/title_ta` & `message_en/message_ta` fields using `NotificationPreferenceModel.language` or query parameters.  
- **Simple Explanation:** Farmers tap a toggle to switch between English and Tamil without restarting, and notifications/advisories automatically render in their chosen language.  
- **Follow-up:** *Are all 30 Android screens completely translated into Tamil right now?*

**Q5. How does a farmer register a new field in GeoPulse?**  
- **Technical Answer:** On Android `FullGisMapTab` (`Screen7Activity`) or Web `FieldsPage`, a farmer taps polygon vertices on a MapLibre Satellite/Hybrid map. Vertices convert to WGS84 WKT (`POLYGON ((lon lat, ...))`), pass client geometry checks (on Android via `GeospatialMath`), hit `POST /api/v1/fields/validate-land` (`LandValidationService`), and save via `POST /api/v1/fields/draw` if classified `AGRICULTURAL`.  
- **Simple Explanation:** Instead of typing latitude/longitude numbers, the farmer taps the corners of their farm on a satellite map, and GeoPulse checks that it's real farmland before saving it.  
- **Follow-up:** *What happens if someone draws a polygon over a city mall or apartment building?*

**Q6. What happens when GeoPulse cannot reach satellite or weather APIs?**  
- **Technical Answer:** GeoPulse follows a strict zero-fabrication contract: `OpenMeteoAdapter`, `CopernicusSentinelAdapter`, `IsroBhoonidhiAdapter`, `AgmarknetAdapter`, and `UnifiedIntelligenceService` return `UNAVAILABLE` / cached `is_stale=True` / `Null` metrics instead of random or fake numbers (with NASA POWER's `19.4` `CALIBRATED_FALLBACK` and `WeatherModel` singleton cache as explicitly documented exceptions).  
- **Simple Explanation:** If the internet or satellite fails, GeoPulse admits "data unavailable" or shows clearly labeled model estimates instead of making up fake numbers.  
- **Follow-up:** *Where does `NasaPowerAdapter` differ from this strict no-fabrication rule?*

**Q7. What are `Screen11Activity` through `Screen30Activity` on Android?**  
- **Technical Answer:** Each is a thin `ComponentActivity` delegating to the unified composable router `GeoDetailScreenContent` (`GeoComponents.kt:4551`), which switches on screen title substrings (`GeoComponents.kt:4621-4648`) to render specialized farm modules (NDVI health, moisture, irrigation, weather, fertilizer, markets, settings, GeoJSON export).  
- **Simple Explanation:** Screens 11 to 30 are focused tool pages (like Weather, Irrigation, Market Prices) that all reuse one shared Compose layout engine (`GeoComponents.kt`).  
- **Follow-up:** *What happens if two screen titles share a substring like "Weather" and "Warning"?*

**Q8. Does GeoPulse work offline at all?**  
- **Technical Answer:** Android monitors `ConnectivityManager` (`Screen7Activity`) to display an `"Offline mode — showing saved farm records..."` banner, while `GeoPulseRepository` returns safe offline/provisional fallback objects; Web tracks `navigator.onLine` in `AuthContext` (`OfflineBanner`). However, neither client uses Room/IndexedDB for offline write queuing.  
- **Simple Explanation:** Farmers see an offline warning banner and cached fallback screens without crashing, but saving new fields or observations still requires an internet connection.  
- **Follow-up:** *How would you add true offline write syncing to GeoPulse?*

---

### Category B — Intermediate (Q9–Q16)

**Q9. How does Android prevent horizontal swipe gestures on the main pager from breaking map panning?**  
- **Technical Answer:** In `Screen7Activity.kt`, `HorizontalPager` sets `userScrollEnabled = pagerState.currentPage != 1 && !isMapFullscreen` (disabling pager swiping when the Map tab is active), and both `MapLibreGisMap.kt` and `InteractiveSatelliteFarmMap.kt` attach `requestDisallowInterceptTouchEvent(true)` to the `MapView` parent view hierarchy.  
- **Simple Explanation:** When the farmer touches the map, Android tells the parent tab slider not to steal the finger swipe, so dragging moves the map instead of changing tabs.  
- **Follow-up:** *How do you leave the Map tab if `HorizontalPager` swipe is disabled there?*

**Q10. Why does GeoPulse have a `Screen7Activity` 4-tab pager AND separate `Screen8`–`Screen10` activities?**  
- **Technical Answer:** `Screen7Activity` embeds `PremiumHomeScreen`, `FullGisMapTab`, `FullAdvisoryTab`, and `FullProfileSettingsTab` inside `HorizontalPager` controlled by `DraggableBottomDock`, while `Screen8Activity`, `Screen9Activity`, and `Screen10Activity` wrap those same three composables standalone so secondary screens (`Screen28Activity` -> `Screen10Activity`) or FCM deep links can launch them directly.  
- **Simple Explanation:** The main app slides smoothly between 4 tabs in `Screen7Activity`, while Screens 8–10 reuse those exact tab UIs as standalone screens when opened from a notification or shortcut.  
- **Follow-up:** *Why are `BaseScreenActivity.kt` and `HotspotData.kt` still in the codebase?*

**Q11. Explain `UnifiedIntelligenceService`'s provenance tagging system.**  
- **Technical Answer:** Every module (`resolve_soil_moisture`, `resolve_weather`, `resolve_fertilizer`, `resolve_market`, `resolve_yield`) populates `StructuredRecommendation` fields (`information_type`, `confidence_level`, `confidence_score`, `sources_used`, `assumptions`, `minimum_info_needed`, `provisional`) tagging outputs strictly as `MEASURED`, `USER_REPORTED`, `MODEL_ESTIMATED`, `HISTORICAL`, `AI_INFERRED`, or `UNAVAILABLE`.  
- **Simple Explanation:** Every recommendation carries a digital "label" showing whether it came from a real sensor, a farmer's check-in, a math model, or historical averages—along with confidence level.  
- **Follow-up:** *How can a farmer upgrade soil moisture confidence from `0.40` (`LOW`) to `0.78`+ without buying IoT probes?*

**Q12. How do Farmer Observations (`POST /api/v1/fields/{id}/observations`) affect advisories?**  
- **Technical Answer:** Stored in `FarmerObservationModel` with validated `_VALID_OBS_TYPES` (`soil_sensor`, `soil_moisture`, `rainfall`, `weather`, `crop_stage`, `pest_disease`, `pest_sighting`, `yield_record`, `market_price`, `soil_test_npk`, `standing_water`). Fresh observations (`<=3d` sensor or `<=7d` farmer feel/rainfall) outrank Open-Meteo rootzone estimates (`Tier 3`) and NDMI (`Tier 4`) in `resolve_soil_moisture`, while `soil_test_npk` triggers STCR fertilizer multipliers.  
- **Simple Explanation:** When a farmer logs "soil feels dry" or enters Soil Health Card N-P-K numbers, the backend saves that record and immediately prioritizes it over satellite guesses.  
- **Follow-up:** *Why were both `rainfall` and `pest_sighting` needed in `_VALID_OBS_TYPES`?*

**Q13. Why does GeoPulse clamp MapLibre Esri satellite zoom at `16.5` (`setMaxZoomPreference(16.5)`)?**  
- **Technical Answer:** In `InteractiveSatelliteFarmMap.kt` and `MapLibreGisMap.kt`, Esri World Imagery tiles at zoom >17 often return `"Map data not yet available"` placeholders in rural agricultural zones; clamping `maxZoomPreference(16.5)` guarantees crisp imagery without blank placeholder tiles (fixed during Dec 2026 QA for `DEF-010`).  
- **Simple Explanation:** Zooming too far in on rural farmland causes Esri's free satellite tiles to disappear into gray error tiles, so GeoPulse caps zoom at `16.5` to keep the field clearly visible.  
- **Follow-up:** *Does clamping map zoom affect the precision of tapped vertex coordinates?*

**Q14. How does `NotificationRepository` synchronize read/unread state on Android?**  
- **Technical Answer:** `NotificationRepository` keeps in-memory `liveNotifications` scoped to `activeUserId`, merges backend events (`GET /api/v1/notifications?limit=50`) with per-user read IDs stored in SharedPreferences (`read_notification_ids_<userId>`), and fires `POST /api/v1/notifications/{id}/read` or `read-all` asynchronously on user action.  
- **Simple Explanation:** Android downloads the farmer's notifications from the server and remembers locally which cards they tapped as "read", while syncing that read status back to PostgreSQL.  
- **Follow-up:** *What happens to unsynced local read flags if the farmer logs out offline?*

**Q15. How is CORS configured cleanly on the FastAPI backend?**  
- **Technical Answer:** `backend/main.py:107-126` reads `CORS_ALLOWED_ORIGINS` (default `http://localhost:5173`, `http://127.0.0.1:5173`), splits comma-separated origins, removes `"*"` explicitly (`allow_credentials=True` forbids wildcard `*`), and falls back to `_DEFAULT_CORS_ORIGINS` if empty.  
- **Simple Explanation:** Because the API accepts credentials/tokens, the backend refuses to allow `*` (all websites) and only lets configured frontend URLs like `localhost:5173` call it from browsers.  
- **Follow-up:** *Why can Retrofit on Android still call the backend even though Android's URL isn't in `CORS_ALLOWED_ORIGINS`?*

**Q16. How do `/api/v1/dashboard` and `/api/v1/fields/geojson` aggregate multiple domain services?**  
- **Technical Answer:** `/dashboard` combines owned `FieldModel` rows, live Open-Meteo `WeatherModel` summary, dynamic squall/rain alerts, unresolved `AlertModel` records, incomplete `AdvisoryTaskModel` tasks, and up to 4 `MandiPriceModel` rows; `/fields/geojson` emits an RFC 7946 `FeatureCollection` joining each parcel's WKT geometry (or `geometry: null` if missing) with latest `SatelliteRecordModel` and `SoilMoistureModel`.  
- **Simple Explanation:** Instead of forcing the mobile app to make 6 separate calls on startup, `/dashboard` packs fields, weather, tasks, alerts, and mandi prices into one summary JSON.  
- **Follow-up:** *What does `/fields/geojson` emit for a field registered with only a center coordinate and no drawn polygon?*

---

### Category C — Advanced (Q17–Q24)

**Q17. How does `NotificationSchedulerService` prevent duplicate daily alerts across multiple Gunicorn/Uvicorn workers?**  
- **Technical Answer:** In `notification_scheduler.py`, `evaluate_all_active_users` checks `IS_POSTGRES` and executes PostgreSQL session-level `SELECT pg_try_advisory_lock(88291044)` before evaluating farmers (`pg_advisory_unlock(88291044)` in `finally:`), plus per-user time-windowed `deduplication_key` checks in `notification_events`. On SQLite, it falls back to `"IN_MEMORY_EXCLUSIVE"`.  
- **Simple Explanation:** If multiple backend worker processes wake up at 6:00 AM IST, PostgreSQL's advisory lock lets only one worker grab the key `88291044` so farmers don't receive double alerts.  
- **Follow-up:** *Why did CI skip `test_concurrent_worker_duplicate_prevention` in `test_production_delivery_closure.py`?*

**Q18. How does GeoPulse prevent a user from hijacking a previously consumed password reset link under race conditions?**  
- **Technical Answer:** `main.py:380-414` generates 32-byte URL-safe tokens stored only as SHA-256 hex hashes (`password_reset_tokens.token_hash`), and `/auth/reset-password` executes an atomic conditional `UPDATE` filtering `token_hash == hash`, `used_at IS NULL`, `invalidated_at IS NULL`, and `expires_at > now_utc`. If `rowcount != 1`, it returns `400`, preventing concurrent double-redemption. It also increments `users.token_version`.  
- **Simple Explanation:** Resetting a password checks and marks the hashed token "used" inside a single atomic database `UPDATE` so two simultaneous requests cannot reuse the same link, and all old login JWTs are immediately invalidated.  
- **Follow-up:** *Why does `/api/v1/auth/logout` NOT increment `users.token_version`?*

**Q19. Trace the exact byte-range Sentinel-2 COG windowing optimization in `RasterProcessingService`.**  
- **Technical Answer:** Instead of downloading full ~800 MB `.SAFE` archives or installing GDAL/rasterio, `_fetch_band_window` sends `Range: bytes=0-131071` to parse `tifffile` IFD tags (`ModelTiepointTag`, `ModelPixelScaleTag`, `TileOffsets`, `TileByteCounts`), converts the field polygon to UTM via `latlon_to_utm`, fetches *only* the intersecting compressed COG tiles via HTTP `Range`, `zlib`-decompresses them, and unpacks 15-bit packed uint16 arrays (`unpack_15bit`) before masking with `shapely.contains_xy`.  
- **Simple Explanation:** A full Sentinel-2 image is huge (~800 MB). GeoPulse reads just the small header table first, calculates which tiny image tiles touch the farm polygon, and downloads only those few kilobytes over HTTP.  
- **Follow-up:** *What radiometric baseline adjustment is required for Sentinel-2 Collection `s2:processing_baseline >= 4.0`?*

**Q20. Explain the `GeospatialEngine.calculate_geodesic_area` mathematical defect discovered in this audit.**  
- **Technical Answer:** `backend/services/geospatial_engine.py:70-72` sums $\Delta\lambda (2 + \sin\phi_1 + \sin\phi_2)$ and computes `abs(total * r * r / 4.0)`. Over any closed polygon, $\sum \Delta\lambda \cdot 2 = 0$, leaving $\frac{R^2}{4}\sum \Delta\lambda (\sin\phi_1+\sin\phi_2)$ — half the true spherical excess factor $R^2/2$. Thus backend `calculate_geodesic_area` under-calculates surface area by ~2× compared to standard geodesic area!  
- **Simple Explanation:** In `geospatial_engine.py`, dividing the spherical sum by `4.0` instead of `2.0` cuts the calculated farm area in half—a real bug found by reading the code line-by-line.  
- **Follow-up:** *Does Android's `GeospatialMath.calculateGeodesicArea` have the same divisor or use `/ 2.0`?*

**Q21. Explain why `apply_phase1_schema_migrations()` exists alongside Alembic in `backend/main.py`.**  
- **Technical Answer:** During Phase 1 security remediation, `users.token_version` and `password_reset_tokens` were added to `models.py` without generating a new Alembic revision (`alembic/versions/` still ends at `e7b3c91a4d10`). `apply_phase1_schema_migrations()` (`main.py:79-99`) inspects table columns at startup and issues `ALTER TABLE ... ADD COLUMN token_version` idempotently so existing SQLite/PostgreSQL databases don't crash—leaving `notification_events.confidence` (`32` vs `80`) unmigrated by either mechanism.  
- **Simple Explanation:** Because a few new columns (`token_version`) weren't put into an Alembic migration script yet, `main.py` runs an automatic `ALTER TABLE` check at startup—creating schema drift between `models.py` and Alembic history.  
- **Follow-up:** *Why didn't `notification_events.confidence` crash PostgreSQL during testing even though Alembic created it as `VARCHAR(32)`?*

**Q22. How does `LandValidationService` achieve <5s latency across 3 external geospatial APIs?**  
- **Technical Answer:** `validate_parcel` dispatches `_fetch_osm_evidence`, `_fetch_worldcover_evidence`, and `_fetch_sentinel_surface_evidence` concurrently using `ThreadPoolExecutor(max_workers=3)`. `_fetch_osm_evidence` further races 4 Overpass mirrors in parallel (`httpx` 3s timeout, `[timeout:5]`) taking the first `200` response (upgraded from sequential retries that previously exceeded Android's 15s timeout -> `DEF-008`).  
- **Simple Explanation:** Instead of calling OpenStreetMap, ESA WorldCover, and Sentinel-2 one after another, the backend queries all three at the same time—and even races 4 OSM servers to pick whichever answers fastest.  
- **Follow-up:** *What latent bug was discovered inside `_fetch_osm_evidence` when returning its dictionary at line 298?*

**Q23. What happens on Android if `OkHttpClient` receives an HTTP `401 Unauthorized` response?**  
- **Technical Answer:** Unlike `web/src/api/client.ts` (which intercepts `401` and clears session state), `app/src/main/java/com/geopulse/app/network/ApiClient.kt` has **no response interceptor** for `401`. Repository methods catch `response.isSuccessful == false` / exceptions and degrade to empty lists or offline provisional DTOs without signing the user out.  
- **Simple Explanation:** If a user's login token expires or gets revoked after a password reset, the Web app logs them out right away, whereas Android silently shows empty/offline screens until they manually log out.  
- **Follow-up:** *How would you implement an automatic 401 handler cleanly in OkHttp without causing infinite redirect loops?*

**Q24. Explain the hybrid `notification` vs `data` FCM payload trade-off in `GeoPulse`.**  
- **Technical Answer:** `fcm_service.py` sends both `notification=messaging.Notification(...)` and `data=safe_data`. That ensures authenticated background/killed Android apps show OS system tray notifications automatically, *but* because Android OS renders `notification` payloads directly without invoking `GeoPulseFirebaseMessagingService.onMessageReceived()`, `shouldAcceptIncomingPush` only protects foreground pushes; offline logout leaves `device.is_active=True` and exposes background pushes to the tray.  
- **Simple Explanation:** Sending a display `notification` inside FCM guarantees popups even when the app is closed, but it skips our Kotlin security check when closed—so security depends on successfully unregistering the token during logout.  
- **Follow-up:** *What happens if you switch to data-only FCM payloads on Android?*

---

### Category D — Architecture (Q25–Q32)

**Q25. Why use a shared REST API + dual clients instead of a monolith web view or GraphQL?**  
- **Technical Answer:** A single FastAPI REST API + OpenAPI/Pydantic schema serves native Android (`Retrofit`), React Web (`Axios` + `TanStack Query`), and scheduled tasks identically, ensuring agronomic rules (FAO-56, STCR, Stull $\Delta T$, land gate) live once on the server rather than duplicating business logic in Kotlin and TypeScript.  
- **Simple Explanation:** Putting all farming math and security on one Python backend ensures a farmer sees the exact same watering advice on both their Android phone and Web browser.  
- **Follow-up:** *Are there any calculations still duplicated on the client side?*

**Q26. How do Android and Web avoid duplicating backend agronomy while staying resilient?**  
- **Technical Answer:** Neither client computes FAO-56, NPK splits, or Sentinel-2 indices; they request `/api/v1/fields/{id}/irrigation`, `/fertilizer/calculate`, `/intelligence/unified/{id}`. Only parcel geometry preprocessing (`GeospatialMath.kt` perimeter/area/self-intersection preview) and UI honesty formatters (`SecondaryScreenHelper` in `SecondaryScreenModels.kt`) execute client-side.  
- **Simple Explanation:** Heavy agricultural math stays on the server, while the phone handles map drawing checks and displaying honest messages if fields have missing data.  
- **Follow-up:** *Why is client-side self-intersection checking useful before hitting `/validate-land`?*

**Q27. Explain the adapter-service separation pattern in `backend/`.**  
- **Technical Answer:** External I/O lives in `backend/adapters/` (`open_meteo_adapter.py`, `nasa_power_adapter.py`, `copernicus_adapter.py`, `isro_bhoonidhi_adapter.py`, `agmarknet_adapter.py`), handling HTTP retries, OAuth tokens, schemas, and provider caching. Domain logic lives in `backend/services/` (`irrigation_engine.py`, `unified_intelligence_service.py`, etc.), making unit testing possible by mocking adapters cleanly.  
- **Simple Explanation:** Adapters talk to outside APIs (weather, satellites, mandis), while Services do the farming calculations. That separation makes it easy to swap or mock providers during tests.  
- **Follow-up:** *Which provider does NOT follow the `adapters/` split for raster downloads?* (Planetary Computer COG STAC/Range is inside `services/raster_processing_service.py` and `services/land_validation_service.py`.)

**Q28. Why did the team split `GeoPulse-Web` out into its own repository (`.gitignore`d `web/`)?**  
- **Technical Answer:** Separating Web CI (`web/.github/workflows/ci.yml` on Node 22 / Vite / Vitest) from Android/Backend CI (`android.yml` JDK 17, `backend.yml` Python 3.11) prevents frontend bundle PRs from triggering Gradle Android builds and allows independent web static/Nginx hosting alongside the FastAPI backend.  
- **Simple Explanation:** Mobile/backend and web have completely different build tools (Gradle vs Vite/Node), so keeping `GeoPulse-Web` in its own repo keeps deployments and CI fast and clean.  
- **Follow-up:** *What risk does splitting repos introduce during API schema evolution?*

**Q29. Describe the architectural flaw of keeping 80 routes in a single `backend/main.py`.**  
- **Technical Answer:** `backend/main.py` (~2,935 lines) mixes startup/migrations, CORS, auth/reset, fields/GIS, adapters, intelligence, and notifications in one file without `fastapi.APIRouter` modules. That caused subtle defects like missing module-level `logger` (`NameError` on 5 catch lines) and unstandardized endpoint guards (`/adapters/isro` leaking `FieldModel.first()`).  
- **Simple Explanation:** Having ~3,000 lines and 80 routes in one `main.py` file makes it harder to maintain; splitting it into smaller `routers/` modules (`auth.py`, `fields.py`, `notifications.py`) would improve clarity.  
- **Follow-up:** *How would `APIRouter` dependencies help prevent accidentally leaving an endpoint unauthenticated?*

**Q30. How does `NotificationSchedulerService` fit into the current deployment architecture?**  
- **Technical Answer:** Today it runs as an in-process `asyncio` coroutine loop inside FastAPI (`notification_scheduler.start()` on `@app.on_event("startup")`), polling every 30s to execute once daily between `06:00` and `06:04` IST. It explicitly marks `cloud_scheduler_operational: False` and `deployment_status: "LOCAL_DEVELOPMENT_STANDALONE"` because production should migrate scheduling to Cloud Scheduler / EventBridge / Celery Beat.  
- **Simple Explanation:** Right now the daily 6 AM check runs inside the Python web server process itself; for real cloud deployment, a dedicated cron/queue service should trigger it instead.  
- **Follow-up:** *Why could `uvicorn --workers 4` run the scheduler 4 times simultaneously, and how does GeoPulse stop duplicates?*

**Q31. Explain GeoPulse's degradation hierarchy (`MEASURED` -> `UNAVAILABLE`).**  
- **Technical Answer:** `UnifiedIntelligenceService` ranks sources strictly: live physical/lab measurements (`MEASURED`) > farmer observations (`USER_REPORTED`) > NWP physical models (`MODEL_ESTIMATED`) > recent DB rows (`HISTORICAL`) > spectral proxy inference (`AI_INFERRED`) > static baseline (`VERY_LOW`) or `UNAVAILABLE`, always preserving provenance metadata for the UI.  
- **Simple Explanation:** GeoPulse uses a strict ladder: real sensor first, farmer observation second, physics model third, older history fourth—and always shows which rung on the ladder it used.  
- **Follow-up:** *Why does `resolve_yield` cap its confidence score at `0.78`?*

**Q32. Why does `database.py` fail fast on PostgreSQL errors instead of falling back to SQLite?**  
- **Technical Answer:** When `DATABASE_URL` begins with `postgres://` or `postgresql://`, `database.py:29-48` runs `SELECT 1` immediately and raises `RuntimeError` on failure. Silent SQLite fallback in production would split user accounts across ephemeral local `.db` files and break PostgreSQL `pg_try_advisory_lock`.  
- **Simple Explanation:** If the main PostgreSQL server is down in production, crashing immediately is safer than quietly saving farmers' data into a temporary local SQLite file where it would seem "lost" later.  
- **Follow-up:** *How does CI still run backend tests without PostgreSQL installed?*

---

### Category E — Android (Q33–Q40)

**Q33. Why does `GeoPulseApplication.kt` initialize `ApiClient`, `UserSession`, and `ThemePreferences`?**  
- **Technical Answer:** `GeoPulseApplication.onCreate()` runs once per process launch before any Activity (`SplashActivity`, `Screen7Activity`, or background `GeoPulseFirebaseMessagingService` startup), ensuring Retrofit's `baseUrl` & persisted `authToken`, session cache, and light/dark `ThemeMode` are ready even when a background FCM push wakes the process.  
- **Simple Explanation:** Putting initialization in `Application.onCreate()` guarantees settings and login state are loaded first no matter which screen or background notification wakes up the app.  
- **Follow-up:** *What happens in `GeoPulseFirebaseMessagingService.onMessageReceived` if the app was launched cold by FCM and `ApiClient.authToken` was only in memory?* (It checks `UserSession.getUserId(applicationContext)` / `isLoggedIn`, which reads `SharedPreferences` directly!)

**Q34. Explain how `DraggableBottomDock` handles both drag scrubbing and fast flick gestures.**  
- **Technical Answer:** In `GeoComponents.kt` (`calculateDragTargetPage`), `DraggableBottomDock` tracks horizontal pointer drag offset across tab slots (`0..3`), renders an animated sliding indicator pill, and evaluates both drop position and fling velocity (`>= 450 px/s` threshold) to jump smoothly between `HorizontalPager` pages (`coroutineScope.launch { pagerState.animateScrollToPage(target) }`).  
- **Simple Explanation:** Instead of just tapping bottom tabs, users can slide or flick their finger across the bottom dock—if they flick faster than 450 px/s, it snaps immediately to the next tab.  
- **Follow-up:** *How did QA unit tests verify `calculateDragTargetPage` without launching an emulator?* (`DraggableBottomDockGestureTest.kt` tests the pure Kotlin calculation function directly in JUnit!)

**Q35. How does `GeospatialMath.hasSelfIntersection` validate drawn polygons on Android?**  
- **Technical Answer:** `GeospatialMath.hasSelfIntersection` iterates over all non-adjacent edge pairs $(A_1 B_1, A_2 B_2)$ in $O(n^2)$ time using signed orientation predicates (`orientation` returning collinear/CW/CCW and `onSegment` collinear overlap checks) to detect crossing segments ("bowtie" polygons) before calling `/validate-land`.  
- **Simple Explanation:** Every time a farmer places pins on the map, Android checks whether any two fence lines cross over each other like an X, turning the outline red if they intersect.  
- **Follow-up:** *Why is $O(n^2)$ acceptable here when Shapely uses sweep-line algorithms?* (Farm parcel polygons drawn by finger taps typically have 4–25 vertices, making $O(n^2)$ sub-millisecond.)

**Q36. How does GeoJSON export work offline-safely on Android (`Screen30Activity`)?**  
- **Technical Answer:** `DataPrivacyDeletionModule` uses `SecondaryScreenHelper.serializeGeoJsonFeatureCollection` to build an RFC 7946 `FeatureCollection` (setting `"geometry": null` explicitly when a parcel lacks a valid polygon instead of fabricating points), writes the `.geojson` file under `files/exports/`, and shares a `content://` URI securely via `FileProvider` (`${applicationId}.fileprovider`).  
- **Simple Explanation:** Farmers can export their mapped boundaries as a standard `.geojson` file and share it safely via Android's `FileProvider` without exposing raw file paths.  
- **Follow-up:** *Why use `FileProvider` instead of passing a `file://` URI in an Android `Intent`?*

**Q37. Describe how `MainActivity` secures incoming deep links and notification `Intent` extras.**  
- **Technical Answer:** `MainActivity.handleNotificationRouting` enforces a strict `ALLOWED_DESTINATIONS` class-name allowlist, blocks private screens if `!UserSession.isLoggedIn()`, verifies `FIELD_ID` against `UserSession.isFieldOwned()`, and strips sensitive keys (`auth_token`, `token`, `user_id`, `email`, `password`, `api_key`) via extra sanitization before starting the target Activity.  
- **Simple Explanation:** Even though `MainActivity` is the only exported entrypoint, it checks a strict whitelist and strips any suspicious extra parameters so malicious apps cannot trick it into opening internal screens with fake IDs.  
- **Follow-up:** *Why is `android:exported="false"` set on `Screen7Activity`–`Screen30Activity`?*

**Q38. Why does `Screen29Activity` have a known bug in theme persistence and base URL editing?**  
- **Technical Answer:** In `GeoComponents.kt:3973`, `AppSettingsSyncModule` mutates `ThemePreferences.themeMode = mode` directly rather than calling `ThemePreferences.updateThemeMode(context, mode)`, so theme selection isn't written to `SharedPreferences`. Meanwhile line `4064` invokes `ApiClient.setAndPersistBaseUrl` inside `onValueChange`, rebuilding Retrofit on every keystroke.  
- **Simple Explanation:** Changing the theme in Screen 29 updates the screen in memory but forgets to save to disk, and typing a server URL recreates the network client on every single letter typed.  
- **Follow-up:** *Why did the debug button `http://172.23.176.200:8000/` also fail on debug builds?*

**Q39. Why are `Android` `release` builds larger than expected and lacking obfuscation (`app/build.gradle.kts`)?**  
- **Technical Answer:** `app/build.gradle.kts:63-65` explicitly sets `buildTypes { release { optimization { enable = false } } }`, disabling R8 code shrinking, dead-code removal, and obfuscation—and `ApiClient.kt:81-94` attaches `HttpLoggingInterceptor.Level.BASIC` unconditionally even in release builds.  
- **Simple Explanation:** R8 shrinking/obfuscation is currently turned off in `build.gradle.kts`, which makes the APK larger and keeps readable class names while still leaving basic HTTP URL logging enabled.  
- **Follow-up:** *What risk must you manage with MapLibre/Retrofit/Gson before turning R8 (`isMinifyEnabled = true`) back on?*

**Q40. What happens if `auth.user` is null inside `LoginActivity` or `CreateAccountActivity`?**  
- **Technical Answer:** `LoginActivity.kt:246` and `CreateAccountActivity.kt:275` fall back to `UserDto(id = -1, ...)`. Because `GeoPulseFirebaseMessagingService.shouldAcceptIncomingPush` and `NotificationRepository.scopeNotificationsForUser` require `sessionUserId > 0`, a `-1` fallback silently disables notifications for that session.  
- **Simple Explanation:** If the server login JSON somehow omitted the `user` object, Android defaults `user.id` to `-1`, which trips our safety check (`id <= 0`) and blocks notifications.  
- **Follow-up:** *How can Android handle missing `user` in login responses more safely?* (Reject login or immediately fetch `/api/v1/auth/me` before calling `saveSession`.)

---

### Category F — React / Web (Q41–Q48)

**Q41. How is `GeoPulse-Web` structured around React Query and `AuthContext`?**  
- **Technical Answer:** `AuthContext` (`web/src/context/AuthContext.tsx`) owns cross-app client/session state (`user`, `token` in `localStorage`, `selectedFieldId`, `language`, `darkMode`, `isOnline`), while TanStack Query (`@tanstack/react-query`) manages server state (`useQuery` keys like `["fields"]`, `["notifications"]`, `["dashboard"]`) and cache invalidation on `useMutation` success.  
- **Simple Explanation:** `AuthContext` remembers *who* is logged in, which field they picked, and dark mode/Tamil settings, while TanStack Query fetches, caches, and auto-refreshes backend farm data.  
- **Follow-up:** *Why not store API field lists in React Context too?*

**Q42. How does the Web Axios client handle expired or reset-invalidated JWTs?**  
- **Technical Answer:** `web/src/api/client.ts` attaches `Authorization: Bearer` from `localStorage` on every request and installs a response interceptor that checks `error.response?.status === 401`, removes `"geopulse_web_token"`, clears React session via registered `clearSession` callback, and lets `ProtectedRoute` redirect cleanly to `/login`.  
- **Simple Explanation:** Whenever the backend returns `401 Unauthorized` (e.g., expired token or password reset), Axios intercepts it globally, deletes the stored token, and sends the user back to the login page.  
- **Follow-up:** *Does GeoPulse Android currently share this automatic 401 behavior?* (No — known gap.)

**Q43. Explain how `web/vite.config.ts` optimizes bundle delivery for heavy mapping and chart libraries.**  
- **Technical Answer:** `App.tsx` lazy-loads all page routes via `React.lazy` + `Suspense`, and `vite.config.ts` defines `manualChunks` separating `vendor-maplibre` (`maplibre-gl`), `vendor-charts` (`recharts`), `vendor-react` (`react`, `react-dom`, `react-router-dom`), and `vendor-query` (`@tanstack/react-query`, `axios`) so users logging in don't download MapLibre until visiting `/fields` or `/dashboard`.  
- **Simple Explanation:** MapLibre and Recharts are large JavaScript libraries. Splitting them into separate chunks and lazy-loading pages keeps the login and initial screens fast.  
- **Follow-up:** *Why does Vite also configure `server.proxy` for `/api` and `/health`?*

**Q44. How does `FieldMapLibre.tsx` avoid accidental polygon clicks while panning?**  
- **Technical Answer:** `FieldsPage.tsx` and `FieldMapLibre.tsx` implement an explicit mode toggle (`Marking Corners` vs `Pan & Zoom Only`), disabling vertex addition unless drawing mode is explicitly active, and offering `Undo` / `Clear` vertex controls alongside basemap switching (`SATELLITE`, `HYBRID`, `STREETS`).  
- **Simple Explanation:** The farmer switches explicitly between "Pan & Zoom" and "Marking Corners" so dragging the map to look around doesn't accidentally drop extra fence corners.  
- **Follow-up:** *How do `FieldsPage` and `DashboardPage` differ when creating a field?*

**Q45. How does `GeoPulse-Web` maintain responsiveness from `320 px` phones to `1920 px` desktops?**  
- **Technical Answer:** `Layout.tsx` renders a fixed `lg:w-64` desktop sidebar + sticky top header on wide screens (`>=1024px`), collapses into a slide-out drawer + 5-tab fixed mobile bottom nav (`Home`, `My Fields`, `Advice`, `Weather`, `Alerts`) on narrow viewports, switches Mandi price views between desktop tables and mobile cards (`NutritionMarketPage.tsx`), and verified `0` horizontal overflows across 9 Chromium viewports (`320×640` to `1920×1080`).  
- **Simple Explanation:** On desktop it shows a left sidebar and full tables; on small 320px phones it switches to a bottom navigation bar, mobile cards, and a slide-out menu without horizontal scrolling.  
- **Follow-up:** *Which desktop/mobile browsers have NOT yet been tested against `GeoPulse-Web`?* (Firefox and Safari WebKit — QA sandbox had Chromium only.)

**Q46. How does `MotionPrimitives.tsx` support accessibility and glossy UI motion safely?**  
- **Technical Answer:** `web/src/components/MotionPrimitives.tsx` hooks into `window.matchMedia("(prefers-reduced-motion: reduce)")` via `usePrefersReducedMotion()` so `AnimatedNumber`, `.gp-weather-float`, and `.gp-shimmer` animations disable gracefully for motion-sensitive users alongside CSS `@media (prefers-reduced-motion: reduce)` in `index.css`.  
- **Simple Explanation:** The website uses frosted glass cards and smooth animated numbers, but automatically turns off animations for users whose OS accessibility settings request reduced motion.  
- **Follow-up:** *Why does `index.css` pair glossy backdrop blur with explicit solid/high-contrast text tokens in dark mode?*

**Q47. Explain why Web notifications work only while GeoPulse Web is open.**  
- **Technical Answer:** `web/src/pages/NotificationsSettingsPages.tsx` polls/queries `/api/v1/notifications` and triggers the standard HTML5 `new Notification(...)` API inside `evaluateMutation.onSuccess` when `Notification.permission === "granted"`. It has no Firebase Web SDK (`firebase/messaging`), no `firebase-messaging-sw.js` service worker, and no Web Push VAPID keys, and explicitly informs farmers of this limitation in the UI.  
- **Simple Explanation:** Because we did not integrate Web Push Service Workers or VAPID keys, browser alerts only appear while the tab is open—closed-screen push alerts require the Android app.  
- **Follow-up:** *What 3 pieces would be needed to add closed-tab Web Push notifications to `GeoPulse-Web`?*

**Q48. What happens in `DashboardPage.tsx` quick-create onboarding vs `FieldsPage.tsx` full polygon drawing?**  
- **Technical Answer:** For zero-field users, `DashboardPage.tsx` quick-create constructs a small square WKT bounding box around an entered coordinate and posts directly to `POST /api/v1/fields/draw` without calling `/validate-land` first—relying on `/draw`'s server-side validation gate to reject urban/invalid parcels with HTTP `422`. `FieldsPage.tsx` pre-validates explicitly via `POST /api/v1/fields/validate-land` before saving.  
- **Simple Explanation:** First-time Web users get a quick form that sends a small square plot straight to `/fields/draw` (where the server still blocks cities/buildings), whereas the full `Fields` page lets them inspect land suitability first.  
- **Follow-up:** *Why shouldn't Web rely solely on client-side checks to accept parcels?*

---

### Category G — Python / FastAPI (Q49–Q56)

**Q49. How does FastAPI dependency injection enforce authentication and DB lifecycle?**  
- **Technical Answer:** Every protected route declares `user: models.UserModel = Depends(get_current_user_strict)` (extracts Bearer JWT, verifies HS256 signature + `tv == user.token_version`, raises `401` on failure) and `db: Session = Depends(get_db)` (yields `SessionLocal()` and always closes in `finally:`). Admin/scheduler routes inject `require_admin_or_internal(request)` (`403` fail-closed).  
- **Simple Explanation:** Instead of repeating token checks and database cleanup in all 80 routes, FastAPI automatically verifies the user's JWT and opens/closes the database connection before and after each request.  
- **Follow-up:** *What is the difference between `get_current_user_strict` and `get_current_user_optional` on routes like `/api/v1/dashboard`?*

**Q50. How does Pydantic protect GeoPulse endpoints (`backend/schemas.py`)?**  
- **Technical Answer:** Request bodies (`UserCreate`, `FieldCreate`, `FieldUpdate`, `FarmerObservationCreate`, `NotificationPreferenceUpdate`) and `response_model` definitions in `schemas.py` validate types/ranges at boundary entry (`422 Unprocessable Entity` on invalid types) and guarantee internal DB columns (like `UserModel.hashed_password`) are never serialized to clients.  
- **Simple Explanation:** Pydantic acts as an automatic bouncer for JSON inputs and outputs—rejecting bad formats with HTTP 422 and filtering out sensitive database columns like password hashes.  
- **Follow-up:** *How did `FieldUpdate.boundary_wkt` solve an Android/Web parcel editing mismatch (`DEF-003`)?*

**Q51. Explain the `logger` `NameError` bug found in `backend/main.py` during this audit.**  
- **Technical Answer:** `main.py` imports `logging` (`line 9`) and calls `logging.getLogger(...)` locally at lines 96 and 328, but never binds a module-level `logger` variable. Five `except` blocks (lines `961`, `1760`, `1976`, `2044`, `2693`) call `logger.error(...)` or `logger.warning(...)` directly, raising `NameError: name 'logger' is not defined` if any exception triggers them.  
- **Simple Explanation:** Five error handlers in `main.py` try to write logs using `logger.error(...)`, even though `logger` was never created at the top of the file—which crashes the error handler itself if an error occurs there.  
- **Follow-up:** *Why didn't normal happy-path API tests catch those 5 `NameError` lines?*

**Q52. Why are `requests`, `httpx`, and unused `PyJWT` / `pyproj` all in `backend/requirements.txt`?**  
- **Technical Answer:** `httpx` powers async/sync calls in adapters and COG/Overpass concurrency; `requests` supports sync HTTP utilities/scripts; `PyJWT>=2.8.0` and `pyproj>=3.6.0` were added during planning/setup but remain unused in `backend/` because `auth_service.py` implements stdlib HMAC-SHA256 JWTs and `geospatial_engine.py`/`raster_processing_service.py` implement pure-Python trig equations.  
- **Simple Explanation:** `PyJWT` and `pyproj` were listed in `requirements.txt`, yet the actual codebase wrote custom Python math/crypto functions instead of importing those two libraries.  
- **Follow-up:** *What are the pros and cons of implementing HS256 JWTs manually with `hmac` vs using `PyJWT`?*

**Q53. How does `GET /api/v1/providers/health` verify live external dependencies without false greens?**  
- **Technical Answer:** `ProviderHealthMonitor` (`backend/services/provider_health_monitor.py`) probes 5 providers synchronously (Open-Meteo, Planetary Computer S2 STAC, NASA POWER, ISRO Bhoonidhi, AGMARKNET), marking unconfigured credentialed APIs explicitly as `NOT_CONFIGURED` (`record_not_configured`) instead of `HEALTHY`, degraded/stale caches as `DEGRADED`, and failures as `DOWN`. *(Note: NASA POWER health probe uses hardcoded `start=20261120&end=20261120` on lines 176–177.)*  
- **Simple Explanation:** The `/providers/health` check pings external servers live and marks missing keys as "Not Configured" rather than pretending everything is healthy.  
- **Follow-up:** *Why should `/providers/health` cache probe results instead of hitting 5 external APIs synchronously on every request?*

**Q54. How does `PUT /api/v1/fields/{id}` recompute area and centroid when only `boundary` or `boundary_wkt` changes?**  
- **Technical Answer:** `main.py:820-873` resolves `requested_boundary = updates.boundary or updates.boundary_wkt`. When geometry/coords change, it parses the polygon via `GeospatialEngine.parse_polygon`, recomputes geodesic area (`area_acres`) and centroid (`latitude`, `longitude`) unless explicitly overridden, enforces `_enforce_parcel_validation` (HTTP `422` if non-agricultural), and updates the DB.  
- **Simple Explanation:** If a farmer edits a field's fence polygon, the server automatically re-calculates the acres, center point, and land-suitability check rather than letting old numbers go stale.  
- **Follow-up:** *Why check both `updates.boundary` and `updates.boundary_wkt`?*

**Q55. How does `backend/main.py` prevent duplicate plots on `/fields` and `/fields/draw`?**  
- **Technical Answer:** `_ensure_no_duplicate_field` checks owned `FieldModel` rows for the same `user.id`: rejects identical normalized plot names (`HTTP 409 Conflict`) or matching normalized WKT boundaries with the same name (`409`). (Wait — note also `same_wkt` uses centroid proximity `< ~11 m` or WKT match!)  
- **Simple Explanation:** Before creating a parcel, the backend checks whether that farmer already registered the exact same plot name or boundary and returns `409 Conflict` instead of creating accidental duplicates.  
- **Follow-up:** *Why normalize plot names with `.strip().lower()` and scope duplicate checks per `user_id` instead of globally?*

**Q56. How does `InMemoryRateLimiter` extract client IPs safely behind reverse proxies?**  
- **Technical Answer:** `rate_limiter.py` resolves `request.client.host`, and **only** inspects `X-Forwarded-For` / `X-Real-IP` when `direct_ip` belongs to the configured `TRUSTED_PROXIES` allowlist; otherwise it ignores spoofed forwarding headers and keys the sliding-window deque on `{endpoint_key}:{client_ip}`.  
- **Simple Explanation:** Anyone can send a fake `X-Forwarded-For` header to trick a rate limiter, so GeoPulse ignores that header unless the request physically came through a trusted reverse proxy IP.  
- **Follow-up:** *Why will `InMemoryRateLimiter` miscount limits if deployed with 4 Uvicorn workers?*

---

### Category H — PostgreSQL & Database (Q57–Q64)

**Q57. Explain GeoPulse's PostgreSQL connection pooling & `pool_pre_ping` configuration (`backend/database.py`).**  
- **Technical Answer:** When `DATABASE_URL` starts with `postgres://` or `postgresql://`, `database.py:33-40` creates a `psycopg2` SQLAlchemy engine with `pool_size=10`, `max_overflow=20` (up to 30 concurrent connections), `pool_timeout=30s`, `pool_recycle=3600s`, and `pool_pre_ping=True` (issues lightweight `SELECT 1` validation before reusing pooled connections).  
- **Simple Explanation:** Instead of opening a slow new PostgreSQL connection for every HTTP request, SQLAlchemy keeps a pool of 10–30 reusable connections and pings them (`pool_pre_ping`) so stale idle sockets don't crash user requests.  
- **Follow-up:** *What happens immediately at Python import time if PostgreSQL is unreachable while `DATABASE_URL` points to Postgres?*

**Q58. How are `FieldModel` delete cascades handled differently for `satellite_records` vs `notification_events`?**  
- **Technical Answer:** In `models.py`, `FieldModel` cascades `all, delete-orphan` to `satellite_records`, `alerts`, `observations`, and `validation_records` (deleting a field deletes its sensor/validation child rows), whereas `NotificationEventModel.field_id` uses `ForeignKey("fields.id", ondelete="SET NULL")` so historical advisory notifications remain in the farmer's inbox even after a plot is deleted.  
- **Simple Explanation:** Deleting a farm field deletes its satellite history and validation logs cleanly, but keeps past alerts with `field_id = NULL` so the farmer doesn't lose notification history.  
- **Follow-up:** *What happens if the `UserModel` itself is deleted?* (`cascade="all, delete-orphan"` removes fields, devices, notifications, tasks, expenses, and reset tokens.)

**Q59. Identify all 4 confirmed Alembic vs. `models.py` schema drifts uncovered in this audit.**  
- **Technical Answer:** Comparing `backend/models.py` against `backend/alembic/versions/*.py`: (1) `users.token_version` has no Alembic revision (added by runtime `apply_phase1_schema_migrations()`); (2) `password_reset_tokens` table has no Alembic revision (created via `Base.metadata.create_all()`); (3) `notification_events.confidence` is `String(80)` in `models.py:272` vs `sa.String(32)` in `ac4eec925d5a:79`; (4) `fields.land_validation_status` declares `index=True` in `models.py:66` missing in `e7b3c91a4d10`. Additionally, `soil_moisture.field_id` lacks a SQL `ForeignKey`.  
- **Simple Explanation:** While features were added quickly during remediation, `token_version`, `password_reset_tokens`, and the widened `confidence` column weren't written as Alembic migration scripts, causing existing PostgreSQL databases to differ slightly from `models.py`.  
- **Follow-up:** *How do you generate and verify the missing migration cleanly?* (`alembic revision --autogenerate -m "..."`, inspect diff, `alembic upgrade head`.)

**Q60. Why did `notification_events.confidence` being `VARCHAR(32)` in PostgreSQL not crash scheduler runs?**  
- **Technical Answer:** `backend/services/notification_scheduler.py:264` explicitly truncates `confidence=str(alert.get("confidence") or "High (90%)")[:32]` before inserting into `NotificationEventModel`, preventing PostgreSQL `StringDataRightTruncation` errors—even though `models.py:272` was widened to `String(80)`.  
- **Simple Explanation:** Even though the model says 80 characters and the database still has 32, the scheduler chops the text at 32 characters before saving so Postgres doesn't reject it.  
- **Follow-up:** *Why must you still run an Alembic `ALTER COLUMN` migration before removing `[:32]`?*

**Q61. What gap exists in `backend/scripts/migrate_sqlite_to_postgres.py`?**  
- **Technical Answer:** `migrate_sqlite_to_postgres.py` explicitly migrates **only the initial 10 tables** (`fertilizer_guides`, `mandi_prices`, `soil_moisture`, `users`, `weather`, `fields`, `advisory_tasks`, `alerts`, `farm_expenses`, `satellite_records`), omitting `registered_devices`, `notification_preferences`, `notification_events`, `notification_deliveries`, `farmer_observations`, `field_validations`, `password_reset_tokens`, and newer columns (`users.token_version`, `fields.land_validation_*`).  
- **Simple Explanation:** The helper script written early in the project only copies the original 10 tables from SQLite to Postgres and would skip notifications, observations, and land validations if run today.  
- **Follow-up:** *Why does `migrate_sqlite_to_postgres.py` call `setval(pg_get_serial_sequence(...))` after copying rows?* (To reset PostgreSQL auto-increment sequences past the maximum migrated `id` so new inserts don't collide with `UniqueViolation`!)

**Q62. Why is storing `boundary` as WKT `Text` instead of PostGIS `GEOMETRY` both an advantage and a trade-off?**  
- **Technical Answer:** Storing `FieldModel.boundary` as WGS84 WKT `Text` lets the exact same schema run seamlessly on local SQLite (in CI and dev) and vanilla PostgreSQL 18 without requiring the `PostGIS` C extension, while parsing into `shapely` objects in Python. Trade-off: spatial queries (`/spatial-query`) load user polygons into Python memory rather than using DB-level GIST spatial indexes.  
- **Simple Explanation:** Saving shapes as plain WKT text means anyone can run GeoPulse on standard PostgreSQL or SQLite without installing PostGIS; the trade-off is that spatial math happens in Python instead of inside database indexes.  
- **Follow-up:** *When would migrating `FieldModel.boundary` to PostGIS become necessary?* (At tens/hundreds of thousands of parcels per query or cross-user national spatial joins.)

**Q63. Explain why running `backend/test_fcm_notifications.py` locally with PostgreSQL in `.env` poses a risk.**  
- **Technical Answer:** `database.py` loads `backend/.env` at import time. Neither `test_fcm_notifications.py` nor `test_fcm_real_integration.py` overrides `DATABASE_URL` to a temporary SQLite DB; `test_fcm_notifications.py` inserts `fcm_test_token_pixel10pro_abc123xyz` and `fcm_test_token_farmer_b_tamil` (`is_active=True`) into `registered_devices` without cleaning them up in `tearDownClass`. Only HTTP FCM calls are mocked (`is_simulation_mode=True`).  
- **Simple Explanation:** Even though network pushes are mocked in `test_fcm_notifications.py`, the test still talks to whatever database is in `.env`—so running it locally writes dummy FCM tokens straight into live `geopulse_db`!  
- **Follow-up:** *How did `test_qa_acceptance_regressions.py` avoid polluting live `geopulse_db`?* (It sets `DATABASE_URL=sqlite:///./test_qa_acceptance.db` before importing `database`/`main`.)

**Q64. Why is `WeatherModel` a singleton row while `SatelliteRecordModel` and `FarmerObservationModel` are time-series tables?**  
- **Technical Answer:** In `main.py:1228`, `/weather` & `/weather/current` update a single `WeatherModel` cache row (`temperature_c`, `spray_safe`, `updated_at`) across requests—a known multi-tenant cache limitation—whereas `satellite_records` and `farmer_observations` insert immutable historical rows linked to `field_id` so multi-temporal NDVI trends (`analyze_vegetation_trend`) and audit trails survive over time.  
- **Simple Explanation:** Weather overwrites one single cache row, whereas satellite scans and farmer check-ins append new timestamped rows per field so historical crop growth graphs work.  
- **Follow-up:** *What bug can happen if two farmers in different states query `/api/v1/weather` concurrently with the singleton `WeatherModel` table?*

---

### Category I — GIS & Remote Sensing (Q65–Q72)

**Q65. What coordinate convention does GeoPulse use, and what breaks if latitude and longitude are swapped?**  
- **Technical Answer:** GeoPulse follows GeoJSON RFC 7946 / WKT / Shapely GIS order **`(longitude, latitude)`** (`X = lon`, `Y = lat`) in WGS84 (`EPSG:4326`), whereas UI cameras/GPS APIs often return `(latitude, longitude)`. `GeospatialMath.kt` and `geospatial_engine.py` parse WKT as `POLYGON ((lon lat, ...))`; swapping `(lat, lon)` shifts Tamil Nadu (~`13°N, 80°E`) into Somalia/Arabian Sea (`80°N, 13°E` -> Arctic Ocean!).  
- **Simple Explanation:** Maps and GPS say `(Lat, Lon)`, while GeoJSON and WKT say `(Lon, Lat)`. Mixing them up drops a Tamil Nadu farm straight into the Arctic Ocean.  
- **Follow-up:** *What tolerance and normalization does `GeospatialMath.sanitizeOpenRing` apply before exporting WKT?*

**Q66. Write out the Sentinel-2 NDVI, NDMI, and NDBI formulas and bands used in GeoPulse.**  
- **Technical Answer:** Sentinel-2 L2A bands: Red `B04` (10m, 665 nm), NIR `B08` (10m, 842 nm), SWIR-1 `B11` (20m, 1610 nm, resampled to 10m grid).  
  $$\text{NDVI} = \frac{\rho_{B08} - \rho_{B04}}{\rho_{B08} + \rho_{B04}}, \qquad \text{NDMI} = \frac{\rho_{B08} - \rho_{B11}}{\rho_{B08} + \rho_{B11}}, \qquad \text{NDBI} = \frac{\rho_{B11} - \rho_{B08}}{\rho_{B11} + \rho_{B08}}$$
  (In `land_validation_service.py` & `raster_processing_service.py`, BOA reflectance $\rho = \max(0, (\text{DN} - 1000)/10000)$ for `s2:processing_baseline >= 4.0`.)  
- **Simple Explanation:** Healthy crops reflect lots of Near-Infrared (`B08`) and absorb Red (`B04`), making NDVI high; wet leaves reflect NIR and absorb SWIR (`B11`), making NDMI high; concrete/buildings reflect SWIR (`B11`) strongly, making NDBI positive (`>0`).  
- **Follow-up:** *Why does `satellite_engine.py` name `(nir - swir) / (nir + swir)` `calculate_ndwi` when `B11` is SWIR?* (Literature commonly distinguishes Gao's NDWI/NDMI using NIR+SWIR `B08/B11` from McFeeters' water NDWI using Green+NIR `B03/B08`.)

**Q67. Which Sentinel-2 Scene Classification Layer (`SCL`) pixel values does GeoPulse mask out?**  
- **Technical Answer:** `SENTINEL_CLOUD_SCL_CLASSES = (0, 1, 3, 8, 9, 10)` in `raster_processing_service.py`: `0` (No Data), `1` (Saturated/Defective), `3` (Cloud Shadows), `8` (Cloud Medium Probability), `9` (Cloud High Probability), `10` (Thin Cirrus). Clear vegetation/soil classes (`4`, `5`, `6`, `7`, `2`, `11`) pass if DN `> 0`. Scenes with `>30%` masked pixels inside the field polygon (or `<10` valid 10m pixels) are rejected (`50%` threshold in `land_validation_service.py`).  
- **Simple Explanation:** Sentinel-2 includes a pixel-by-pixel cloud map (`SCL`). GeoPulse throws away cloud shadows, medium/thick clouds, cirrus haze, and defective pixels before averaging NDVI—and rejects the image completely if over 30% of the field is covered.  
- **Follow-up:** *Does ISRO ResourceSat-2 LISS-III have an `SCL` cloud mask band in `BhoonidhiRasterService`?* (No! `cloud_mask_applied: False`.)

**Q68. How do Sentinel-2 L2A and ISRO Bhoonidhi LISS-III radiometry differ in GeoPulse?**  
- **Technical Answer:** Sentinel-2 L2A delivers Bottom-of-Atmosphere reflectance (`B04/B08` 10m, `B11` 20m, baseline-4 `-1000` offset) with `SCL` cloud masking. `BhoonidhiRasterService` reads ISRO LISS-III 23.5m 10-bit ZIP bundles (`BAND3` Red, `BAND4` NIR, `BAND5` SWIR) and explicitly labels output `radiometry="DN_RATIO_UNCALIBRATED"` with `cloud_mask_applied=False`, excluding `<=0` fill and `>=1023` saturation without gain/offset TOA conversion.  
- **Simple Explanation:** Sentinel-2 gives clean 10-meter surface reflectance with cloud masks, whereas our ISRO LISS-III processor works on 23.5-meter raw 10-bit Digital Numbers without a cloud mask band and labels itself honestly as uncalibrated DN ratios.  
- **Follow-up:** *What happens if a farmer requests EOS-04 SAR soil moisture in `IsroBhoonidhiAdapter`?* (`status="NOT_IMPLEMENTED"`, `data_type="UNAVAILABLE"`.)

**Q69. Explain the ISRO Bhoonidhi STAC `intersects` bug workaround (`isro_bhoonidhi_adapter.py`).**  
- **Technical Answer:** Sending GeoJSON `intersects` directly to ISRO Bhoonidhi's APISIX `/data/search` gateway triggers empty HTTP responses; `IsroBhoonidhiAdapter` omits `intersects` in the HTTP payload, queries using rectangular `bbox` + `collections`, and runs exact `shapely.geometry.shape(geom).intersects(field_geom)` filtering locally in Python.  
- **Simple Explanation:** Bhoonidhi's search gateway returns blank responses when sent polygon shapes directly, so GeoPulse searches a rectangular box first and filters exact farm polygon intersections locally using Shapely.  
- **Follow-up:** *What strict integrity checks run after downloading an `Online=Y` Bhoonidhi ZIP?* (Size `>= 1,000,000` bytes, `PK` magic bytes, `zipfile.testzip()` CRC verification, required `.tif` bands, SHA-256 hash.)

**Q70. Explain `LandValidationService` thresholds that reject a parcel as `BUILT_UP` vs `MIXED` vs `UNCERTAIN`.**  
- **Technical Answer:** `classify_evidence` rejects:
  - `BUILT_UP` if `major_b_cov >= 25%`, OR `non_agri_osm >= 45%` (`wc_crop < 25%`), OR `wc_built >= 45%` (`wc_crop < 20%`, NDVI `<0.35`), OR `major_b_cov >= 15% & wc_built >= 25%` (`wc_crop < 25%`), OR urban spectral signature (`NDBI > 0 & NDVI < 0.22`) combined with buildings.
  - `UNCERTAIN` if `area_m2 < 100.0` (<1 Sentinel-2 pixel), heavy bare/water (`>=50%`), clouds/missing sources.
  - `MIXED` when substantial farmland coexists with `5–25%` major buildings / `15–45%` WorldCover built-up.
  - `AGRICULTURAL` only when `major_b_cov < 5%`, `non_agri_osm < 20%`, `wc_built < 15%`, plus sufficient cropland/NDVI/agri-OSM evidence.  
- **Simple Explanation:** GeoPulse blocks farms smaller than one 10×10m pixel (`100 m²`), sites covered in buildings (`BUILT_UP`), or half-farm/half-concrete plots (`MIXED`) using OpenStreetMap footprints, ESA 10m WorldCover, and Sentinel-2 NDVI/NDBI.  
- **Follow-up:** *What happens to minor tool sheds `<220 m²` like barns or greenhouses?* (Classified as `minor_farm_structures_count`, separated from `major_building_polys` so farmers aren't penalized for a pump shed!)

**Q71. How does GeoPulse reproject field polygons to UTM without installing `pyproj`?**  
- **Technical Answer:** `raster_processing_service.py` implements WGS84 ellipsoid constants ($a=6{,}378{,}137.0\text{ m}$, $1/f=298.257223563$, $k_0=0.9996$) inside pure-Python Transverse Mercator forward equations `latlon_to_utm(lat, lon, zone)`, selecting UTM zone via `utm_zone_for_lon(centroid_lon)` (`int((lon+180)/6)+1`, e.g. Zone 44N / `EPSG:32644` for Chennai/Tamil Nadu).  
- **Simple Explanation:** Instead of pulling heavy native GIS projections, GeoPulse translates GPS lat/lon to flat UTM meters in pure Python trigonometry so pixel grids and OSM meter areas align accurately.  
- **Follow-up:** *Does GeoPulse account for Southern Hemisphere UTM northings (`+10,000,000 m`)?*

**Q72. What land-suitability features mentioned in older project planning are NOT actually implemented in `LandValidationService`?**  
- **Technical Answer:** Code inspection of `land_validation_service.py` shows there is **no DEM terrain slope check**, **no OSM `natural=water` or `landuse=forest`/`natural=wood` Overpass query**, **no protected-area polygon check**, and **no Copernicus CDSE OAuth call** inside land validation (plus `used_mirror` raises `NameError` at line 298 whenever Overpass succeeds!).  
- **Simple Explanation:** Currently `LandValidationService` checks buildings/landuse in OSM, ESA WorldCover classes (including WorldCover water/tree pixels), and Sentinel-2 NDVI/NDBI—not terrain slope or protected forest GIS layers.  
- **Follow-up:** *Why didn't `_fetch_osm_evidence`'s `NameError` crash the entire `/validate-land` API call during QA?* (Wait — `try/except Exception` upstream catches OSM failure gracefully and falls back to WorldCover + Sentinel-2; let's check!)

---

### Category J — Agricultural Science (Q73–Q80)

**Q73. Walk through FAO-56 $\text{ET}_c$, $\text{TAW}$, $\text{RAW}$, and $D_r$ in `IrrigationEngine` with units.**  
- **Technical Answer:** From FAO-56 (`irrigation_engine.py`): Crop evapotranspiration $\text{ET}_c = K_c \cdot \text{ET}_0$ (`mm/day`); Total Available Water $\text{TAW} = \text{AWC}\;(\text{mm/m}) \cdot Z_r\;(\text{m})$ (`mm`); dynamic depletion factor $p_{\text{adj}} = \text{clamp}(p + 0.04(5 - \text{ET}_c), 0.10, 0.80)$; Readily Available Water $\text{RAW} = p_{\text{adj}} \cdot \text{TAW}$ (`mm`); Root-Zone Depletion $D_r = \text{TAW}(1 - \theta_{\%}/100)$ (`mm`). Only when $D_r > \text{RAW}$ and rain doesn't cover deficit does GeoPulse recommend irrigation.  
- **Simple Explanation:** Think of soil like a sponge (`TAW` = total water it holds, `RAW` = easy water before plants get thirsty). Every day plants drink `ETc` mm; once missing water `Dr` goes past `RAW`, GeoPulse tells the farmer exact millimeters and litres to apply.  
- **Follow-up:** *Why does `p_adj` decrease on hotter, high-$\text{ET}_c$ days?* (When atmospheric demand exceeds 5 mm/day, crops stress earlier before full depletion `p` is reached.)

**Q74. How does `IrrigationEngine` calculate Effective Rainfall (`NRCS CN=80`) and gross water volume?**  
- **Technical Answer:** First computes expected 48h rain $E[P] = P_{48\text{h}} \cdot (\text{PoP}/100)$, applies USDA NRCS CN=80 initial abstraction ($I_a = 3.2\text{ mm}$) & 80% infiltration efficiency ($P_{\text{eff}} = \min(D_r, \max(0, E[P] - 3.2) \times 0.80)$), yields $I_{\text{net}} = \max(0, D_r - P_{\text{eff}})$, divides by application efficiency $\eta$ (`drip=0.90`, `sprinkler=0.75`, `flood=0.55`) to get $I_{\text{gross}}$, and converts $V_{\text{L}} = \text{depth}_{\text{mm}} \cdot \text{area}_{\text{ha}} \cdot 10{,}000$.  
- **Simple Explanation:** Rain below 3.2 mm barely wets leaves/dust and evaporates, and heavy rain partly runs off; GeoPulse discounts forecast rain by probability and runoff, then divides needed water by drip/flood efficiency so the pump runs the right time.  
- **Follow-up:** *What happens if gross depth `I_gross` is 65 mm on a drip field (`max_single_cycle_mm = 30 mm`)?* (Split into 3 cycles ~24h apart to avoid deep percolation/runoff.)

**Q75. How does GeoPulse treat lowland bunded Paddy rice differently from upland crops (`UnifiedIntelligenceService.resolve_irrigation`)?**  
- **Technical Answer:** `IrrigationEngine` sets Paddy $p = 0.20$ (`flood` efficiency `0.55`), while `UnifiedIntelligenceService.resolve_irrigation` adds lowland bunded standing-water rules (`is_paddy_crop = True`), guiding farmers using standing-water depth observations (`cm`), Alternate Wetting and Drying (AWD) / thin standing water checks instead of blindly applying upland drip-style moisture deficits.  
- **Simple Explanation:** Unlike corn or cotton, paddy grows in flooded bunds; GeoPulse checks whether standing water is present rather than using upland dryland drip rules alone.  
- **Follow-up:** *Which hardcoded constant weakens `AgriculturalDecisionEngine` compared to `/api/v1/fields/{id}/irrigation`?* (`AgriculturalDecisionEngine` passes fixed `et0=4.8 mm/day` instead of Open-Meteo `et0_fao_evapotranspiration`.)

**Q76. Explain why Stull (2011) Wet-Bulb Depression ($\Delta T$) matters for foliar spraying.**  
- **Technical Answer:** `AgriculturalPredictionEngine.compute_psychrometrics` computes saturation vapor pressure $e_s(T)$, Vapor Pressure Deficit ($\text{VPD}$), Stull wet-bulb temperature $T_w$, and depression $\Delta T = T - T_w$. In `evaluate_spraying_suitability`, $\Delta T > 10.0^\circ\text{C}$ marks spraying **unsafe** (rapid droplet evaporation wastes pesticides before leaf absorption), $2.0 \le \Delta T \le 8.0^\circ\text{C}$ is `OPTIMAL`, and $\Delta T < 2.0^\circ\text{C}$ warns of high humidity/dew runoff.  
- **Simple Explanation:** $\Delta T$ measures how fast spray droplets evaporate in the air. If the air is too hot and dry ($\Delta T > 10^\circ\text{C}$), spray mist dries in mid-air before hitting the leaves!  
- **Follow-up:** *Why does `evaluate_spray_safety` also warn when wind speed is TOO LOW (`< 3.0 km/h`)?* (Calm dead air often traps fine droplets in a temperature inversion layer that drifts uncontrollably away later.)

**Q77. How does `fertilizer_calculator.py` adjust NPK recommendations for crop vigor and Soil Health Cards?**  
- **Technical Answer:** Starts from ICAR/TNAU per-acre bags (`Urea`, `DAP`, `MOP`), multiplies **only Urea** by satellite vigor (`0.90×` Optimal, `1.00×` Moderate, `1.15×` Low/Stressed), then in `UnifiedIntelligenceService.resolve_fertilizer`, applies ICAR STCR Soil Health Card multipliers (`<280 / >=450` kg/ha N -> `1.15× / 0.75×` Urea; `<11 / >=22` P -> `DAP`; `<120 / >=280` K -> `MOP`), reports elemental N-P-K (`46%` N in Urea, `18%` N & `46%` $P_2O_5$ in DAP, `60%` $K_2O$ in MOP), and uses 4 splits on sandy soil vs 3 splits on loam/clay.  
- **Simple Explanation:** It starts with standard TNAU/ICAR fertilizer bags per acre, adjusts Urea up if leaves look pale on satellite (or down if a Soil Health Card shows plenty of nitrogen), and schedules extra smaller splits on sandy soils so nutrients don't wash away.  
- **Follow-up:** *Which parameter in `calculate_fertilizer_dosage`'s function signature is accepted but unused?* (`soil_dryness`.)

**Q78. How did GeoPulse fix the Banana sowing recommendation bug (`DEF-007`)?**  
- **Technical Answer:** Banana is vegetatively propagated via tissue-culture plantlets/suckers (`~1,300 suckers/acre`, `180×180 cm` spacing), not sown by weight in grain bags. `SeedSowingEngine.VARIETY_DATABASE` stores Banana `Grand Naine (G9)` with `seed_rate_kg_per_ha = 0.0` and zero 25kg bag fabrication (`0 bags`), and unrecognized crops return `0.0 kg` with a safe KVK consultation notice rather than substituting corn/wheat defaults.  
- **Simple Explanation:** Earlier, asking seed kg for Banana or unknown crops risked returning grain weights/bags—now Banana honestly says `0 kg / ~1,300 suckers per acre`, and unknown crops tell farmers to check with KVK instead of guessing.  
- **Follow-up:** *What happens if a farmer registers `"Millet"` or `"Turmeric"` in `SeedSowingEngine` today?* (Safe `0.0 kg` / KVK consultation state.)

**Q79. What limitation exists in `predict_crop_growth_and_stage` Growing Degree Days (GDD)?**  
- **Technical Answer:** In `agricultural_prediction_engine.py`, `accumulated_gdd = das * max(0.0, current_temp_c - base_temp)` multiplies Days After Sowing (`das`) by *today's* air temperature delta rather than integrating daily historical `(Tmax + Tmin)/2 - Tbase` from `OpenMeteoAdapter.get_historical`, and uses a generic `max(0, 120 - das)` maturity horizon.  
- **Simple Explanation:** True GDD adds up heat every day since planting; our prototype estimates cumulative GDD by multiplying crop age in days by today's temperature, which shifts if today is unusually hot or cool.  
- **Follow-up:** *How could Open-Meteo's already-integrated `get_historical` ERA5 archive fix this completely?*

**Q80. Why does `GET /api/v1/budget/summary` report `$820 * acres` (`expected_revenue`), and what is real vs placeholder?**  
- **Technical Answer:** Actual logged expenses in `FarmExpenseModel` (`POST /api/v1/budget/expenses`) are persisted and summed accurately per category (`expenses_by_category`), whereas `expected_revenue` in `backend/main.py` still uses a hardcoded `round(total_acres * 820.0, 2)` multiplier unrelated to crop type, yield estimate, or `MandiPriceModel`.  
- **Simple Explanation:** Expense tracking (`total_expenses`) comes from real farmer entries in PostgreSQL, but expected revenue (`820 × acres`) is an unresolved placeholder constant that shouldn't be mistaken for a mandi yield forecast.  
- **Follow-up:** *How would you wire real `expected_revenue` using existing GeoPulse services?* (Combine `UnifiedIntelligenceService.resolve_yield` tonnes/ha $\times$ hectares $\times$ `resolve_market` INR/quintal.)

---

### Category K — AI / ML Honesty (Q81–Q88)

**Q81. Does GeoPulse contain any trained Machine Learning model or Generative LLM? Explain with code proof.**  
- **Technical Answer:** **No.** Verified across `backend/requirements.txt` (16 packages) and repo-wide searches: zero imports of `scikit-learn`, `RandomForest`, `xgboost`, `torch`, `tensorflow`, `keras`, `openai`, `anthropic`, or `google.generativeai` exist. `AgriculturalPredictionEngine` implements FAO-56/Stull/2-point NDVI physics & rules, and `UnifiedIntelligenceService._synthesize_ai_response` implements deterministic keyword/template synthesis.  
- **Simple Explanation:** GeoPulse uses transparent, scientifically verified physics formulas and domain rules—no black-box neural nets or ChatGPT APIs that could hallucinate wrong pesticide doses to farmers.  
- **Follow-up:** *Why does `UnifiedIntelligenceService` still label some JSON items `AI_INFERRED`?* (`InformationType.AI_INFERRED` is used for multi-signal spectral/heuristic inferences like mapping NDMI linearly to soil moisture `[15, 90]%` or keyword-composed advisory briefs.)

**Q82. Why is avoiding an unconstrained Generative LLM actually safer in smallholder agriculture?**  
- **Technical Answer:** Hallucinated chemical concentrations, invented pesticide active ingredients, or fabricated NDVI metrics can burn crops, poison applicators, or waste scarce cash. Deterministic ICAR/TNAU tables + FAO-56 physics guarantees reproducible, auditable recommendations accompanied by exact `assumptions[]` and `sources_used[]` citations.  
- **Simple Explanation:** If an AI chatbot hallucinates a double chemical dose, a farmer loses their crop. Rule-based agronomy guarantees repeatable, safe, textbook-backed answers every time.  
- **Follow-up:** *Where could supervised ML legitimately add value in GeoPulse later without endangering chemical doses?* (e.g., regional yield forecasting trained on labeled harvest `yield_record` observations or automated cloud-shadow / crop-type segmentation on Sentinel-2 imagery.)

**Q83. How does `UnifiedIntelligenceService._synthesize_ai_response` answer free-text questions on `POST /agronomist-ask`?**  
- **Technical Answer:** Lowercases the query, checks an off-topic scope guard (rejects unrelated queries politely), matches English and Tamil keywords/substrings across 10+ intents (`rain`/`drainage`, `water`/`irrigation`, `organic`, `pest`/`yellow`, `spray`, `seed`/`sow`, `weather`, `fertilizer`, `market`, `yield`), and formats bilingual advice strings injected directly from the field's live `resolve_*` payloads.  
- **Simple Explanation:** The "Ask Agronomist" engine looks for keywords in English or Tamil (like "water", "spray", "yellow", "மழை", "நீர்"), picks the matching advice branch, and fills it with live numbers from that specific field.  
- **Follow-up:** *What happens if a farmer asks an agricultural question phrased with unfamiliar regional slang not in the keyword list?* (It returns the balanced multi-domain summary brief instead.)

**Q84. Explain Tier 4 of `resolve_soil_moisture`: how is Sentinel-2 NDMI converted to a percentage?**  
- **Technical Answer:** When neither `soil_sensor` (`<=3d`), `soil_moisture`/`rainfall` observation (`<=7d`), Open-Meteo `rootzone` AWC scaling, nor `SoilMoistureModel` is available, `resolve_soil_moisture` takes non-sample `SatelliteRecordModel.ndwi_value` (NDMI) and computes `clamp(((ndmi + 0.3) / 0.8) * 100.0, 15.0, 90.0)`, tagged `AI_INFERRED`, confidence `LOW` (`0.40`), warning farmers that canopy water index is only a proxy for root-zone soil moisture.  
- **Simple Explanation:** Because optical satellites see leaf canopy wetness (NDMI) rather than underground roots directly, GeoPulse scales NDMI (`-0.3..+0.5`) to `15..90%` only as a low-confidence (`0.40`) fallback and tells the farmer to touch-check the soil.  
- **Follow-up:** *Why can't optical Sentinel-2 measure soil moisture directly under a dense crop canopy?* (Optical/SWIR wavelengths reflect off top leaves and cannot penetrate dense biomass like L/C-band microwave SAR.)

**Q85. How does `AgriculturalPredictionEngine.analyze_vegetation_trend` work mathematically?**  
- **Technical Answer:** Fetches non-sample `SatelliteRecordModel` records (`>=2` guard) sorted chronologically, computes two-point difference $\Delta\text{NDVI} = \text{NDVI}_n - \text{NDVI}_{n-1}$ over `delta_days` (`max(1, ...)`), weekly velocity $(\Delta\text{NDVI}/\Delta t)\times 7$, classifies `IMPROVING` (`>=0.05` or `>=0.02/wk`), `DECLINING` (`<=-0.05` or `<=-0.02/wk`), or `STABLE`, and returns `INSUFFICIENT_DATA` if `<2` real scenes exist.  
- **Simple Explanation:** Instead of training an LSTM, it simply compares the two most recent real cloud-free satellite dates (`delta NDVI / weeks`)—and refuses to guess a trend if fewer than two real scans exist.  
- **Follow-up:** *What happens if two scenes have large phenological noise or a 40-day monsoon gap?* (Two-point finite difference can exaggerate weekly velocity over short noisy gaps; multi-point Savitzky-Golay/linear regression would be more robust.)

**Q86. How does `UnifiedIntelligenceService.resolve_yield` estimate yield?**  
- **Technical Answer:** Looks up baseline crop tonnes/ha in `_YIELD_BENCHMARKS_TONNES_PER_HA`, multiplies by a deterministic NDVI step multiplier (`1.05` if `>=0.65`, `0.95` if `>=0.40`, `0.78` if `<0.40`) OR calibrates against a logged `yield_record` farmer observation (`0.88×`–`1.10×`), capping `confidence_score <= 0.78` and marking output `MODEL_ESTIMATED` / `HISTORICAL` (never claiming guaranteed harvest tonnage).  
- **Simple Explanation:** Yield starts from standard crop averages per hectare and nudges slightly up or down based on greenness (NDVI) or last season's harvest log, always capping confidence at `0.78`.  
- **Follow-up:** *Why does `resolve_yield` avoid projecting net profit using `resolve_yield` alone?* (Market price swings, storage/post-harvest losses, and input costs remain farmer-variable.)

**Q87. What happens when `UnifiedIntelligenceService.resolve_weather` loses both Open-Meteo network access and cache?**  
- **Technical Answer:** Checks farmer `"weather"` observations `<=2d` (`0.68`) -> recent `WeatherModel` DB row `<=48h` (`0.48`) -> static `_REGIONAL_CLIMATOLOGY_BY_MONTH` (12-month South India/Tamil Nadu temperature/RH/rain table) optionally enriched with `NasaPowerAdapter` solar radiation (`0.45` with NASA, `0.30` pure table).  
- **Simple Explanation:** If live weather and cache both fail, it uses farmer check-ins first, then database history, and finally a seasonal South India monthly climate table labeled low-confidence.  
- **Follow-up:** *What geographic assumption limits `_REGIONAL_CLIMATOLOGY_BY_MONTH` if a field is registered outside South India?*

**Q88. How is `confidence_score` prevented from showing false 100% certainty across `UnifiedIntelligenceService`?**  
- **Technical Answer:** Direct sensor measurements cap at `0.92`, user check-ins `0.78`, Open-Meteo `0.88` (rootzone soil NWP `0.75`), yield `0.78`, historical DB `0.48–0.58`, NDMI moisture proxy `0.40`, and uncalibrated static fallbacks `0.28–0.35`, surfaced visually in Android/Web UI via confidence badges and `minimum_info_needed[]` prompts.  
- **Simple Explanation:** Even the best live API or soil probe isn't 100% certain, so scores cap cleanly by source quality (`0.92` down to `0.28`) alongside prompts telling the farmer how to improve accuracy.  
- **Follow-up:** *Where does `NotificationEventModel.confidence` truncate strings to 32 chars?*

---

### Category L — Security (Q89–Q96)

**Q89. Explain GeoPulse's password hashing scheme (`backend/services/auth_service.py`).**  
- **Technical Answer:** Uses stdlib **`hashlib.pbkdf2_hmac("sha256", ...)`** (PBKDF2-HMAC-SHA256) with a `16`-byte `os.urandom(16)` salt and **`600,000` iterations**, stored as `pbkdf2:sha256:600000$<salt_hex>$<hash_hex>`, compared via constant-time `hmac.compare_digest`. Legacy 100,000-iteration hashes still verify and transparently rehash to 600,000 iterations upon login (`main.py:261-263`). *(Note: `bcrypt` is NOT used.)*  
- **Simple Explanation:** Instead of fast plain SHA-256, passwords run through PBKDF2-SHA256 600,000 times with a unique random salt per user—and older 100k accounts upgrade automatically when they log in.  
- **Follow-up:** *Why compare password hashes using `hmac.compare_digest` instead of `==`?* (Prevents timing side-channel attacks.)

**Q90. How does `tv` (`token_version`) achieve instant JWT revocation on password reset without a Redis token blacklist?**  
- **Technical Answer:** Every JWT carries `"tv": int(user.token_version)` signed under HMAC-SHA256. `_resolve_active_user_from_payload` verifies `int(payload_tv) == int(user.token_version)`. `POST /api/v1/auth/reset-password` increments `user.token_version += 1` inside PostgreSQL, immediately invalidating every existing token issued prior to reset across all devices.  
- **Simple Explanation:** Each user has a counter (`token_version`) stamped inside every login token. Resetting a password bumps that counter in the database, instantly invalidating all old tokens everywhere.  
- **Follow-up:** *Does clicking "Logout" currently bump `token_version`?* (No — `logout` returns `STATUTORY_EXPIRATION_ONLY`, leaving stolen JWTs valid until 7-day `exp` unless password is reset.)

**Q91. What protections stop timing attacks and token theft during `forgot-password` / `reset-password`?**  
- **Technical Answer:** `/auth/forgot-password` enforces a minimum `>=30 ms` response floor (masking email-exists vs not-found DB timing), generates `secrets.token_urlsafe(32)`, stores only its **SHA-256 hex digest** (`token_hash`) with a 30-min TTL (`PASSWORD_RESET_TOKEN_TTL_SECONDS = 1800`), invalidates prior pending tokens, and uses an atomic `UPDATE ... WHERE used_at IS NULL` in `/reset-password` to stop replay races. Rate-limited `5/60s` per IP.  
- **Simple Explanation:** Even if someone steals the database, they only see one-way SHA-256 hashes of reset tokens (never the raw links), tokens expire in 30 minutes, work once atomically, and responses take a consistent `>=30 ms` so attackers can't probe registered emails.  
- **Follow-up:** *What does `/auth/forgot-password` return when SMTP credentials are not configured in `.env`?* (`status: "DELIVERY_UNAVAILABLE"` transparently.)

**Q92. How does GeoPulse prevent IDOR (Insecure Direct Object References) on fields, observations, and notifications?**  
- **Technical Answer:** Endpoints inject `get_current_user_strict` (never trusting client-supplied `user_id`), look up resources via `get_field_with_ownership(field_id, user, db)` (`main.py:442-449`), return `404` if missing or `403 Forbidden` if `field.user_id != user.id`, and scope notifications (`/notifications`, `/notifications/{id}`, `/read`) strictly by `NotificationEventModel.user_id == user.id`.  
- **Simple Explanation:** Even if a hacker changes `/fields/5` to `/fields/6` in an API request, the backend checks `field.user_id == logged_in_user.id` and returns `403 Forbidden` if another farmer owns plot 6.  
- **Follow-up:** *Which two public adapter endpoints in `main.py` accidentally read `FieldModel.first()` when coordinates are omitted?* (`/api/v1/adapters/isro` line 1790 and `/api/v1/adapters/nasa-power` line 1810!)

**Q93. How are `INTERNAL_API_TOKEN` and `ADMIN_API_TOKEN` verified?**  
- **Technical Answer:** `require_admin_or_internal(request)` (`main.py:129-150`) protects `/notifications/scheduler/status`, `/scheduler/trigger`, and `/satellite/bhoonidhi/auth-test`. It inspects `X-Internal-Token` and `X-Admin-Token` via constant-time `hmac.compare_digest` and fails closed (`403`) if neither env var is configured—never permitting unauthenticated triggers.  
- **Simple Explanation:** Admin endpoints stay locked (`403`) unless secret internal/admin header tokens are set in server env vars and match cleanly.  
- **Follow-up:** *Why shouldn't normal logged-in farmer JWTs be allowed to trigger global scheduler runs?* (A single user could spam FCM dispatches for all farmers.)

**Q94. Explain Android's `network_security_config.xml` difference between `main` and `debug`.**  
- **Technical Answer:** `app/src/main/res/xml/network_security_config.xml` sets `<base-config cleartextTrafficPermitted="false">` (HTTPS mandatory across all domains in release APKs). `app/src/debug/res/xml/network_security_config.xml` overrides only `10.0.2.2`, `127.0.0.1`, and `localhost` for local dev/adb-reverse testing. Additionally, `ApiClient.setAndPersistBaseUrl` rejects `http://` URLs on non-debug builds.  
- **Simple Explanation:** The release APK forbids unencrypted HTTP anywhere, while debug builds allow HTTP solely for localhost/emulator loopback testing (`127.0.0.1`, `10.0.2.2`).  
- **Follow-up:** *Why did the hardcoded `172.23.176.200` debug button in `Screen29Activity` fail?* (`172.23.176.200` isn't listed in `debug/res/xml/network_security_config.xml`!)

**Q95. Identify three client-side mobile/web security weaknesses verified in the current codebase.**  
- **Technical Answer:** (1) Android `UserSession.kt` and `MapConfig.kt` store JWTs & optional map API keys in plain `SharedPreferences` instead of `EncryptedSharedPreferences`; Web stores JWT in `localStorage` (accessible to XSS). (2) `ApiClient.kt` enables `HttpLoggingInterceptor.Level.BASIC` unconditionally even in release builds, and `build.gradle.kts` disables R8 (`optimization { enable = false }`). (3) Background hybrid FCM `notification=` payloads bypass `onMessageReceived()`, so offline Android logout leaves background tray pushes unprotected until network unregister occurs.  
- **Simple Explanation:** Tokens sit in standard `SharedPreferences`/`localStorage`, release APK optimization/R8 is off, and background FCM notifications can appear while logged out if the user signed out offline.  
- **Follow-up:** *Why is Android `allowBackup="false"` still important alongside `EncryptedSharedPreferences`?* (Stops unencrypted `adb backup` extraction of app files.)

**Q96. How does `GeoPulse` prevent weak `SECRET_KEY` values from reaching production?**  
- **Technical Answer:** `auth_service.py:validate_secret_configuration` (invoked in `main.py:startup_event`) raises `RuntimeError` if `SECRET_KEY` is missing, `<16` chars, matches known `_INSECURE_SECRET_DEFAULTS`, or contains placeholder strings (`change_in_production`, `your_secret`, etc.)—and verifies `ALGORITHM == "HS256"` fail-fast.  
- **Simple Explanation:** The server refuses to start if someone leaves `SECRET_KEY` blank or uses a textbook placeholder password, protecting JWT signing keys from easy forgery.  
- **Follow-up:** *What happens if you restart an existing server with a rotated `SECRET_KEY`?* (All existing users' JWTs immediately fail signature check -> `401`.)

---

### Category M — Testing & Deployment (Q97–Q104)

**Q97. What exact tests does GitHub Actions run (`android.yml`, `backend.yml`, `web/ci.yml`), and what is skipped?**  
- **Technical Answer:** `android.yml` executes `./gradlew testDebugUnitTest lintDebug` (with `lint.abortOnError=false` weakening lint failure enforcement). `backend.yml` runs `compileall` + **14 of 25** `test_*.py` files against **SQLite**—**omitting 11 files** including `test_phase1_security_remediation.py` and `test_qa_acceptance_regressions.py`. `web/.github/workflows/ci.yml` runs `tsc`, `npm test` (`18` mocked Vitest cases), and `vite build`.  
- **Simple Explanation:** CI automatically checks Android unit tests, Web Vitest + build, and 14 Python backend tests on SQLite—leaving out 11 backend test files, PostgreSQL container checks, and Compose UI instrumented tests.  
- **Follow-up:** *Why couldn't `backend.yml` verify PostgreSQL `pg_try_advisory_lock` or Alembic migrations?* (No Postgres service container in `backend.yml`.)

**Q98. How are Android release APKs built and signed in CI (`.github/workflows/release-publish.yml`)?**  
- **Technical Answer:** Triggered by `vX.Y.Z*` tags (verified as `main` branch ancestors) or `workflow_dispatch`, runs `testDebugUnitTest`, fails if `KEYSTORE_BASE64`/`KEYSTORE_PASSWORD`/`KEY_ALIAS`/`KEY_PASSWORD` secrets are missing (`app/build.gradle.kts:47-50` also refuses release tasks without credentials), builds `assembleRelease`, verifies `>5 MB` & `apksigner`, shreds keystore, generates `.sha256`, and publishes GitHub Release.  
- **Simple Explanation:** Pushing a version tag runs tests, decodes our secret release keystore, compiles and verifies the signed APK + SHA-256 hash, shreds the temporary keystore, and attaches the APK to GitHub Releases.  
- **Follow-up:** *What is the exact SHA-256 of frozen `v1.0.0-rc1` `app-release.apk` preserved locally?* (`0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`.)

**Q99. Explain the difference between what was verified on `emulator-5554` vs physical phones.**  
- **Technical Answer:** Comprehensive QA (`docs/qa/QA_MASTER_REPORT.md`, `QA_DEVICE_AND_BROWSER_MATRIX.md`, `GOOGLE_CLOUD_FCM_AUDIT.md`) verified cold launch (`1571 ms`), onboarding, auth, permission grants/denials, 4-tab layout fixes, Esri tile zoom `16.5`, live `POST /validate-land`, offline banner, Tamil screens, and live FCM HTTP v1 delivery on **Android Emulator `Pixel_10_Pro` (`emulator-5554`, `adb reverse tcp:8000`)** alongside **9 Chromium viewports**. Physical phone hardware (`None connected`), field GPS walk-testing, Safari/Firefox, and physical background GMS push remain explicitly **`NOT TESTED` / `BLOCKED`**.  
- **Simple Explanation:** Nearly everything was verified on the Pixel 10 Pro Android emulator and desktop/mobile Chromium—we still have not tested real outdoor farm GPS boundaries or locked-screen push delivery on physical hardware phones.  
- **Follow-up:** *Why should you state "emulator-verified, physical hardware pending" upfront during evaluation?* (Academic/engineering integrity — evaluators test honesty!)

**Q100. What is GeoPulse's honest production deployment status today?**  
- **Technical Answer:** **Local development / pre-cloud staging.** `NotificationSchedulerService.get_status()` returns `deployment_status: "LOCAL_DEVELOPMENT_STANDALONE"`, `cloud_deployment_status: "PENDING_PRODUCTION_INFRASTRUCTURE"`, `cloud_scheduler_operational: False`. Local dev runs FastAPI (`127.0.0.1:8000`), PostgreSQL 18 (`geopulse_db`), and Firebase project `com-geopulse-app-1b5ef`, while public HTTPS (`api.geopulse.app`), cloud Postgres SSL, cloud scheduler, and SMTP are not yet provisioned.  
- **Simple Explanation:** All services work end-to-end on local machine + PostgreSQL 18 + live Firebase FCM, but public cloud hosting (`api.geopulse.app`) and SMTP email servers are not deployed yet.  
- **Follow-up:** *What happens if you install the current `release` APK (`DEFAULT_PRODUCTION_URL = https://api.geopulse.app/`) right now?* (Network calls fail unless pointed to a deployed server or `https` endpoint, because release builds forbid cleartext HTTP.)

**Q101. Why does `app/src/androidTest/` only contain `ExampleInstrumentedTest.kt`?**  
- **Technical Answer:** All 7 automated Android test suites live in JVM `app/src/test/` (37 pure-Kotlin JUnit unit tests covering localization, `DraggableBottomDock`, `GeospatialMath`, security scoping, and `SecondaryScreenHelper`), whereas `androidTest` still holds only the template `useAppContext()` check (`ExampleInstrumentedTest.kt`)—end-to-end Android UI verification relied on manual/ADB UIAutomator walkthroughs on `emulator-5554`.  
- **Simple Explanation:** Our 37 Android unit tests run fast on JVM without an emulator, while Compose UI instrumented tests inside `androidTest/` haven't been written yet (UI was tested directly via emulator screenshots/ADB scripts).  
- **Follow-up:** *Which Compose flows would benefit first from Jetpack Compose `createAndroidComposeRule` tests?* (Login/onboarding, `FullGisMapTab` vertex drawing, and `GeoNotificationDialog` isolation.)

**Q102. Why did `test_intelligence_endpoints_live.py` fail if run on an empty DB?**  
- **Technical Answer:** Line 30 of `backend/test_intelligence_endpoints_live.py` instantiates `UserModel(password_hash="fakehash")`, whereas the SQLAlchemy column in `models.py:13` is named **`hashed_password`** (only triggered when `users` table has `0` rows).  
- **Simple Explanation:** A helper test script used an outdated keyword argument (`password_hash` instead of `hashed_password`) when seeding a fallback user on an empty DB.  
- **Follow-up:** *Which workflow avoids running stale ad-hoc live test files?* (`backend.yml` isolates CI to offline unit tests, though adding `test_phase1_security_remediation.py` and `test_qa_acceptance_regressions.py` is strongly needed.)

**Q103. Why must we split the current uncommitted working tree before committing or pushing to GitHub?**  
- **Technical Answer:** Branch `fix/android-map-data-layout-bugs` currently holds **31 modified files + 35 untracked files** mixing FCM fixes, Phase 1 auth/password-reset security fixes, Android map/UI/layout & agronomy bugfixes, and QA/evaluation markdown reports—while still lacking test DB isolation (`test_fcm_notifications.py` writes to `geopulse_db`) and Alembic migrations (`confidence`, `token_version`, `password_reset_tokens`). Separating commits keeps review clean, preserves `v1.0.0-rc1`, and prevents Postgres test contamination.  
- **Simple Explanation:** Several completed fix tasks are sitting uncommitted together in one branch; before committing, we should isolate test databases, add the missing Alembic migration, and group commits cleanly by feature.  
- **Follow-up:** *What happens if someone commits `web/` inside `GeoPulse` instead of `GeoPulse-Web`?* (Duplicates frontend source across two repos—blocked by `.gitignore:110`.)

**Q104. How do `GeoPulse` and `GeoPulse-Web` configure CORS and reverse proxying for local vs Nginx deployments?**  
- **Technical Answer:** During Vite dev, `web/vite.config.ts` proxies `/api` and `/health` to `http://127.0.0.1:8000` (same-origin requests to `localhost:5173`, avoiding CORS issues even if `VITE_API_BASE_URL=""`). In containerized/production static hosting, `web/nginx.conf` proxies `/api/` to backend while setting security headers, or cross-origin deployments configure `CORS_ALLOWED_ORIGINS` in `backend/.env`.  
- **Simple Explanation:** In development, Vite forwards `/api` calls cleanly to FastAPI on port 8000; in production, Nginx serves the React build and proxies `/api/` to Python while CORS restricts browser origins.  
- **Follow-up:** *Why does `nginx.conf` need `try_files $uri /index.html` for React Router routes like `/irrigation`?* (So hard browser refreshes on deep SPA routes load `index.html` instead of HTTP `404`.)

---

## 13. Important Evaluation Panel Questions

### 1. "Explain your project architecture."
GeoPulse is a **three-tier, multi-client precision agriculture platform** backed by a single **FastAPI** (`backend/main.py`, 80 routes) and **PostgreSQL 18 / SQLite** core:
- **Clients:** A native **Android app** (Kotlin `2.2.10`, Jetpack Compose, MapLibre Native `11.11.0`, Retrofit `2.11.0`, Firebase Messaging `33.12`) and a separate **React Web app** (`web/` / `GeoPulse-Web`, React `19`, TypeScript `5.7`, Vite `6`, TanStack Query, MapLibre GL `5`, Recharts). Both share `/api/v1/*` JSON/JWT contracts and EN/TA language preferences.
- **API & Security Layer:** Stateless HS256 JWTs carrying `token_version` (`tv`), PBKDF2-HMAC-SHA256 (`600,000` iterations), SHA-256 atomic reset tokens, strict `get_field_with_ownership` anti-IDOR guards, sliding-window rate limits, and non-wildcard CORS.
- **Domain & Data Engines:** Split cleanly between external HTTP `adapters/` (Open-Meteo, NASA POWER, Copernicus/Planetary Computer, ISRO Bhoonidhi, AGMARKNET) and deterministic domain `services/` (`GeospatialEngine`, `LandValidationService`, `RasterProcessingService`, `BhoonidhiRasterService`, `IrrigationEngine`, `fertilizer_calculator.py`, `SeedSowingEngine`, `AgriculturalDecisionEngine`, `UnifiedIntelligenceService`).
- **Async Alerts:** An `asyncio` `NotificationSchedulerService` runs daily (06:00–06:04 IST) guarded by PostgreSQL advisory lock `pg_try_advisory_lock(88291044)`, evaluating 7 agronomic rules and dispatching category/channel-mapped FCM HTTP v1 pushes via Firebase Admin SDK (`com-geopulse-app-1b5ef`).

### 2. "Why did you choose these technologies?"
- **FastAPI + Pydantic:** Automatic OpenAPI docs, typed request/response contracts shared smoothly with Retrofit/TypeScript, async/sync concurrency (`ThreadPoolExecutor` + `httpx`), and quick integration with Python scientific libraries (`shapely`, `numpy`, `tifffile`).
- **PostgreSQL 18 + SQLAlchemy 2 + Alembic (+ SQLite in CI):** Strong ACID integrity, `CASCADE`/`SET NULL` audit trails, and PostgreSQL advisory locks (`pg_try_advisory_lock`) without forcing PostGIS native dependencies onto developer laptops or CI runners.
- **MapLibre Native & MapLibre GL JS:** Open-source vector/raster map SDKs free of per-seat Google Maps billing, easily displaying Esri World Imagery, Hybrid boundaries, and OpenStreetMap layers while enforcing `setMaxZoomPreference(16.5)` and clean GeoJSON/WKT drawing.
- **Jetpack Compose & React 19 + TanStack Query:** Compose gives native Android performance, `HorizontalPager` gesture control, and reactive bilingual state (`GeoLanguageManager`), while TanStack Query gives `GeoPulse-Web` automatic caching, refetching, and 401 session cleanup.
- **`tifffile` + `zlib` + custom UTM math instead of GDAL/rasterio:** Avoids heavy C++ binary build failures across Windows and CI environments while still fetching tiny byte-range COG windows over HTTP.

### 3. "What is the actual role of AI?"
We should be completely candid: **GeoPulse does not use black-box machine learning models (`scikit-learn`, PyTorch, TensorFlow) or Generative LLMs (OpenAI/Gemini).**  
Every calculation in `IrrigationEngine`, `fertilizer_calculator.py`, `weather_engine.py`, `AgriculturalPredictionEngine`, and `UnifiedIntelligenceService` uses **deterministic agricultural physics** (FAO-56 water balance, USDA NRCS CN=80 effective rain, Stull 2011 wet-bulb psychrometrics, ICAR STCR nutrient multipliers, 2-point Sentinel-2 NDVI finite differences), **multi-tier heuristic inference** (e.g., mapping Sentinel-2 NDMI linearly to moisture `[15, 90]%` tagged `AI_INFERRED` at `0.40` confidence), and a **bilingual English/Tamil keyword-driven template synthesizer** (`_synthesize_ai_response`) for `POST /agronomist-ask`. This guarantees repeatable, auditable farm safety with zero hallucinated chemical dosages.

### 4. "What happens when external APIs fail?"
GeoPulse degrades gracefully using explicit provenance tiers rather than silently inventing readings:
- **Open-Meteo down (`open_meteo_adapter.py`):** Serves cached forecast marked `is_stale=True` (`>24h`), then falls back in `UnifiedIntelligenceService.resolve_weather` to recent farmer weather check-ins (`<=2d`), `WeatherModel` DB cache (`<=48h`), or a monthly South India climatology table tagged low-confidence (`0.30–0.45`).
- **Satellite / COG unavailable (`multi_source_satellite_service.py`, `copernicus_adapter.py`, `isro_bhoonidhi_adapter.py`):** Returns cached verified rasters (`<=30d`, `MEASURED`) if matching the field, else `METADATA_ONLY` (`index = None`) or `UNAVAILABLE`—never synthetic greenness numbers.
- **Land Validation down (`land_validation_service.py`):** Races 4 Overpass mirrors + runs WorldCover & Sentinel-2 in parallel (`ThreadPoolExecutor`); if all 3 fail, blocks registration (`UNAVAILABLE`) instead of blindly accepting unverified coordinates.
- **AGMARKNET / SMTP / FCM unconfigured:** `AgmarknetAdapter` returns `[]` cleanly (falling back to farmer observations -> DB `MandiPriceModel` -> comparable static bands); `/auth/forgot-password` returns `DELIVERY_UNAVAILABLE` transparently; `fcm_service.py` enters `SIMULATION_MODE` without credentials and retries `429`/`5xx` twice (`0.5s`, `1.5s`) while deactivating `404`/`400` tokens.
- *(Honest exception)*: `NasaPowerAdapter` uses a static `19.4 MJ/m²/day` `CALIBRATED_FALLBACK` on HTTP failure.

### 5. "How do you validate agricultural recommendations?"
1. **Scientific Literature Grounding:** FAO-56 tables (`Kc`, `Zr`, `p`, Eq. 89 dynamic `p_adj`), USDA NRCS Curve Number (`CN=80`), Stull (2011) wet-bulb $\Delta T$, ICAR/TNAU fertilizer & variety manuals, and ICAR STCR soil-test multipliers.
2. **Boundary & Suitability Gate First:** `LandValidationService` blocks agronomy endpoints on non-agricultural (`BUILT_UP`, `MIXED`) or unvalidated/stale (`>30d`) plots via `ensure_field_validated_for_analysis`.
3. **Domain Guardrails & Automated Verification:** Verified in `test_scientific_rigor.py`, `test_weather_accuracy_audit.py`, `test_qa_acceptance_regressions.py`, and `QA_AGRICULTURAL_VALIDATION.md` (zero false `MEASURED` sensor flags on NWP fallback, Banana vegetative sucker zero-kg guard, unlisted crop KVK fallback, paddy standing-water separation).
4. **Farmer-in-the-Loop Recalibration:** Physical check-ins (`standing_water`, `rainfall`, `soil_moisture`, `soil_test_npk`) override generic NWP/satellite proxies cleanly.

### 6. "How do Android and Web share the backend?"
Both clients consume the exact same FastAPI `/api/v1/*` REST endpoints, Bearer HS256 JWT tokens, and PostgreSQL schema (`users`, `fields`, `farmer_observations`, `notification_events`, etc.). Updating a parcel, logging a Soil Health Card observation, marking an advisory task complete, or marking notifications read on Web immediately updates what Android sees after sync (and vice versa). Client differences are intentional and documented: Android owns native FCM HTTP v1 push registration (`/notifications/devices/register|unregister`) and Compose MapLibre offline export, while Web owns browser responsive Recharts dashboards, direct field edit/delete/budget entry forms, and `PUT /notifications/preferences`.

### 7. "What are your biggest technical challenges?"
1. **Avoiding GDAL/Rasterio complexity while fetching real satellite pixels:** Solved via HTTP byte-range GeoTIFF parsing (`tifffile` + `zlib` + Sentinel-2 15-bit unpacking + custom pure-Python WGS84->UTM projection).
2. **Land validation latency across slow Overpass mirrors:** Initially exceeded Android's 15s timeout (`DEF-008`); solved by upgrading Android OkHttp `readTimeout` to `45s`, running Overpass + WorldCover + Sentinel-2 in parallel (`ThreadPoolExecutor`), and racing 4 Overpass mirrors concurrently (measured `4.61s` during QA).
3. **Rural basemap blank tiles & mobile touch gestures:** Solved `HorizontalPager` gesture conflicts via `userScrollEnabled = pagerState.currentPage != 1 && !isMapFullscreen` + `requestDisallowInterceptTouchEvent(true)`, fixed bottom-dock card overlap via `Column(weight(1f))`, and clamped Esri zoom at `16.5`.
4. **Multi-user FCM isolation & error hygiene:** Solved process-global Android notification leaks (`UserSession.saveSession`, `NotificationRepository.scopeNotificationsForUser`, `shouldAcceptIncomingPush`), token format `422` validation, and automatic `404`/`400` token deactivation.

### 8. "What are the current limitations?"
- **Verified Code Defects Pending Cleanup:**
  - `geospatial_engine.py:72` uses `/ 4.0` instead of `/ 2.0` in spherical geodesic area (under-scales backend area by ~2×).
  - `land_validation_service.py:298` references undefined `used_mirror` (`NameError` when Overpass succeeds, caught silently upstream).
  - `copernicus_adapter.py:268-269` returns a `dict` instead of a `list` inside `query_historical_scenes` on cache hit.
  - `backend/main.py` has 5 catch blocks (`lines 961, 1760, 1976, 2044, 2693`) calling undefined `logger`.
  - Unauthenticated `/api/v1/adapters/isro` & `/adapters/nasa-power` read `FieldModel.first()` if coordinates are omitted.
  - Hardcoded approximations: `et0=4.8` in `AgriculturalDecisionEngine`, snapshot-temperature GDD in `AgriculturalPredictionEngine`, and `total_acres * 820.0` placeholder revenue in `/budget/summary`.
- **Infrastructure, Testing & Schema Debt:**
  - Local dev/staging only (`LOCAL_DEVELOPMENT_STANDALONE`; public HTTPS API, cloud Postgres SSL, cloud scheduler, and SMTP unprovisioned).
  - Physical Android phone hardware GPS walk-testing & closed-screen physical GMS push are `NOT TESTED` / `BLOCKED` (verified on `Pixel_10_Pro` emulator + Chromium).
  - `alembic/versions/` lacks migrations for `users.token_version`, `password_reset_tokens`, `notification_events.confidence` (`32` -> `80`), and `fields.land_validation_status` index.
  - Android gaps: missing 401 auto-logout interceptor, plain `SharedPreferences` token storage, R8 optimization off (`enable = false`), hardcoded `"Paddy (Rice)"` draw defaults, partial Tamil translation in secondary screens, and `Screen29` theme persistence / `172.23.176.200` cleartext bugs.
  - Hybrid FCM `notification=` + `data=` payloads bypass `onMessageReceived()` when backgrounded/killed, leaving offline logouts reliant on prior unregister.

### 9. "What future improvements are planned?"
1. **Immediate Pre-Commit / Release Fixes:** Fix the `geospatial_engine.py / 4.0`, `used_mirror`, `copernicus_adapter.py`, and `main.py` `logger` defects; add missing Alembic migrations; isolate `test_fcm_*.py` to SQLite (`!= geopulse_db`) and wire all 25 backend tests into CI with a PostgreSQL service container; split the 31-file mixed working tree cleanly.
2. **Android Hardening & Parity:** Enable R8 minification (`isMinifyEnabled = true`), migrate JWT/keys to `EncryptedSharedPreferences`, add OkHttp `401` session expiration handling, wire field edit/crop selection & full Tamil translations on Android, and run physical-device GPS/FCM acceptance tests.
3. **Backend Productionization:** Split `main.py` into modular `APIRouter`s, move rate limiting to Redis for multi-worker deployments, move daily 6 AM scheduling to Cloud Scheduler / Celery Beat, switch to data-only FCM payloads or short-lived refresh tokens + token revocation on logout, enable SMTP password reset, and wire EOS-04 SAR moisture retrieval and ERA5 historical daily GDD summation.

---

## 14. Concise One-Page Memorisation Sheet

> Print or keep this cheat sheet handy right before entering the evaluation room.

- **Stack at a Glance:**
  - **Android (`GeoPulse`):** Kotlin `2.2.10` · Compose BOM `2026.02.01` · Retrofit `2.11.0` · MapLibre Native `11.11.0` · Firebase BOM `33.12.0` (`com-geopulse-app-1b5ef`) · `minSdk 26` / `targetSdk 37` · **31 Activities** (`MainActivity` router, `Screen7` 4-tab `HorizontalPager` + `DraggableBottomDock`, `Screen8–10` standalone mirrors, `Screen11–30` -> `GeoDetailScreenContent`).
  - **Web (`web/` -> `GeoPulse-Web`):** React `19` · TypeScript `5.7` · Vite `6.1` · TanStack Query `v5` · Axios (`401` auto-logout) · MapLibre GL `5.1` · Recharts · Tailwind · Responsive `320 px`–`1920 px` · **No Firebase Web Push** (foreground browser `Notification` only).
  - **Backend (`backend/`):** FastAPI (`2.0.0`, **80 route decorators** in `main.py`) · 20 `services/` · 5 `adapters/` · 16 `requirements.txt` packages (`PyJWT` & `pyproj` declared but unused).
  - **Database (`database.py`):** PostgreSQL 18 strict fail-fast (`SELECT 1` + pool `10+20`, no SQLite fallback when Postgres configured) / SQLite CI dev · **17 ORM models** · **4 Alembic revisions** (`e7b3c91a4d10` head).

- **Formulas & Engineering Constants to Remember:**
  - **NDVI** $= (B08 - B04)/(B08 + B04)$ (10m) | **NDMI** $= (B08 - B11)/(B08 + B11)$ | **NDBI** $= (B11 - B08)/(B11 + B08)$ | Baseline $\ge 4.0$: $(\text{DN}-1000)/10000$.
  - **Sentinel-2 Cloud Mask:** `SCL in (0, 1, 3, 8, 9, 10)`, reject field if `>30%` cloud (`50%` in land validation) or `<10` valid 10m pixels.
  - **COG Byte-Range:** `Range: bytes=0-131071` IFD header -> `latlon_to_utm` -> intersecting tile ranges -> `zlib` + `unpack_15bit` + `shapely.contains_xy` (no GDAL/rasterio).
  - **FAO-56 Water Balance:** $\text{ET}_c = K_c \cdot \text{ET}_0$; $\text{TAW} = \text{AWC}\cdot Z_r$; $p_{\text{adj}} = \text{clamp}(p + 0.04(5-\text{ET}_c), 0.1, 0.8)$; $\text{RAW} = p_{\text{adj}}\cdot\text{TAW}$; $D_r = \text{TAW}(1 - \theta/100)$; NRCS `CN=80` rain $P_{\text{eff}} = \min(D_r, \max(0, P_{48\text{h}}\cdot\text{PoP} - 3.2)\times 0.8)$; $I_{\text{gross}} = \max(0, D_r - P_{\text{eff}})/\eta$; $V_{\text{L}} = d_{\text{mm}} \cdot A_{\text{ha}} \cdot 10{,}000$.
  - **Spray Safety:** Herbicide `<=10 km/h` (gusts `<=14`), Fungicide/General `<=15 km/h` (gusts `<=21`), Stull (2011) $\Delta T > 10^\circ\text{C}$ unsafe (`2–8°C` optimal).
  - **AI Truth Statement:** **0 ML models, 0 LLMs.** Deterministic physics + STCR/ICAR tables + 2-point NDVI slope + linear NDMI proxy + EN/TA keyword template router, tagged `MEASURED` / `USER_REPORTED` / `MODEL_ESTIMATED` / `HISTORICAL` / `AI_INFERRED` / `UNAVAILABLE`.

- **Security & FCM Highlights:**
  - **Passwords:** PBKDF2-HMAC-SHA256, `600,000` iters, `16`-byte salt (not bcrypt); Reset tokens: `32`-byte `token_urlsafe`, SHA-256 stored, `30`-min TTL, atomic single-use `UPDATE`, bumps `token_version` (`tv` claim revokes all old JWTs).
  - **Rate Limits:** Sliding window in-memory (`10/60s` auth, `5/60s` reset, `3/300s` Bhoonidhi download), `TRUSTED_PROXIES` guard.
  - **FCM:** 5 Android channels (`geopulse_critical/weather/irrigation/crop_health/agronomy`); backend retry `(0.5s, 1.5s)` on `429`/`5xx`, auto-deactivate `is_active=False` on `404`/`400`; `422` rejects `<20` char/whitespace tokens; scheduler lock `pg_try_advisory_lock(88291044)` at `06:00–06:04` IST.

- **Numbers & Honest Limitations (What Wins Trust with Evaluators):**
  - **Tests Recorded (`QA_MASTER_REPORT.md`):** `150` backend QA (`1` skipped; CI runs `14/25` on SQLite), `37` Android JUnit (`androidTest` template only), `18` Web Vitest, `9/9` Chromium viewports, **`Pixel_10_Pro` (`emulator-5554`)**. Physical phone GPS/push = **`NOT TESTED` / `BLOCKED`**. Cloud hosting = **`LOCAL_DEVELOPMENT_STANDALONE`**.
  - **Frozen Baseline:** `v1.0.0-rc1` (`2f54e62`) | APK SHA-256 `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850`.
  - **6 Exact Code Defects Found by Inspection:** (1) `geospatial_engine.py:72` `/ 4.0` area bug; (2) `land_validation_service.py:298` `used_mirror` `NameError`; (3) `copernicus_adapter.py:269` `dict` vs `list`; (4) `main.py` 5 undefined `logger` lines; (5) Alembic missing `token_version`, `password_reset_tokens`, `confidence` `32->80`; (6) `test_fcm_notifications.py` writes dummy tokens if run against `.env` Postgres; plus EOS-04 SAR `NOT_IMPLEMENTED`, `/budget/summary` `$820/ac`, Android missing `401` interceptor & R8 off.

