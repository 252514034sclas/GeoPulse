# GeoPulse

**Bilingual Precision Agriculture & Geospatial Field Telemetry Platform (Android + FastAPI)**

[![Platform - Android](https://img.shields.io/badge/Android-API%2026--37-3DDC84?logo=android&logoColor=white)](https://developer.android.com/)
[![Kotlin](https://img.shields.io/badge/Kotlin-2.2.10-7F52FF?logo=kotlin&logoColor=white)](https://kotlinlang.org/)
[![Backend - FastAPI](https://img.shields.io/badge/Backend-FastAPI%20(Python%203.11%2B)-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![GIS - MapLibre](https://img.shields.io/badge/GIS-MapLibre%20Native%2011.11-396CB9?logo=maplibre&logoColor=white)](https://maplibre.org/)
[![Database - SQLite & PostgreSQL](https://img.shields.io/badge/Database-SQLite%20%7C%20PostgreSQL%2018-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![License - Pending](https://img.shields.io/badge/License-Unspecified%20(Pending)-lightgrey)](#license-status)

GeoPulse helps smallholder farmers, agronomists, and agricultural researchers monitor field parcels using satellite Earth observation, numerical weather forecasts, FAO-56 hydrological water balance modeling, agricultural land suitability validation, and bilingual English/Tamil advisories. It powers the **Android (Jetpack Compose) mobile app** in this repository and the separate **[GeoPulse-Web](https://github.com/252514034sclas/GeoPulse-Web)** React farmer web client from a shared Python FastAPI backend that runs out of the box on local SQLite or PostgreSQL 18.

[Quick Start](#quick-start) · [Architecture](#architecture) · [Screenshots](#screenshots) · [Provider Transparency](#data-sources--honesty-guarantees) · [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md)

---

## Why GeoPulse?

Climate variability, unseasonal wind squalls, and declining groundwater make daily field decisions costly for smallholder farmers:
- **Spraying in high wind or high evaporation ($\Delta T$)** causes chemical drift and crop burn.
- **Irrigating without water-balance context** wastes groundwater when rainfall is imminent or root-zone moisture is adequate.
- **Generic agricultural apps** frequently hide stale data, invent satellite metrics during cloudy monsoon periods, or lock core tooling behind cloud accounts.

**What makes GeoPulse technically interesting:**
- **Zero-fabrication contract:** Satellite indices (`NDVI`, `NDMI`), weather models, mandi feeds, and export geometry explicitly separate `OBSERVED`, `DERIVED`, `ESTIMATED`, and `UNAVAILABLE` states instead of falling back to invented values.
- **Dual-source STAC + raster processing:** Queries ESA Sentinel-2 L2A (Microsoft Planetary Computer) and ISRO NRSC Bhoonidhi catalogs with memory-mapped COG/GeoTIFF polygon windowing (`shapely`, `tifffile`, `pyproj`, `numpy`).
- **Agronomic physics engine:** Implements Penman-Monteith FAO-56 root-zone depletion, crop coefficients ($K_c$), Growing Degree Days (GDD), and Stull (2011) psychrometric $\Delta T$ spray windows.
- **No paid accounts required to start:** Keyless Open-Meteo weather, local SQLite storage, simulated FCM mode, and 145 offline CI backend tests run cleanly after cloning.

### How Farmers Use GeoPulse

1. **Draw & Validate Field Boundary:** Trace a parcel polygon over Street, Satellite, or Hybrid basemaps. GeoPulse checks ESA WorldCover, OSM building footprints, and Sentinel-2 NDVI/NDBI via `POST /api/v1/fields/validate-land` so buildings and residential plots are rejected before agronomy runs.
2. **See Daily Priorities First:** View crop-stage watering needs (distinguishing lowland paddy bund standing water from upland drip/furrow schedules), spray weather holds, and fertilizer splits in English or Tamil.
3. **Log Physical Field Checks:** Tap simple field check-ins (*standing water depth*, *soil feels dry/damp*, *recent rain*, *Soil Health Card N-P-K*) to refine model estimates immediately.
4. **Act Safely:** Inspect crop greenness history, pest scouting + non-chemical IPM first steps, and local mandi reference guides.

### Actual AI-Assisted vs. Deterministic Logic

GeoPulse does **not** use a generative LLM or black-box neural network to invent farm advice:

| Subsystem | Underlying Method | Deterministic or AI? |
|---|---|---|
| **Watering & Crop Water Use** | Penman-Monteith FAO-56 $K_c \times ET_0$, NRCS effective rainfall, soil AWC depletion, paddy stage rules | Deterministic physics & agronomy |
| **Spray Drift & Heat Caution** | Stull (2011) wet-bulb psychrometric $\Delta T$, wind gusts, rain probability | Deterministic meteorological rules |
| **Fertilizer Splits** | ICAR / TNAU basal + split rates adjusted for Soil Health Card N-P-K & soil texture | Deterministic rule engine |
| **Land Suitability & Buildings** | Multi-criteria threshold check across ESA WorldCover 10m, OSM footprints, NDVI & NDBI | Deterministic geospatial gate |
| **Natural-Language Field Summary** | `UnifiedIntelligenceService` deterministic topic router & citation composer over live field state | Template-driven structured synthesis (no external LLM) |

---

## Screenshots

Verified captures from the GeoPulse Android debug build running against the local FastAPI backend:

| Field Dashboard | Interactive GIS Map | Weather & Spray Advisory | Farm Advisories Center |
|:---:|:---:|:---:|:---:|
| ![Field Dashboard](docs/screenshots/01_dashboard_home.png) | ![GIS Satellite Map](docs/screenshots/02_gis_satellite_map.png) | ![Weather Advisory](docs/screenshots/03_field_weather.png) | ![Farm Advisories](docs/screenshots/05_farm_advisories_notifications.png) |
| *Field status, model state, and quick telemetry* | *MapLibre satellite basemap & controls* | *Open-Meteo wind/spray safety window* | *Prioritized push & rule alerts* |

<details>
<summary>More screenshots (Tamil localization, soil moisture model, mandi board, launcher icon)</summary>

| Tamil Localization (தமிழ்) | Soil Water Balance | Mandi Commodity Board | Adaptive Launcher Icon |
|:---:|:---:|:---:|:---:|
| ![Tamil Localization](docs/screenshots/04_weather_tamil_localization.png) | ![Soil Moisture](docs/screenshots/06_soil_moisture_irrigation.png) | ![Mandi Rates](docs/screenshots/07_mandi_commodity_rates.png) | ![Launcher Icon](docs/screenshots/08_android_launcher_icon.png) |

</details>

> **Media Note:** GeoPulse currently ships verified static screenshots in [docs/screenshots/](docs/screenshots). Recorded demo GIF/video footage is not yet included in the repository.

---

## Core Capabilities

- **Parcel Mapping, Land Suitability Gate & Spatial Export:** Draw polygons on MapLibre Native satellite basemaps, verify agricultural suitability against ESA WorldCover + OSM building footprints + Sentinel-2 NDVI/NDBI (`POST /api/v1/fields/validate-land`), inspect parcel geometry, and export valid GeoJSON (`"geometry": null` explicitly emitted when a parcel has no polygon) via Android `FileProvider` sharing.
- **Unified Farmer Intelligence & Agronomy:** Stage-aware FAO-56 water balance (with paddy rice standing-water vs. upland checks), ICAR/TNAU fertilizer split schedules, IPM-first pest guides, Soil Health Card overrides, and farmer observation check-ins (`GET /api/v1/intelligence/unified/{field_id}`).
- **Meteorology & Spray Safety:** Hourly forecasts via Open-Meteo NWP paired with wind-gust, rain-postponement, and $\Delta T$ drift checks.
- **Hydrology & Phenology:** Daily crop evapotranspiration ($ET_c$), depletion modeling, and GDD tracking (explicitly labeled as physical model estimates, not in-situ soil probes or guaranteed yield forecasts).
- **Bilingual Advisories & Push Notifications:** Dual English and Tamil alerts across 5 Android notification channels (`geopulse_critical`, `geopulse_weather`, `geopulse_irrigation`, `geopulse_crop_health`, `geopulse_agronomy`), backed by PostgreSQL advisory locking (`pg_try_advisory_lock`) in production mode.
- **Honest Degradation on Secondary Screens:** Missing yield inputs, unavailable soil measurements, empty exports, and unconfigured password-reset email (`DELIVERY_UNAVAILABLE`) surface explicit states rather than synthetic defaults.

---

## Architecture

```mermaid
flowchart LR
    subgraph Android ["Android Client (Kotlin 2.2 · Compose · MapLibre 11.11)"]
        UI["30 Compose Screens & GeoComponents"]
        Map["MapLibre Native GIS Engine"]
        Lang["GeoLanguageManager (EN / TA)"]
        Net["Retrofit 2 + OkHttp 4 Client"]
    end

    subgraph Backend ["FastAPI Backend (Python 3.11+ · Port 8000)"]
        API["REST API & Auth (PBKDF2 / HS256 JWT)"]
        Sched["Asyncio Advisory Scheduler (IST)"]
        Agro["FAO-56, GDD & Spray Risk Engines"]
        Raster["STAC Discovery & GeoTIFF Processor"]
    end

    DB[("SQLite (Dev) / PostgreSQL 18 (Prod)")]
    Ext["Open-Meteo (Keyless) · Sentinel-2 STAC (Keyless) · Optional Bhoonidhi / AGMARKNET / FCM"]

    UI --> Map
    UI --> Lang
    UI --> Net
    Net -- "JSON / JWT" --> API
    API --> Agro
    API --> Raster
    Sched --> Agro
    API --> DB
    Sched --> DB
    Agro --> Ext
    Raster --> Ext
```

Deep component documentation lives in [docs/architecture/SYSTEM_ARCHITECTURE.md](docs/architecture/SYSTEM_ARCHITECTURE.md), [docs/api/API_REFERENCE.md](docs/api/API_REFERENCE.md), and [docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md).

---

## Technology Stack

| Layer | Technologies Used |
|---|---|
| **Android App** | Kotlin `2.2.10`, Jetpack Compose BOM `2026.02.01`, Material 3, MapLibre Native `11.11.0`, Retrofit `2.11.0`, OkHttp `4.12.0`, Firebase BoM `33.12.0` (`minSdk 26`, `compileSdk`/`targetSdk 37`, AGP `9.4.1`) |
| **Backend API** | Python `3.11+`, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy `2.0`, Alembic, `httpx`, `psycopg2-binary` |
| **Geospatial & Raster** | `shapely`, `numpy`, `tifffile`, `pyproj`, `pillow` |
| **Auth & Security** | PBKDF2-HMAC-SHA256 (`600,000` rounds), HMAC-SHA256 JWT (requires generated `SECRET_KEY` — blank/example keys fail startup safely), sliding-window rate limiting |
| **Databases** | Zero-setup local SQLite (default `.env` quick start) or PostgreSQL `18` (`scram-sha-256` recommended) |

---

## Quick Start

GeoPulse is designed so new contributors can run the backend, build the Android app, and execute offline unit tests **without registering any third-party cloud keys**.

### 1. Start the Backend (Windows / macOS / Linux)

```bash
git clone https://github.com/252514034sclas/GeoPulse.git
cd GeoPulse/backend

# Create & activate virtual environment
# Windows (PowerShell): python -m venv venv && .\venv\Scripts\Activate.ps1
# macOS / Linux:        python3 -m venv venv && source venv/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

Create your local `backend/.env` (never committed; excluded in `.gitignore`) and generate a unique `SECRET_KEY`:

```bash
# Windows: copy .env.example .env
# macOS / Linux: cp .env.example .env

python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Paste that output into `SECRET_KEY=` in `backend/.env`. Leave `DATABASE_URL=sqlite:///./geopulse.db` as-is for zero-setup SQLite, then launch FastAPI:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Verify at [http://localhost:8000/health](http://localhost:8000/health) or explore routes in Swagger UI at [http://localhost:8000/docs](http://localhost:8000/docs). Register a fresh farmer account via `POST /api/v1/auth/register` or directly in the Android app.

> **PostgreSQL 18 Users:** See [docs/setup/BACKEND_SETUP.md](docs/setup/BACKEND_SETUP.md) for `scram-sha-256` configuration and `alembic upgrade head`. Never reuse development credentials shown in historical docs or commits.

### 2. Build & Run the Android App

- **Requirements:** Android Studio with **SDK Platform 37** (`API 37`), **Java 17+** (Android Studio's bundled JetBrains Runtime `jbr` works out of the box), and Gradle Wrapper (`.\gradlew.bat` on Windows, `./gradlew` on macOS/Linux).
- Open the root `GeoPulse/` folder in Android Studio and wait for Gradle sync, or test via terminal:

```bash
# Windows (PowerShell, if JAVA_HOME is not set):
# $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"; $env:Path = "$env:JAVA_HOME\bin;$env:Path"
.\gradlew.bat testDebugUnitTest lintDebug assembleDebug --no-daemon

# macOS / Linux:
./gradlew testDebugUnitTest lintDebug assembleDebug --no-daemon
```

- **Emulator networking:** Android Emulator reaches the host backend automatically at `http://10.0.2.2:8000/`.
- **Physical phone over USB:** Run `adb reverse tcp:8000 tcp:8000` and configure `http://127.0.0.1:8000/` in app settings (or use your host LAN IP over shared Wi-Fi).

### 3. Companion Web Client (`GeoPulse-Web`)

The farmer-facing React + TypeScript website lives in its own dedicated repository: **[https://github.com/252514034sclas/GeoPulse-Web](https://github.com/252514034sclas/GeoPulse-Web)**.

It shares this exact FastAPI backend, PostgreSQL/SQLite database, JWT authentication, Agricultural Land Suitability validation (`POST /api/v1/fields/validate-land`), and Unified Field Intelligence engine (`GET /api/v1/intelligence/unified/{field_id}`). Configure `CORS_ALLOWED_ORIGINS` in `backend/.env` with your website origin (never `*` in production).

---

## Data Sources & Honesty Guarantees

| Provider / Capability | API Key Required? | Behavior Without Credentials | Verified Status & Caveats |
|---|---|---|---|
| **Open-Meteo Weather (NWP)** | No (keyless) | Live forecast/archive active | Live NWP model data (CC BY 4.0 attribution; commercial use requires an Open-Meteo license) |
| **Copernicus Sentinel-2 L2A (Planetary Computer STAC)** | No (keyless STAC) | Live metadata & COG raster windowing | Requires cloud-free passes; falls back to `UNAVAILABLE` / FAO-56 estimate when occluded |
| **ISRO / NRSC Bhoonidhi STAC** | Optional (`BHOONIDHI_*`) | Reports `NOT_CONFIGURED` | EOS-04 SAR soil moisture remains `NOT_IMPLEMENTED` (`measured_value: null`) |
| **AGMARKNET / `data.gov.in` Mandi Feed** | Optional (`DATA_GOV_IN_API_KEY`) | `/api/v1/mandi/prices` returns `UNAVAILABLE` (`[]`) | No historical benchmark sample rows or trends are fabricated |
| **Firebase Cloud Messaging (HTTP v1)** | Optional (`FIREBASE_CREDENTIALS*`) | Backend defaults cleanly to `SIMULATION_MODE` | Android `google-services.json` targets `com-geopulse-app-1b5ef`; genuine HTTP v1 delivery verified on `emulator-5554` when service-account JSON is set locally; physical fleet rollout pending |
| **Password Reset Email (SMTP)** | Optional | Returns `DELIVERY_UNAVAILABLE` | Never fabricates sent confirmation |

For full methodology and limitations, see [docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md) and [project-context/KNOWN_ISSUES.md](project-context/KNOWN_ISSUES.md).

---

## Verified Test Results

All checks below reflect directly observed runs in this workspace (see [docs/testing/TESTING_AND_VALIDATION.md](docs/testing/TESTING_AND_VALIDATION.md) for exact command details):

| Check | Scope & Environment | Latest Observed Result |
|---|---|---|
| **Backend Syntax** | `python -m compileall -q backend/` | Exit `0` |
| **CI Backend Suite (`backend.yml`)** | 14 `unittest` modules (`backend.yml`) | **`145/145` passed (`OK`)** |
| **Full Backend Suite** | 16 `unittest` modules against local PostgreSQL 18 + `.env` | **`162/162` passed** (`0` failures, `0` skipped) |
| **Live API Domain Check** | `python test_api.py` against local Uvicorn | **`24/24` domain checks passed** |
| **Android JVM Unit Tests** | `./gradlew testDebugUnitTest` (6 suites) | **`34/34` passed** (`0` failures, `0` skipped) |
| **Android Lint** | `./gradlew lintDebug` | **`0` errors** (`216` warnings) |

---

## Current Limitations

- **Model Estimates vs. Field Sensors:** Soil moisture and irrigation quantities default to weather/soil balance estimates unless an IoT sensor reading or farmer observation is logged (`USER_REPORTED`).
- **Cloud Occlusion on Optical Imagery:** Sentinel-2 L2A scenes cannot penetrate thick monsoon cloud cover; GeoPulse explicitly reports `UNAVAILABLE` / waiting for clear sky instead of substituting stale values.
- **SAR Soil Moisture (`EOS-04`):** Bhoonidhi catalogue discovery works when credentials are supplied, while quantitative SAR soil moisture inversion remains `NOT_IMPLEMENTED`.
- **Crop Advisory Coverage:** Structured stage/variety/IPM guides currently cover Maize/Corn, Soybean, Paddy/Rice, Wheat, Cotton, Groundnut, and Sugarcane; other crops show general scouting guidance and KVK helpline referral (`1800-180-1551`).
- **Live Market Quotes & Password Reset Email:** Depend on optional `DATA_GOV_IN_API_KEY` and `SMTP_*` server credentials; when absent, endpoints report `UNAVAILABLE` / `DELIVERY_UNAVAILABLE` rather than faking results.
- **Public Deployment & License:** No pre-built APK is currently hosted on GitHub Releases, `GeoPulse-Web` is maintained in its separate repo (pending public HTTPS hosting), and no `LICENSE` file has been selected yet.

---

## Releases & Build Artifacts

- Tag `v1.0.0-rc1` exists in Git as an immutable baseline (`2083d56afe126cc6d5182013f7c388b1cd5599ac`).
- **No public pre-built APK is currently published on [GitHub Releases](https://github.com/252514034sclas/GeoPulse/releases).** Automated APK distribution via [.github/workflows/release-publish.yml](.github/workflows/release-publish.yml) activates once maintainers publish a tagged release with repository signing secrets.
- Contributors can build a local debug APK anytime with `./gradlew assembleDebug` (output: `app/build/outputs/apk/debug/app-debug.apk`).

---

## Contributing

Contributions are welcome worldwide across Android (Kotlin/Compose), Python/FastAPI, geospatial data/GIS, remote sensing, documentation, testing, localization, and agronomy validation.

- **English is all you need** to contribute to code, tests, docs, issues, and PRs. Tamil localization improvements are welcome, never required.
- Read [CONTRIBUTING.md](CONTRIBUTING.md) for environment setup, architecture ownership, branch naming, PR checklist, and our zero-secrets rules.
- Explore the public priorities in [ROADMAP.md](ROADMAP.md), report issues using [Issue Templates](.github/ISSUE_TEMPLATE/config.yml), or check [SUPPORT.md](SUPPORT.md) if you need help getting started.
- Please follow our [Code of Conduct](CODE_OF_CONDUCT.md) and review [SECURITY.md](SECURITY.md) before reporting vulnerabilities.

---

## Documentation Index

- **Setup:** [Android Setup](docs/setup/ANDROID_SETUP.md) · [Backend Setup](docs/setup/BACKEND_SETUP.md) · [Environment Variables](docs/setup/ENVIRONMENT_CONFIGURATION.md) · [Local Workflow](docs/setup/LOCAL_DEVELOPMENT.md)
- **Engineering:** [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) · [Agronomic Prediction Engine](docs/architecture/AGRICULTURAL_PREDICTION_ENGINE.md) · [API Reference](docs/api/API_REFERENCE.md)
- **Science & Validation:** [Satellite Methodology](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md) · [Bhoonidhi Guide](docs/satellite-data/BHOONIDHI_SETUP_GUIDE.md) · [Testing & Validation](docs/testing/TESTING_AND_VALIDATION.md)
- **Community & Governance:** [Contributing](CONTRIBUTING.md) · [Roadmap](ROADMAP.md) · [Code of Conduct](CODE_OF_CONDUCT.md) · [Security Policy](SECURITY.md) · [Support](SUPPORT.md) · [Citation](CITATION.cff)

---

## License Status

No `LICENSE` file is currently present in this repository, so no open-source reuse or redistribution license has been granted yet. License selection (along with third-party data/map attribution notices such as Open-Meteo CC BY 4.0 and MapLibre/Esri imagery terms) is pending explicit authorization by the repository owner.
