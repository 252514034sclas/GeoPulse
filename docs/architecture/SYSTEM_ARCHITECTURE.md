# GeoPulse — System Architecture & Technical Design

**Document Version:** 2.1.0  
**Last Updated:** 2026-11-30  
**Classification:** Core Technical Architecture  

---

## 1. High-Level Architecture Overview

GeoPulse is an AI-powered precision agriculture and geospatial intelligence platform engineered to assist smallholder and commercial farmers in Tamil Nadu and South India. The platform integrates high-resolution multi-spectral satellite imagery, numerical weather prediction (NWP), FAO-56 hydrological water balance modeling, and agricultural decision intelligence into a mobile-first interface.

```mermaid
flowchart TD
    subgraph MobileClient ["Android Client (Kotlin & Jetpack Compose)"]
        UI["UI Layer (Jetpack Compose / Material 3)"]
        MapLibre["MapLibre Native GIS Engine (Vector / Raster Tiles)"]
        Repo["Repository Layer & Local Room Cache"]
        Retrofit["Retrofit 2 & OkHttp 4 (JWT Interceptor)"]
        FCMService["Firebase Messaging Service (In-App Advisories)"]
    end

    subgraph BackendAPI ["FastAPI Python Backend (Asynchronous Core)"]
        Router["FastAPI REST Routing & Pydantic Validation"]
        AuthService["Auth & Security Engine (PBKDF2 SHA-256 / JWT)"]
        RateLimiter["Token-Bucket & Sliding-Window Rate Limiter"]
        Scheduler["In-Process Asyncio Scheduler (Asia/Kolkata Daemon)"]
        
        subgraph AgriEngines ["Agricultural Intelligence Engines"]
            Irrigation["FAO-56 Irrigation & Water Balance Engine"]
            WeatherEngine["Weather Risk & Spray Window Engine"]
            DecisionEngine["7-Rule Agricultural Advisory Engine"]
            Fertilizer["Nutrient & Split-Dose Fertilizer Calculator"]
            MultiSource["Multi-Source Satellite Coordinator"]
        end
    end

    subgraph DataStorage ["Persistent Data Tier"]
        PostgreSQL[("PostgreSQL 18.7 + PostGIS 3.5 Engine")]
        AdvisoryLock["Distributed Advisory Locks (Worker Protection)"]
    end

    subgraph ExternalProviders ["External Satellite, Weather & Ag APIs"]
        Copernicus["ESA Copernicus Data Space / Planetary Computer STAC"]
        ISRO["ISRO / NRSC Bhoonidhi Open Data Access (LISS-III)"]
        OpenMeteo["Open-Meteo High-Resolution NWP (ECMWF / GFS)"]
        Agmarknet["Agmarknet & Data.gov.in Mandi Price APIs"]
    end

    UI --> MapLibre
    UI --> Repo
    Repo --> Retrofit
    Retrofit -- "HTTP REST (Cleartext LAN / HTTPS)" --> Router
    FCMService <-- "In-App Advisory Polling" --> Router

    Router --> AuthService
    Router --> RateLimiter
    Router --> AgriEngines
    Scheduler --> DecisionEngine

    AgriEngines --> PostgreSQL
    Scheduler --> AdvisoryLock
    AdvisoryLock --> PostgreSQL

    MultiSource --> Copernicus
    MultiSource --> ISRO
    WeatherEngine --> OpenMeteo
    Router --> Agmarknet
```

---

## 2. Notification & Scheduler Subsystem Architecture

### 2.1 Capability Status Matrix
In accordance with the November 30, 2026 notification delivery closure audit and real FCM push integration mission, the exact status of the notification and scheduler subsystem is documented below:

| Capability | Correct Status | Operational Reality |
|---|---|---|
| **Weather decision generation** | **Implemented & Tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water stress, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil and English advisories** | **Implemented & Tested** | Decision engine outputs dual-language advisories answering the 4 farmer questions: What to do, When to do it, Why to do it, and Consequence of ignoring. |
| **Android notification channels** | **Implemented & Tested** | 5 exact channels configured: `geopulse_critical` (IMPORTANCE_HIGH), `geopulse_weather` (IMPORTANCE_HIGH), `geopulse_irrigation` (IMPORTANCE_DEFAULT), `geopulse_crop_health` (IMPORTANCE_DEFAULT), and `geopulse_agronomy` (IMPORTANCE_DEFAULT). |
| **Android 13+ permission & routing** | **Implemented & Tested** | `POST_NOTIFICATIONS` runtime request on API 33+. Single-top intent routing via `onNewIntent` with `FLAG_ACTIVITY_SINGLE_TOP` prevents duplicate activities. |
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

## 3. Subsystem Breakdown

### 3.1 Android Mobile Application
- **Language & Framework:** Kotlin 2.0 with Jetpack Compose (Declarative UI).
- **Target SDK:** Android 37 (Android 16), Compile SDK: 35, Min SDK: 26 (Android 8.0 Oreo).
- **GIS Mapping:** MapLibre Native SDK (`org.maplibre.gl:android-sdk:11.5.1`) with custom Esri World Imagery raster basemaps, OpenStreetMap vector tiles, and GeoJSON polygon boundary drawing.
- **Networking:** Retrofit 2 with OkHttp 4, HttpLoggingInterceptor, and automatic JWT bearer token attachment.
- **Bilingual Engine:** `GeoLanguageManager` providing real-time runtime language switching between English and Tamil (தமிழ்) with configuration persistence.

### 3.2 FastAPI Backend Application
- **Framework:** FastAPI 0.115 on Python 3.11 with asynchronous Uvicorn server (`0.0.0.0:8000`).
- **ORM & Data Modeling:** SQLAlchemy 2.0 with GeoAlchemy2 for spatial coordinates and PostgreSQL 18.7 backend.
- **Security:** PBKDF2-HMAC-SHA256 password hashing (OWASP-recommended 600,000 iterations), HMAC-SHA256 JWT tokens, and strict ownership validation (`get_current_user_strict`).
- **Distributed Concurrency:** PostgreSQL session-level advisory locks (`pg_try_advisory_lock(88291044)`) preventing race conditions during scheduled daily evaluation passes.

---

## 4. Agricultural Intelligence & Decision Engines

### 4.1 FAO-56 Hydrological Water Balance Engine
Calculates daily crop evapotranspiration ($ET_c$) using the single-crop coefficient approach:
$$ET_c = K_c \times ET_0$$
Where:
- $ET_0$ is reference evapotranspiration calculated via the Penman-Monteith equation using Open-Meteo radiation, temperature, wind, and humidity.
- $K_c$ is dynamic crop coefficient based on phenological stage (Initial, Vegetative, Mid-Season, Late-Season).
- Depletion balance: Tracks root-zone water depletion ($D_{r,i}$) against total available water ($TAW$) and readily available water ($RAW = p \times TAW$).

### 4.2 Weather & Spray Window Safety Engine
Evaluates real-time microclimate conditions for agrochemical and foliar nutrient spraying:
- **Wind Speed:** Optimal (3–12 km/h); High drift risk (>15 km/h); Inversion drift (<3 km/h).
- **Delta T ($\Delta T$):** Calculated from dry bulb and wet bulb temperatures. Optimal (2°C–8°C). Rapid droplet evaporation (>10°C).
- **Precipitation Probability:** Postpones spray if rain probability >40% within next 6 hours to prevent chemical wash-off.

### 4.3 Multi-Source Earth Observation Coordination
Coordinates optical multispectral imagery and SAR microwave data from:
1. **Copernicus Sentinel-2C MSI L2A (10m):** Red (B4), NIR (B8), and SWIR (B11) for Surface Reflectance NDVI and NDMI calculation with SCL cloud masking.
2. **ISRO Resourcesat-2/2A LISS-III (23.5m):** Official NRSC Bhoonidhi Open Data Access platform (`https://bhoonidhi-api.nrsc.gov.in`). Memory-mapped GeoTIFF window extraction, UTM projection, exact parcel clipping (`contains_xy`), zero-fill and 10-bit saturation exclusion, and DN-ratio NDVI/NDMI calculation.
3. **ISRO EOS-04 / RISAT-1A SAR (500m / 25m):** C-band (5.405 GHz) microwave Synthetic Aperture Radar. Dynamic STAC search retrieves real Level-3 Geo-coded Soil Moisture (`STGCSMHTD`) scene metadata. Strict scientific anti-fabrication policy returns `measured_value: null` and `data_type: UNAVAILABLE` when uncalibrated, coupling field irrigation with 10m FAO-56 hydrological water balance modeling.
4. **Archive Integrity & Caching Tier:** ZIP magic header (`PK`), CRC32 verification, SHA-256 fingerprinting, duplicate download avoidance (preventing rate-limit throttling), 30-day freshness validation, and automatic persistence to PostgreSQL `satellite_records` table.

---

## 5. Security & Network Data Flow

```mermaid
sequenceDiagram
    autonumber
    actor Farmer as Farmer Device (Android)
    participant API as FastAPI Backend (Port 8000)
    participant Auth as Auth & JWT Engine
    participant DB as PostgreSQL Database
    participant Ext as Weather / Satellite APIs

    Farmer->>API: POST /api/v1/auth/login {email, password}
    API->>DB: Query user by email
    DB-->>API: Stored PBKDF2 Hash
    API->>Auth: Verify password against PBKDF2
    Auth-->>API: Verification Success
    API->>Auth: create_access_token(user_id, email)
    Auth-->>API: Signed JWT Token
    API-->>Farmer: 200 OK {access_token, token_type: "bearer", user}

    Farmer->>API: GET /api/v1/dashboard (Bearer Token)
    API->>Auth: Validate JWT signature & expiration
    API->>DB: Query farmer fields & active advisories
    API->>Ext: Fetch current weather for field centroids
    Ext-->>API: Live NWP Temperature, Humidity, Wind
    API-->>Farmer: 200 OK {dashboard metrics, field summaries}
```
