# 02 — System Architecture & Technology Stack

---

## 1. End-to-End Architecture Diagram

```mermaid
flowchart TB
    subgraph Clients ["Farmer-Facing Clients"]
        AND["Android App (Kotlin 2.2 · Jetpack Compose · MapLibre 11.11)"]
        WEB["React Web App (React 19 · TypeScript · Vite · MapLibre GL 5.1 · Tailwind)"]
    end

    subgraph Edge ["Web Edge / Dev Proxy"]
        NGX["Nginx (web/nginx.conf) / Vite Dev Proxy (:5173 -> :8000)"]
    end

    subgraph Backend ["FastAPI Backend (Python 3.11+ · Port 8000 · 80 Endpoints)"]
        AUTH["Auth & Security (PBKDF2 600k · HS256 JWT · Sliding Rate Limiter · Anti-IDOR)"]
        LAND["LandValidationService (OSM + ESA WorldCover 10m + Sentinel-2 NDBI/NDVI)"]
        UNIFIED["UnifiedIntelligenceService (5-Tier Fallbacks · Confidence Calibration)"]
        AGRI["Scientific Engines (FAO-56 Hydrology · Stull Delta T · NPK · GDD · Geodesic Area)"]
        SATPROC["Raster & Multi-Source Satellite Engine (COG Windowing · STAC Selector)"]
        SCHED["NotificationScheduler (06:00 IST Loop · 7 Agronomic Rules · pg_try_advisory_lock)"]
    end

    subgraph Storage ["Relational Persistence"]
        PG[("PostgreSQL 18 (Prod / Local Active · Alembic Head e7b3c91a4d10) / SQLite Dev Default")]
    end

    subgraph External ["External Providers & Open Science Datasets"]
        OSM["OpenStreetMap Overpass API (Footprints, Landuse, Amenities)"]
        PC["Microsoft Planetary Computer STAC (Sentinel-2 L2A & ESA WorldCover 10m COG)"]
        CDSE["ESA Copernicus CDSE (OAuth2 STAC Discovery)"]
        BHOO["ISRO / NRSC Bhoonidhi STAC & Direct Order/ZIP"]
        OM["Open-Meteo NWP Forecast & ERA5 Archive (Keyless)"]
        NASA["NASA POWER Agroclimatology (Solar Irradiance, Keyless)"]
        AGM["AGMARKNET / data.gov.in (API Key Optional)"]
        FCM["Firebase Cloud Messaging (Android Push Channels 1-5)"]
    end

    AND -- "HTTPS JSON + Bearer JWT (Retrofit 2 / OkHttp 4)" --> AUTH
    WEB -- "HTTP/HTTPS JSON + Bearer JWT (Axios + TanStack Query)" --> NGX --> AUTH

    AUTH --> LAND
    AUTH --> UNIFIED
    LAND --> OSM
    LAND --> PC
    UNIFIED --> AGRI
    UNIFIED --> SATPROC
    UNIFIED --> OM
    UNIFIED --> NASA
    UNIFIED --> AGM
    SATPROC --> PC
    SATPROC --> CDSE
    SATPROC --> BHOO
    SCHED --> UNIFIED
    SCHED --> FCM
    FCM -. "Push Alerts" .-> AND

    AUTH <--> PG
    LAND <--> PG
    UNIFIED <--> PG
    SCHED <--> PG
```

---

## 2. Actual Request & Response Lifecycle

### Flow A: Field Creation with Mandatory Land Validation (`POST /api/v1/fields/draw`)
1. Farmer taps corners on MapLibre Satellite/Hybrid/OSM map (Android `FullGisMapTab` or Web `FieldsPage`).
2. Client previews geodesic area cleanly, then optionally pre-checks (`POST /api/v1/fields/validate-land`) and submits WKT polygon (`POLYGON((...))`) + crop + sowing date to `POST /api/v1/fields/draw` with `Authorization: Bearer <JWT>`.
3. FastAPI verifies JWT via `get_current_user_strict`, parses WKT via Shapely (`GeospatialEngine.parse_polygon`), computes spherical geodesic area (`area_acres`), and calls `_enforce_parcel_validation`.
4. `LandValidationService.validate_parcel` queries **Overpass**, **WorldCover 10m COG**, and **Sentinel-2 L2A** concurrently (`ThreadPoolExecutor(max_workers=3)`), runs `classify_evidence(...)`, and records an audit row in `field_validations`.
5. If `status != "AGRICULTURAL"` (`BUILT_UP`, `MIXED`, `UNCERTAIN`, `UNAVAILABLE`):
   - Backend commits the `field_validations` audit row and returns **HTTP `422`** with `{ code: "LAND_<STATUS>", message, validation }`.
   - Neither Web nor Android saves a fake local parcel; both display the warning banner/dialog (`"⚠️ This doesn't appear to be agricultural land."`).
6. If `status == "AGRICULTURAL"`:
   - Backend inserts `FieldModel` + audit row into PostgreSQL, commits transaction, and returns **HTTP `200`** (`FieldSchema`).

---

## 3. Shared Backend Logic vs Platform-Specific Responsibilities

| Responsibility | Shared in FastAPI Backend | Android Specific | Web Specific |
| :--- | :--- | :--- | :--- |
| Land suitability & building detection | **100% Backend (`LandValidationService`)** | Calls API & renders warning card | Calls API & renders `LandValidationCard` |
| Water volume (FAO-56), NPK fertilizer, Yield, Spray $\Delta T$, Market bands | **100% Backend** | Requests endpoints & renders Compose cards | Requests endpoints & renders responsive cards/charts |
| Auth, PBKDF2 hashing, JWT issuance, IDOR guards | **100% Backend** | Persists JWT in `UserSession` (`SharedPreferences`) | Persists JWT in `localStorage` via `AuthContext` |
| Map basemap rendering & polygon corner tracing | Serves GeoJSON (`GET /fields/geojson`) | `MapLibre Native 11.11` GL view | `MapLibre GL JS 5.1` (`Satellite`, `Hybrid`, `Road Map`) |
| Offline resilience / degraded states | Multi-tier backend fallbacks (`UnifiedIntelligenceService`) | `GeoPulseRepository` returns graceful `UNAVAILABLE` / offline notices | `onlineManager` + `QueryErrorCard` + `StaleNotice` |
| Push notifications | Evaluates 7 rules + dispatches FCM via `fcm_service.py` | 5 OS channels + background service receiver (`GeoPulseFirebaseMessagingService`) | Foreground browser Notification API only + UI inbox |
| Language localization (`EN`/`TA`) | Returns `en` & `ta` messages/alerts | `GeoLanguageManager` + `GeoStrings` | `AuthContext.t(en, ta)` + responsive switcher |

---

## 4. Technology Defense Matrix (All 16 Core Technologies)

### 1. Kotlin (`2.2.10`)
- **What it is:** Modern, statically typed, null-safe JVM language endorsed by Google for Android.
- **Why GeoPulse uses it:** Prevents `NullPointerException` crashes on nullable backend fields (`ndviValue?`, `sowingDate?`) and supports structured coroutines (`suspend fun`, `withContext(Dispatchers.IO)`).
- **Where in repo:** All files under [app/src/main/java/com/geopulse/app/](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app).
- **How it works:** Compose UI screens launch `coroutineScope.launch` calling `suspend` methods on `GeoPulseRepository` without blocking the Android UI thread.
- **If it failed / wrong type:** Compile-time nullability stops crashes before APKs ship; unhandled exceptions inside `GeoPulseRepository` are caught and mapped to explicit fallback/error DTOs.
- **Simple evaluation pitch:** *"Kotlin gives our Android app null-safety and coroutines so slow satellite network calls never freeze the farmer's screen."*

### 2. Jetpack Compose (BOM `2026.02.01`, Material 3)
- **What it is:** Android's modern declarative UI toolkit built in Kotlin instead of legacy XML layouts.
- **Why GeoPulse uses it:** Lets us build dynamic, state-driven farm cards, bilingual switches (`GeoLanguageManager`), animated splash/onboarding screens, and reusable components (`GeoComponents.kt`, `PremiumComponents.kt`) rapidly.
- **Where in repo:** `Screen7Activity.kt`..`Screen30Activity.kt`, `ui/premium/PremiumComponents.kt`, `GeoComponents.kt`, `ui/theme/`.
- **How it works:** UI state (`mutableStateOf`) automatically recomposes cards whenever active field, language, theme, or API response changes.
- **If it failed:** Missing API data triggers empty-state or error cards instead of blank XML views; a runtime exception inside an Activity falls back cleanly via `GeoPulseRepository` catch blocks.
- **Simple evaluation pitch:** *"Compose lets every farmer card react automatically when the user switches fields, turns on Tamil, or toggles dark mode."*

### 3. React (`19.0.0`)
- **What it is:** Component-based declarative UI library for building browser interfaces.
- **Why GeoPulse uses it:** Gives desktop and smartphone browser users feature parity with Android without maintaining separate imperative DOM manipulation code.
- **Where in repo:** [web/src/](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src) (`App.tsx`, `pages/*`, `components/*`, `context/*`).
- **How it works:** Uses `react-router-dom v7`, `AuthContext`, and lazy-loaded route pages (`React.lazy`) so each workflow loads only its own JavaScript chunk.
- **If it failed:** Protected routes redirect unauthenticated users cleanly to `/login`, and `QueryErrorCard` isolates API errors per card.
- **Simple evaluation pitch:** *"React lets us build reusable, mobile-first browser screens that mirror the Android workflows while talking to the exact same server."*

### 4. TypeScript (`~5.7.2`)
- **What it is:** Statically typed superset of JavaScript that checks types at compile time (`tsc --noEmit`).
- **Why GeoPulse uses it:** Guarantees Web API payloads (`api.ts` interfaces like `FieldParcel`, `LandValidationResponse`, `UnifiedIntelligenceResponse`) match FastAPI JSON contracts cleanly.
- **Where in repo:** [web/tsconfig.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/tsconfig.json), [web/src/types/api.ts](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/types/api.ts), and all `.ts`/`.tsx` files.
- **How it works:** `npm run build` runs `tsc --noEmit && vite build`, blocking broken property accesses before production bundles emit.
- **If it failed:** Build stops cleanly at compile time (e.g., caught nullable `pt.ndwi` handling on charts during development).
- **Simple evaluation pitch:** *"TypeScript acts like a contract inspector between our Python backend responses and our React components so field-schema mismatches are caught before deployment."*

### 5. Vite (`6.1.0`)
- **What it is:** Fast ES-module dev server (with proxy) and Rollup-based production bundler.
- **Why GeoPulse uses it:** Instant HMR during development, `/api` proxying to FastAPI `:8000` (avoiding local CORS issues), and intelligent chunk splitting (`manualChunks`).
- **Where in repo:** [web/vite.config.ts](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/vite.config.ts), [web/package.json](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/package.json).
- **How it works:** Splits `vendor-maplibre` (`~1.05 MB` JS + CSS), `vendor-charts`, `vendor-query`, and `vendor-react` so farmers on slow mobile data don't download MapLibre until visiting `/fields`.
- **If it failed:** If the Vite dev server or built Nginx files aren't served, browser loads fail; backend remains independently reachable via Android or API docs.
- **Simple evaluation pitch:** *"Vite bundles our web app into small, fast-loading chunks so a farmer opening the Dashboard on a 3G phone doesn't have to download heavy mapping code upfront."*

### 6. FastAPI (`>=0.100.0`, Uvicorn ASGI)
- **What it is:** High-performance Python web framework built on Starlette and Pydantic v2 with automatic OpenAPI docs (`/docs`).
- **Why GeoPulse uses it:** Native Python ecosystem integration with geospatial/scientific libraries (`shapely`, `numpy`, `tifffile`, `pyproj`) and Pydantic schema validation.
- **Where in repo:** [backend/main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py) (`80` routes), [backend/schemas.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/schemas.py).
- **How it works:** Receives JSON/query parameters, injects DB session (`Depends(get_db)`) and authenticated farmer (`Depends(get_current_user_strict)`), runs physics/validation services, and serializes typed responses. Also runs an `asyncio` background notification scheduler on startup.
- **If it failed:** Both Android and Web surface explicit offline/unavailable UI notices (and Android refuses to fabricate new local field polygons).
- **Simple evaluation pitch:** *"FastAPI is the single scientific brain of GeoPulse—Python lets us combine web APIs directly with NumPy satellite image math and FAO-56 agronomy in one place."*

### 7. PostgreSQL (`18.7`)
- **What it is:** Production ACID-compliant object-relational database.
- **Why GeoPulse uses it:** Concurrent read/write safety (`pool_size=10`, `max_overflow=20`, `pool_pre_ping=True`), multi-user isolation, relational foreign keys (`ON DELETE CASCADE`), and **PostgreSQL Advisory Locks (`pg_try_advisory_lock`)** so multi-worker notification schedulers never send duplicate alerts.
- **Where in repo:** Configured via `DATABASE_URL` in [backend/database.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/database.py). **Note:** If `DATABASE_URL` is unset (CI/quick clone), `database.py` falls back to local SQLite (`geopulse.db`); if `postgresql://` is set and Postgres is down, it **fails fast with `RuntimeError`**.
- **If it failed:** Backend startup fails immediately (`SELECT 1` health check in `database.py`) rather than silently dropping to an empty SQLite DB and losing farmer data.
- **Simple evaluation pitch:** *"Unlike SQLite file locking, PostgreSQL supports concurrent mobile and web users safely and gives us advisory locks so our morning alert scheduler never double-notifies farmers."*

### 8. SQLAlchemy (`>=2.0.0`)
- **What it is:** Python ORM and SQL toolkit mapping Python classes cleanly to PostgreSQL tables.
- **Why GeoPulse uses it:** Parameterized queries prevent SQL injection cleanly, manages connection pools cleanly (`SessionLocal`), and works identically across PostgreSQL (prod) and SQLite (offline CI tests).
- **Where in repo:** [backend/models.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/models.py) (`15` ORM models), `database.py` (`get_db` yields session and closes in `finally`).
- **If it failed:** Unhandled DB errors trigger rollbacks cleanly; `get_db()` guarantees connection closure so the pool never leaks.
- **Simple evaluation pitch:** *"SQLAlchemy translates our Python farm objects safely into SQL queries, protecting against SQL injection and leaking database connections."*

### 9. Alembic (`>=1.12.0`)
- **What it is:** Schema version-control and database migration tool for SQLAlchemy.
- **Why GeoPulse uses it:** Safely evolves live PostgreSQL tables (adding `farmer_observations`, FCM subsystem tables, and `land_validation_*` columns) without wiping existing farmer records.
- **Where in repo:** [backend/alembic/](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/alembic) (`4` migrations up to `e7b3c91a4d10`).
- **If it failed:** Schema drift between `models.py` and PostgreSQL would throw column errors (`UndefinedColumn`); running `alembic upgrade head` reconciles it safely.
- **Simple evaluation pitch:** *"Alembic is like Git for our database tables—every schema update is versioned so we can upgrade live farm databases without deleting data."*

### 10. JWT (`HS256` Custom HMAC-SHA256 Implementation)
- **What it is:** Stateless Base64URL-encoded JSON Web Token signed with `HMAC-SHA256` using `SECRET_KEY`.
- **Why GeoPulse uses it:** Stateless authentication across Android Retrofit and Web Axios requests without server-side session memory stores.
- **Where in repo:** `create_access_token` / `decode_access_token` in [backend/services/auth_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/auth_service.py). Default expiry: `604,800s` (7 days), max capped at 30 days.
- **How it works:** Header + Payload (`sub: email`, `id`, `exp`) are signed with `SECRET_KEY`; `decode_access_token` uses constant-time `hmac.compare_digest` and rejects missing/expired tokens (`HTTP 401`). Startup fails if `SECRET_KEY` is blank or placeholder.
- **If it failed:** Missing/tampered tokens return `401 Unauthorized`; Web interceptor automatically clears storage and redirects to `/login`.
- **Simple evaluation pitch:** *"JWT is a tamper-proof digital pass issued at login so every Android or Web request proves who the farmer is without storing session state in server RAM."*

### 11. MapLibre (`Native SDK 11.11.0` on Android, `GL JS 5.1.0` on Web)
- **What it is:** Open-source vector/raster map rendering engine (BSD license, zero commercial Mapbox API lock-in).
- **Why GeoPulse uses it:** Renders Esri World Imagery (`Satellite`), `Hybrid` (`World_Imagery` + `World_Transportation` + `World_Boundaries_and_Places`), and `OpenStreetMap` street tiles plus GeoJSON field polygons smoothly on both mobile OpenGL and browser WebGL.
- **Where in repo:** Android [InteractiveSatelliteFarmMap.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/map/InteractiveSatelliteFarmMap.kt) / [MapConfig.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/map/MapConfig.kt); Web [FieldMapLibre.tsx](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/web/src/components/FieldMapLibre.tsx).
- **If it failed:** In headless/non-WebGL browsers, `FieldMapLibre` catches WebGL errors and displays GPS center text plus manual lat/lon parcel creation (`FieldsPage.tsx`).
- **Simple evaluation pitch:** *"MapLibre is a completely open-source map engine with no per-load commercial fee, letting farmers trace boundaries directly over high-resolution satellite photos."*

### 12. GeoJSON (RFC 7946 Geometry + `FeatureCollection`)
- **What it is:** Standard JSON geographic interchange format encoding field polygons and properties.
- **Why GeoPulse uses it:** Exchanged seamlessly between backend PostGIS-free WKT storage (`shapely.geometry.mapping`), MapLibre overlay layers (`gp-fields`), Android FileProvider export (`Screen30`), and Web `.geojson` download (`FieldsPage`).
- **Where in repo:** `GET /api/v1/fields/geojson` in [main.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/main.py#L612), `FieldMapLibre.tsx`, Android `Screen30`. Explicitly emits `"geometry": null` if a legacy parcel has no polygon rather than crashing or inventing fake coordinates.
- **If it failed:** Malformed geometries return HTTP `400` on import; exports filter null geometries cleanly on map layers.
- **Simple evaluation pitch:** *"GeoJSON is the universal JSON language for map shapes so any GIS tool—QGIS, Android, or Web browser—reads the exact same field borders."*

### 13. Firebase Cloud Messaging (`firebase-admin` + Android BoM `33.12.0`)
- **What it is:** Google's push notification delivery transport for mobile apps.
- **Why GeoPulse uses it:** Delivers critical frost/storm, high-wind spray holds, and irrigation alerts to farmers' phones even when the Android app is closed.
- **Where in repo:** Backend [fcm_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/fcm_service.py); Android [GeoPulseFirebaseMessagingService.kt](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/app/src/main/java/com/geopulse/app/notifications/GeoPulseFirebaseMessagingService.kt).
- **How it works:** Maps events to 5 Android notification channels; handles multicast tokens and automatically deactivates `UnregisteredError` / stale tokens cleanly (`is_active=False`). Falls back honestly to **Simulation Mode** (`_is_simulation_mode = True`) when credentials aren't configured.
- **If it failed:** Events remain persisted in `notification_events` so both Android Inbox (`Screen28`) and Web `/notifications` always show all alerts even if Firebase is offline.
- **Simple evaluation pitch:** *"FCM wakes up a farmer's phone for urgent rain or irrigation warnings, while keeping a full backup inbox in PostgreSQL if push delivery fails."*

### 14. Copernicus Sentinel-2 L2A (ESA)
- **What it is:** Optical Earth observation mission providing 10m Red (`B04`), Blue (`B02`), NIR (`B08`), 20m SWIR (`B11`), and `SCL` Scene Classification Layer.
- **Why GeoPulse uses it:** Measures real crop vigor (`NDVI`), canopy hydration (`NDWI`/`NDMI`), built-up spectral index (`NDBI`), and pixel-level cloud masks without per-scene licensing cost.
- **Where in repo:** [copernicus_adapter.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/copernicus_adapter.py), [raster_processing_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/raster_processing_service.py), [land_validation_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/land_validation_service.py).
- **How it works:** Queries Planetary Computer STAC / CDSE STAC, streams byte-range Cloud-Optimized GeoTIFF windows covering the field polygon in UTM coordinates, masks cloud `SCL` classes `(0,1,3,8,9,10)`, applies `Processing Baseline 04.00+` `-1000` radiometric offset where applicable, and computes mean indices.
- **If it failed / Cloudy:** Returns `data_type="UNAVAILABLE"` (`ndvi_value=None`), triggering weather/hydrology continuity rather than fabricating NDVI values.
- **Simple evaluation pitch:** *"Sentinel-2 gives us free 10-meter satellite bands every few days so we only download the tiny pixel window inside the farmer's polygon and mask out clouds automatically."*

### 15. ESA WorldCover 10m (`v200`)
- **What it is:** Global 10m resolution land-cover classification product (`Built-up=50`, `Cropland=40`, `Trees=10`, `Shrub/Grass=20/30`, `Bare=60`, `Water=80`).
- **Why GeoPulse uses it:** Essential independent baseline distinguishing permanent urban concrete (`class 50`) from cultivated agricultural land (`class 40`), especially in rural Indian regions where OpenStreetMap building footprints are incomplete.
- **Where in repo:** `_fetch_worldcover_evidence` in [land_validation_service.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/services/land_validation_service.py#L305).
- **How it works:** Reads `esa-worldcover` COG tile headers & byte-ranges from Planetary Computer STAC and computes pixel % inside the field polygon.
- **If it failed:** Marks ESA WorldCover in `missing_or_unavailable_sources` cleanly; classifier falls back to Sentinel-2 NDBI/NDVI + OSM footprints, or returns `UNAVAILABLE`/`UNCERTAIN` cleanly.
- **Simple evaluation pitch:** *"ESA WorldCover acts as our global 10-meter land-type map so even if a small village isn't mapped on OpenStreetMap, we can still tell city blocks apart from paddy fields."*

### 16. Open-Meteo NWP (+ ERA5 Archive)
- **What it is:** Free, keyless weather API blending ECMWF IFS, DWD ICON, GFS, and ERA5 reanalysis down to GPS coordinates.
- **Why GeoPulse uses it:** Supplies current weather, 48h precipitation/probability, hourly forecasts, $ET_0$ reference evapotranspiration, and modeled root-zone soil moisture (`soil_moisture_3_to_9cm`) without API keys or paywalls.
- **Where in repo:** [open_meteo_adapter.py](file:///c:/Users/SCAD%20LAB/AndroidStudioProjects/GeoPulse/backend/adapters/open_meteo_adapter.py).
- **How it works:** Fetches forecast JSON, validates coordinates, parses nulls faithfully (`_to_float` preserves `None`!), persists last verified observation cache in memory + `WeatherModel` table, and tags responses explicitly as `PROVIDER_FORECAST` or `HISTORICAL`.
- **If it failed:** Falls back smoothly to NASA POWER solar irradiance + cached DB forecasts + regional monthly historical climatology (`UnifiedIntelligenceService.resolve_weather`), lowering confidence explicitly.
- **Simple evaluation pitch:** *"Open-Meteo gives us free, field-exact weather, rainfall risk, and evapotranspiration inputs without requiring paid weather subscriptions."*
