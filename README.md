# GeoPulse — AI-Powered Precision Agriculture Platform

[![Platform - Android](https://img.shields.io/badge/Platform-Android%208.0%2B-3DDC84?logo=android&logoColor=white)](https://developer.android.com/)
[![Backend - FastAPI](https://img.shields.io/badge/Backend-FastAPI%20Python-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Database - SQLite and PostgreSQL](https://img.shields.io/badge/Database-SQLite%20%7C%20PostgreSQL-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![GIS - MapLibre](https://img.shields.io/badge/GIS-MapLibre%20Native-000000?logo=maplibre&logoColor=white)](https://maplibre.org/)
[![Releases - APK](https://img.shields.io/badge/Releases-Download%20APK-brightgreen?logo=github)](https://github.com/252514034sclas/GeoPulse/releases)
[![License - Unspecified](https://img.shields.io/badge/License-Unspecified-lightgrey.svg)](#14-license)

> **GeoPulse** is an AI-powered precision agriculture and climate-smart farming platform engineered to assist smallholder and commercial farmers in South India. The system unites high-resolution multispectral satellite data, Open-Meteo numerical weather predictions (NWP), FAO-56 hydrological water balance modeling, and intelligent bilingual push advisories into an Android application (Kotlin & Jetpack Compose).

---

## 1. Problem Statement & Project Objectives

Smallholder farmers across Tamil Nadu and the Cauvery Delta face escalating climate volatility, unseasonal rainfall squalls, rising input costs, and declining groundwater tables. Critical agronomic decisions—such as foliar nutrient spraying, irrigation scheduling, and pest intervention—are frequently conducted without microclimate verification, leading to chemical drift, wash-off, and yield loss.

**GeoPulse addresses these challenges by:**
1. **Precision Field Boundary Monitoring:** Allowing farmers to draw and save field boundary parcels on MapLibre satellite basemaps.
2. **FAO-56 Irrigation Scheduling:** Calculating daily crop evapotranspiration ($ET_c$) and root-zone water depletion to prevent over-irrigation.
3. **Microclimate Spray Windows:** Evaluating wind squalls, Delta T ($\Delta T$), and rain probability to calculate safe spraying hours.
4. **Bilingual Advisory Intelligence:** Generating field-specific recommendations in **Tamil (தமிழ்)** and **English**.

---

## 2. Notification Subsystem Verification Status

In accordance with the November 30, 2026 notification delivery closure audit and real FCM push integration mission, the exact status of the notification and scheduler subsystem is documented below:

> [!NOTE]
> **Previously Reported Test Results:** The project evaluation notes recorded **118 backend tests** and **28 Android unit tests** passing at that time. These are historical results, not a claim that the current repository revision has been rerun:
> - **Backend Notification Suites (42 tests):** `test_fcm_real_integration.py` (7 tests: 5 channels, multicast, multi-device delivery, stale token deactivation, truthful status, 7 bilingual rules), `test_production_delivery_closure.py` (8 tests: restart recovery, advisory lock concurrency, quiet hours bypass), `test_fcm_notifications.py` (7 tests: token lifecycle, preferences, anti-IDOR, read tracking), and `test_notification_audit.py` (20 tests: decision engine rules and deduplication).
> - **Backend Weather Accuracy Suite (20 tests):** `test_weather_accuracy_audit.py` (20 tests).
> - **Backend Satellite & AI Prediction Suites (56 tests):** `test_complete_satellite_pipeline.py` (19 tests), `test_agricultural_prediction_engine.py` (15 tests), `test_satellite_p0_fixes.py` (15 tests), and `test_intelligence_endpoints_live.py` (7 tests).
> - **Android Unit Test Suite (28 tests):** `./gradlew testDebugUnitTest` (28 tests: gestures, localization, navigation, field security).

> [!IMPORTANT]
> **Firebase Configuration Disclosure:** The committed `app/google-services.json` contains a development template (`geopulseDummyKey2026SecureLocalDevOnly`) strictly required to satisfy the Gradle Google Services build plugin. It is **NOT** connected to an active production Firebase project and is **NOT** production-ready. Furthermore, the backend operates in local `SIMULATION_MODE` because no production Google Service Account key is configured in the environment. Genuine FCM HTTP v1 delivery is fully wired in `fcm_service.py` and activates automatically when credentials (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) are provided.

| Capability | Correct Status | Operational Reality |
|---|---|---|
| **Weather decision generation** | **Implemented & Tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water stress, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil and English advisories** | **Implemented & Tested** | Decision engine outputs dual-language advisories answering the 4 farmer questions: What to do, When to do it, Why to do it, and Consequence of ignoring. |
| **Android notification channels** | **Implemented & Tested** | 5 exact channels configured: `geopulse_critical` (IMPORTANCE_HIGH), `geopulse_weather` (IMPORTANCE_HIGH), `geopulse_irrigation` (IMPORTANCE_DEFAULT), `geopulse_crop_health` (IMPORTANCE_DEFAULT), and `geopulse_agronomy` (IMPORTANCE_DEFAULT). |
| **Android 13+ permission & routing** | **Implemented & Tested** | `POST_NOTIFICATIONS` runtime check in `MainActivity` and `Screen7Activity`. Single-top intent routing via `onNewIntent` and `FLAG_ACTIVITY_SINGLE_TOP` prevents duplicate activities. |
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

## 3. General Platform Feature Verification Matrix

| Feature / Subsystem | Implementation Status | Verification Evidence | Operational Details |
|---|---|---|---|
| **Android Application** | **Implemented & Verified** | 28 automated unit tests passed | 30 Compose screens; MapLibre native GIS; bilingual engine |
| **Field Management** | **Implemented & Verified** | Live API & PostgreSQL tests | GeoJSON parcel boundary storage; centroid Shoelace calculation |
| **Weather & Spray Safety** | **Implemented & Verified** | 20 weather tests passed | Open-Meteo live NWP ingestion; spray drift risk evaluation |
| **FAO-56 Hydrology** | **Implemented & Verified** | Live endpoint returns 200 OK | Penman-Monteith ET0 modeling & phenological Kc water balance |
| **Bilingual Localization** | **Implemented & Verified** | String bundle tests pass | English and Tamil localization is implemented; coverage varies by screen and is not claimed as complete |
| **In-App Advisories** | **Implemented & Verified** | Verified on emulator UI | Screen 10 Alert Center renders Tamil & English field advisories |
| **Satellite STAC Discovery** | **Partially Verified** | STAC API returns scene metadata | Genuine ESA metadata; spectral indices use Field 1 cache |
| **Physical Device Testing** | **Limited smoke test only** | Historical OPPO CPH2761 test; full current end-to-end physical-device acceptance is not verified |

---

## 4. Technology Stack

```
Mobile Client (Android):
├── Language: Kotlin 2.2.10
├── UI Toolkit: Jetpack Compose & Material Design 3
├── GIS Mapping: MapLibre Native SDK (v11.11.0)
├── Networking: Retrofit 2, OkHttp 4, Gson
└── Architecture: MVVM with Repository Pattern

Backend Core:
├── Framework: FastAPI 0.115 (Python 3.11 asynchronous)
├── ORM & Spatial: SQLAlchemy 2.0, GeoAlchemy2, Shapely
├── Database: PostgreSQL 18.7 with PostGIS 3.5 (or local SQLite for dev)
├── Security: PBKDF2-HMAC-SHA256 (600,000 rounds), HMAC-SHA256 JWT
└── Concurrency: PostgreSQL distributed advisory locks (pg_try_advisory_lock)

External Data Providers:
├── Weather: Open-Meteo High-Resolution NWP (ECMWF / GFS)
├── Satellites: ESA Copernicus Sentinel-2C L2A & ISRO Bhoonidhi STAC
└── Commodity Markets: Agmarknet & Data.gov.in API
```

---

## 5. Repository Project Structure

```
GeoPulse/
├── app/                                  # Android Application (Kotlin + Jetpack Compose)
│   ├── src/main/java/com/geopulse/app/
│   │   ├── MainActivity.kt               # Main entry point & runtime permission routing
│   │   ├── GeoComponents.kt              # Core Compose UI components & 30 farm screens
│   │   ├── Screen1Activity.kt...         # Dedicated Activity controllers for key workflows
│   │   ├── network/                      # Retrofit REST API client, services & DTO models
│   │   │   ├── ApiClient.kt              # Retrofit & OkHttp client with auth interceptor
│   │   │   ├── GeoPulseApiService.kt     # Retrofit endpoint declarations
│   │   │   ├── GeoPulseRepository.kt     # Repository pattern data layer
│   │   │   └── NetworkModels.kt          # Serialized network data transfer objects
│   │   ├── notifications/                # Firebase Cloud Messaging & notification channels
│   │   ├── map/                          # MapLibre native GIS map components & basemaps
│   │   │   └── MapLibreGisMap.kt         # Vector/raster basemap rendering & polygon layer
│   │   ├── ui/premium/                   # Modern Material 3 dashboard & telemetry cards
│   │   └── util/                         # GeoLanguageManager (Tamil/English localization)
│   ├── src/main/res/                     # Drawables, layouts, vector assets & security configs
│   └── src/test/                         # Android automated unit tests (28 tests)
│
├── backend/                              # Python FastAPI REST API Backend
│   ├── main.py                           # FastAPI application entry point & 61 route handlers
│   ├── database.py                       # SQLAlchemy engine, session maker & connection pool
│   ├── models.py                         # SQLAlchemy ORM models (Fields, Satellite, Alerts)
│   ├── schemas.py                        # Pydantic request/response validation schemas
│   ├── adapters/                         # External satellite & climate provider adapters
│   │   ├── isro_bhoonidhi_adapter.py     # Official ISRO / NRSC Bhoonidhi STAC adapter
│   │   ├── copernicus_adapter.py         # ESA Copernicus Data Space Sentinel-2 adapter
│   │   └── nasa_power_adapter.py         # NASA POWER agroclimatology adapter
│   ├── services/                         # Core agronomic intelligence & prediction engines
│   │   ├── agricultural_decision_engine.py   # 7-rule bilingual advisory engine
│   │   ├── agricultural_prediction_engine.py # FAO-56, GDD thermal time & spray safety
│   │   ├── multi_source_satellite_service.py # Dual-source satellite evaluator
│   │   ├── bhoonidhi_raster_service.py       # LISS-III GeoTIFF windowing & DN ratios
│   │   ├── fcm_service.py                    # Firebase Cloud Messaging HTTP v1 client
│   │   └── notification_scheduler.py         # In-process asyncio advisory scheduler
│   ├── requirements.txt                  # Python package dependencies
│   ├── .env.example                      # Environment variables template
│   └── test_*.py                         # Comprehensive backend test suites (161 tests)
│
├── docs/                                 # Technical Architecture & Developer Guides
│   ├── api/                              # REST API reference documentation
│   ├── architecture/                     # System architecture & decision engine designs
│   ├── evaluation/                       # December 2 evaluation & viva checklist
│   ├── satellite-data/                   # Remote sensing methodology & Bhoonidhi setup guide
│   ├── screenshots/                      # 8 verified application runtime screenshots
│   ├── setup/                            # Step-by-step Android, Backend & Local dev guides
│   └── testing/                          # Testing & validation documentation
│
├── project-context/                      # Authoritative Project Status & Issue Registers
│   ├── CURRENT_PROJECT_STATUS.md         # Single authoritative source of truth (v2.5.0)
│   └── KNOWN_ISSUES.md                   # Comprehensive scientific & runtime issue register
│
├── CONTRIBUTING.md                       # Contributor guide for first-time open-source devs
└── README.md                             # Project landing page & quick start documentation
```

---

## 6. System Architecture

```mermaid
flowchart TD
    subgraph Client ["Android Mobile Client"]
        ComposeUI["Jetpack Compose UI (30 Screens)"]
        MapEngine["MapLibre Native GIS Engine"]
        LanguageMgr["GeoLanguageManager (EN / TA)"]
        NetClient["Retrofit2 / OkHttp4 Client"]
    end

    subgraph Backend ["FastAPI Backend (Port 8000)"]
        APIRouter["FastAPI Endpoints (61 Routes)"]
        AuthModule["Auth & Rate Limiter (PBKDF2 / JWT)"]
        Scheduler["Asyncio Timer Daemon (Asia/Kolkata)"]
        
        subgraph Engines ["Agronomic Decision Subsystem"]
            IrrigationEng["FAO-56 Irrigation Engine"]
            WeatherEng["Weather & Spray Risk Engine"]
            DecisionRules["7-Rule Advisory Engine"]
        end
    end

    subgraph Database ["Data Persistence"]
        Postgres[("PostgreSQL 18.7 + PostGIS (15 Tables)")]
    end

    subgraph External ["External Services"]
        NWP["Open-Meteo Weather API"]
        STAC["Planetary Computer / Bhoonidhi STAC"]
    end

    ComposeUI --> MapEngine
    ComposeUI --> LanguageMgr
    ComposeUI --> NetClient
    NetClient -- "REST / JWT" --> APIRouter
    APIRouter --> AuthModule
    APIRouter --> Engines
    Scheduler --> DecisionRules
    Engines --> Postgres
    WeatherEng --> NWP
    APIRouter --> STAC
```

---

## 7. Application Screenshots

The screenshots below illustrate genuine runtime execution captured from the application:

| Main Dashboard | Interactive GIS Map (Fullscreen) | Weather & Spray Window |
|:---:|:---:|:---:|
| ![Main Dashboard](docs/screenshots/01_dashboard_home.png) | ![GIS Satellite Map](docs/screenshots/02_gis_satellite_map.png) | ![Field Weather](docs/screenshots/03_field_weather.png) |
| *Unified farm metrics & crop condition* | *Edge-to-edge MapLibre satellite GIS* | *Hourly forecast & spray drift safety* |

| Tamil Localization | In-App Alert Center | Soil Moisture & Hydration |
|:---:|:---:|:---:|
| ![Tamil Weather](docs/screenshots/04_weather_tamil_localization.png) | ![Alert Center](docs/screenshots/05_farm_advisories_notifications.png) | ![Soil Moisture](docs/screenshots/06_soil_moisture_irrigation.png) |
| *Full Tamil (தமிழ்) translation* | *Bilingual agricultural advisories* | *FAO-56 root depletion balance* |

| Mandi Commodity Rates | Production Launcher Icon |
|:---:|:---:|
| ![Mandi Rates](docs/screenshots/07_mandi_commodity_rates.png) | ![Launcher Icon](docs/screenshots/08_android_launcher_icon.png) |
| *Mandi prices appear only when verified live data is available* | *Adaptive launcher icon* |

---

## 8. Download & Releases (Official Android APK)

GeoPulse provides pre-built, production-signed Android APK binaries for farmers, field officers, agronomists, and developers. Every release artifact is automatically compiled, cryptographically signed, verified, and published through GitHub Actions.

### 8.1 Official Release Channels

| Channel | Direct Link | Description | Target Audience |
|---|---|---|---|
| **Latest Release (APK)** | [**Download Latest APK**](https://github.com/252514034sclas/GeoPulse/releases/latest) | Official stable Android release package (`GeoPulse-v*.apk`) | Farmers & General Users |
| **All Releases & History** | [**Browse All Releases**](https://github.com/252514034sclas/GeoPulse/releases) | Full repository of current and historical version releases | Maintainers & Auditors |
| **Git Release Tags** | [**View Release Tags**](https://github.com/252514034sclas/GeoPulse/tags) | Semantic version tags linked to exact Git commit trees | Developers |
| **Changelog** | [**CHANGELOG.md**](CHANGELOG.md) | Detailed version history, new features, bug fixes, and security patches | All Users |

---

### 8.2 System Requirements

- **Operating System:** Android 8.0 Oreo (API level 26) or higher.
- **Target Platform:** Android 16 (API level 37) with modern Material Design 3.
- **Architectures:** Universal multi-architecture build (`arm64-v8a`, `armeabi-v7a`, `x86_64`).
- **Permissions Required:** 
  - Location (`ACCESS_FINE_LOCATION`, `ACCESS_COARSE_LOCATION`) — for field parcel geofencing and microclimate coordinates.
  - Notifications (`POST_NOTIFICATIONS` on Android 13+) — for critical weather squall and irrigation advisories.
  - Network (`INTERNET`, `ACCESS_NETWORK_STATE`) — for satellite STAC metadata and Open-Meteo NWP synchronization.

---

### 8.3 Step-by-Step Android Sideloading Instructions

Because GeoPulse is distributed directly via GitHub Releases as an APK package, follow these straightforward steps to install it on your Android phone or tablet:

1. **Download the APK:**
   - On your Android device, open Chrome (or any mobile browser) and navigate to the [**GeoPulse Latest Release**](https://github.com/252514034sclas/GeoPulse/releases/latest).
   - Under the **Assets** accordion at the bottom of the release, tap `GeoPulse-vX.Y.Z.apk` to download the package.
2. **Open the Downloaded File:**
   - Pull down your notification shade and tap the download completion banner, or open your device's **Files / Downloads** app and tap the APK file.
3. **Allow Installation from Unknown Sources:**
   - If prompted: *"For your security, your phone is not allowed to install unknown apps from this source"*:
     - Tap **Settings** in the dialog prompt.
     - Toggle **Allow from this source** (or *Install unknown apps*) to **ON**.
     - Press the back button to return to the package installer.
4. **Complete Installation:**
   - Tap **Install**. Once finished, tap **Open** to launch GeoPulse.
   - Grant Location and Notification permissions when prompted to enable real-time field weather alerts.

---

### 8.4 Cryptographic Checksum & Signature Verification

To guarantee that your downloaded APK has not been modified or corrupted in transit, verify its cryptographic SHA-256 hash against the official `.sha256` checksum published alongside the release:

- **Windows (PowerShell):**
  ```powershell
  Get-FileHash -Algorithm SHA256 .\GeoPulse-v1.1.0.apk
  ```
- **macOS / Linux (Bash/Zsh):**
  ```bash
  sha256sum GeoPulse-v1.1.0.apk
  ```

Compare the computed hash string with the value in `GeoPulse-vX.Y.Z.apk.sha256`. They must match exactly.

#### Official Signing Certificate Details
All official GeoPulse APKs are signed with the dedicated GeoPulse production release key using Android APK Signature Scheme v2/v3:
- **Owner:** `CN=GeoPulse Production Release, OU=Agricultural Engineering, O=GeoPulse Technologies, L=Chennai, ST=Tamil Nadu, C=IN`
- **Certificate SHA-256 Fingerprint:** `464070a93c24bfd9bf67f4b6e9f777cf470aec4009ea3c710c3d8e8f849f8143`

---

### 8.5 Security Notice

> [!CAUTION]
> **Official Distribution Only:** Only download and install GeoPulse APKs from the official GitHub repository releases page (`https://github.com/252514034sclas/GeoPulse/releases`). GeoPulse Technologies does **NOT** distribute binaries through third-party APK aggregator websites, unverified Telegram channels, or mirror links. Official releases will always be accompanied by verified SHA-256 checksums and signed with the official certificate above.

---

## 9. Quick Start & Contributor Setup Guide

GeoPulse can be run locally in minutes. The backend supports **zero-configuration local SQLite** for fast setup, as well as **PostgreSQL 18** for full production capability.

### 9.1 Prerequisites

Before getting started, ensure you have the following installed on your machine:

| Component | Minimum Version | Recommended Tool / Notes |
|---|---|---|
| **Python** | 3.11+ | Python 3.11 with `pip` and `venv` |
| **Java JDK** | JDK 17 | OpenJDK 17 or Android Studio bundled JetBrains Runtime (`jbr`) |
| **Android Studio** | Compatible Android Studio release | Android SDK Platform 37 & Command-line Tools |
| **Database** | SQLite (built-in) or PostgreSQL 18+ | SQLite requires zero installation; PostgreSQL is recommended for GIS |
| **Git** | 2.30+ | For version control and submitting pull requests |

---

### 9.2 Backend Setup (Python FastAPI)

1. **Clone the repository:**
   ```bash
   git clone https://github.com/252514034sclas/GeoPulse.git
   cd GeoPulse/backend
   ```

2. **Create and activate a virtual environment:**
   - **Windows (PowerShell):**
     ```powershell
     python -m venv venv
     .\venv\Scripts\Activate.ps1
     ```
   - **Windows (Command Prompt):**
     ```cmd
     python -m venv venv
     venv\Scripts\activate.bat
     ```
   - **macOS / Linux (Bash/Zsh):**
     ```bash
     python3 -m venv venv
     source venv/bin/activate
     ```

3. **Install dependencies:**
   ```bash
   pip install --upgrade pip
   pip install -r requirements.txt
   ```

4. **Configure your environment variables:**
   Copy the example template to create your local `.env`:
   - **Windows:** `copy .env.example .env`
   - **macOS / Linux:** `cp .env.example .env`

   Generate a unique JWT signing key and place it in `SECRET_KEY` in your local `.env` file:
   ```bash
   python -c "import secrets; print(secrets.token_urlsafe(48))"
   ```
   The API intentionally refuses to start with a blank or example signing key.

   > [!TIP]
   > For quick local development without installing PostgreSQL, leave `DATABASE_URL=sqlite:///./geopulse.db` in `.env`. The database will be created automatically on startup!

5. **Start the FastAPI backend server:**
   ```bash
   python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
   ```

6. **Verify the server is running:**
   Open your browser or run:
   ```bash
   curl http://localhost:8000/health
   ```
   - Interactive OpenAPI Swagger UI: [http://localhost:8000/docs](http://localhost:8000/docs)
   - Alternative ReDoc documentation: [http://localhost:8000/redoc](http://localhost:8000/redoc)

7. **Run backend automated tests:**
   ```bash
   python -m unittest test_bhoonidhi_integration.py test_production_delivery_closure.py test_weather_accuracy_audit.py
   ```

---

### 9.3 Android Application Setup (Kotlin & Compose)

1. **Open the project in Android Studio:**
   - Launch Android Studio.
   - Select **Open** and choose the root `GeoPulse/` folder.
   - Wait for Gradle to finish syncing dependencies.

2. **Verify Java 17 configuration:**
   - In Android Studio, open **Settings / Preferences** (`Ctrl + Alt + S` or `Cmd + ,`).
   - Navigate to **Build, Execution, Deployment -> Build Tools -> Gradle**.
   - Verify that **Gradle JDK** is set to **JDK 17** (or bundled `jbr-17`).

3. **Run Android unit tests:**
   - **Windows:** `.\gradlew.bat testDebugUnitTest`
   - **macOS / Linux:** `./gradlew testDebugUnitTest`

4. **Launch on an Emulator or Device:**
   - Select your target device (e.g. `Pixel 10 Pro` AVD or physical phone).
   - Click **Run** (`Shift + F10`).

5. **Connecting Android to your local backend:**
   - **On Android Emulator:** The emulator automatically reaches your host PC backend at `http://10.0.2.2:8000`.
   - **On Physical Phone via USB:** Enable USB debugging and forward port 8000:
     ```bash
     adb reverse tcp:8000 tcp:8000
     ```
     The app can then connect to `http://127.0.0.1:8000`.
   - **On Physical Phone via Wi-Fi:** Open the GeoPulse app -> go to Settings -> set Host IP to your computer's LAN IP address (e.g. `http://192.168.1.50:8000/`).

---

## 10. Contributing to GeoPulse

We welcome contributions from developers, researchers, technical writers, and precision agriculture enthusiasts around the world!

Whether you are fixing a bug, adding a new test, improving documentation, or proposing an agricultural feature, we encourage your help.

- Read our **[Contributing Guide](CONTRIBUTING.md)** for coding standards, pull request workflows, and local testing instructions.
- Check out issues tagged **`good first issue`** to get started with beginner-friendly tasks.
- If you find a bug or documentation gap, please open an issue describing the problem and expected behavior.

---

## 11. Comprehensive Documentation Directory

- [Changelog & Version History](CHANGELOG.md) — Comprehensive log of notable changes, additions, fixes, and security updates.
- [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) — Technical component breakdown and sequence diagrams.
- [API Reference](docs/api/API_REFERENCE.md) — Documentation of all 61 endpoints, request/response schemas, and auth.
- [ISRO Bhoonidhi Setup Guide](docs/satellite-data/BHOONIDHI_SETUP_GUIDE.md) — Official NRSC Bhoonidhi setup, STAC search, GeoTIFF processing, and EOS-04 SAR.
- [Satellite Data Methodology](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md) — Remote sensing, NDVI/NDMI equations, and honest provenance disclosures.
- [Testing & Validation](docs/testing/TESTING_AND_VALIDATION.md) — Automated testing documentation (189 total automated tests: 161 backend tests, 28 Android unit tests).
- [December 2 Evaluation Guide](docs/evaluation/DECEMBER_2_EVALUATION_GUIDE.md) — Viva questions, pre-flight checklist, and demo walkthrough.
- [Authoritative Project Status](project-context/CURRENT_PROJECT_STATUS.md) — Current releases, verified features, and known issues.
- [Known Issues & Limitations](project-context/KNOWN_ISSUES.md) — Complete scientific, runtime, and notification limitation register.
- [Android Setup Guide](docs/setup/ANDROID_SETUP.md) — In-depth Android development and debugging setup.
- [Backend Setup Guide](docs/setup/BACKEND_SETUP.md) — Full PostgreSQL and FastAPI backend installation instructions.
- [Environment Configuration Guide](docs/setup/ENVIRONMENT_CONFIGURATION.md) — Detailed explanation of all environment variables.
- [Local Development Workflow](docs/setup/LOCAL_DEVELOPMENT.md) — Step-by-step local testing and multi-user evaluation guide.

---

## 12. Release Baseline & Artifact Integrity

All release baselines are strictly preserved and cryptographically verified:
- **Frozen Release Tag:** `v1.0.0-rc1` dereferences to commit `2083d56afe126cc6d5182013f7c388b1cd5599ac`.
- **Annotated Tag Object:** `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae`.
- **Historical Preserved Signed APK SHA-256:**
  `49198BAC698DB4650AB06F45944F82E4165F2280C0EA480D9413C0F6A1440998` (`app-release-integrity-verified.apk`, 71,487,405 bytes).
- **Production Release Build SHA-256:**
  `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (`app/build/outputs/apk/release/app-release.apk`, 71,523,732 bytes).
- **Signing Certificate SHA-256:**
  `464070a93c24bfd9bf67f4b6e9f777cf470aec4009ea3c710c3d8e8f849f8143` (`CN=GeoPulse Production Release, OU=Agricultural Engineering, O=GeoPulse Technologies, L=Chennai, ST=Tamil Nadu, C=IN`).

---

## 13. Security & Privacy

1. **Zero Secret Leakage:** No private keys, production certificates, or cloud passwords are committed in VCS.
2. **Environment Variables:** Credentials are loaded via environment variables (`DATABASE_URL`, `SECRET_KEY`, `FIREBASE_CREDENTIALS_JSON`).
3. **Password Security:** Hashes are protected using PBKDF2-HMAC-SHA256 with OWASP-standard 600,000 iterations.
4. **Data Privacy:** Field geometries and farmer contact details are isolated by authenticated user ID foreign keys.
5. **Firebase Cloud Messaging Status:** The backend operates in local `SIMULATION_MODE`. Dummy or placeholder configurations are **not** represented as production-ready. Live remote push delivery over the internet requires provisioning a genuine Google Cloud / Firebase service account key.

---

## 14. License

No license file is currently included. No reuse or redistribution license has been specified.
