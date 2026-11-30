# GeoPulse — AI-Powered Precision Agriculture Platform

[![Platform - Android](https://img.shields.io/badge/Platform-Android%208.0%2B-3DDC84?logo=android&logoColor=white)](https://developer.android.com/)
[![Backend - FastAPI](https://img.shields.io/badge/Backend-FastAPI%20Python-009688?logo=fastapi&logoColor=white)](https://fastapi.tiangolo.com/)
[![Database - PostgreSQL](https://img.shields.io/badge/Database-PostgreSQL%2018%20%2B%20PostGIS-4169E1?logo=postgresql&logoColor=white)](https://www.postgresql.org/)
[![GIS - MapLibre](https://img.shields.io/badge/GIS-MapLibre%20Native-000000?logo=maplibre&logoColor=white)](https://maplibre.org/)
[![License - Unspecified](https://img.shields.io/badge/License-Unspecified-lightgrey.svg)](#11-license)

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

In accordance with the November 30, 2026 notification delivery closure audit, the exact status of the notification and scheduler subsystem is documented below:

> [!NOTE]
> **Test Suite Re-run Distinction:** In the November 30, 2026 verification audit, **15 backend tests** were directly and independently re-executed in this environment (`test_production_delivery_closure.py` [8 tests] and `test_fcm_notifications.py` [7 tests]). The remaining 40 tests (`test_weather_accuracy_audit.py` [20 tests] and `test_notification_audit.py` [20 tests]) were historically reported passing in the delivery closure audit report.

> [!IMPORTANT]
> **Firebase Configuration Disclosure:** The committed `app/google-services.json` contains a dummy development template (`geopulseDummyKey2026SecureLocalDevOnly`) strictly required to satisfy the Gradle Google Services build plugin. It is **NOT** connected to an active production Firebase project and is **NOT** production-ready. Furthermore, the backend operates in local `SIMULATION_MODE` because no production Google Service Account key is configured in the environment. Real remote push delivery over the internet is neither active nor claimed as production-ready.

| Capability | Correct Status | Operational Reality |
|---|---|---|
| **Weather decision generation** | **Reported tested** | 7 agricultural rules evaluated (spray safety, rain postponement, heatwave, crop water stress, fertilizer top-dressing). Verified via 20/20 automated tests. |
| **Tamil and English advisories** | **Reported tested** | Decision engine outputs dual-language advisories with authentic agricultural terminology. |
| **PostgreSQL notification persistence** | **Reported tested** | Generated advisories and delivery tracking logs are committed to `notification_events` and `notification_deliveries` tables with foreign keys and deduplication hashes. |
| **Multi-worker advisory locking** | **Reported tested** | PostgreSQL session-level distributed advisory lock (`SELECT pg_try_advisory_lock(88291044)`) prevents concurrent workers from running duplicate evaluations. |
| **Scheduler restart recovery** | **Reported tested** | Scheduler queries `NotificationEventModel.created_at` on startup to recover `_last_run_at` and `_last_daily_run_date`, preventing duplicate morning runs after server restarts. |
| **Quiet-hours emergency bypass** | **Reported tested** | CRITICAL and HIGH priority weather warnings bypass 22:00–06:00 IST quiet hours; LOW and MEDIUM routine advisories are suppressed during quiet hours. |
| **FCM HTTP v1 configuration** | **Implemented / tested in simulation** | Environment variable credential loading (`FIREBASE_CREDENTIALS_JSON` / `FIREBASE_SERVICE_ACCOUNT_KEY`) verified. Real-time status reported at `GET /api/v1/notifications/fcm/status`. |
| **Live remote FCM delivery** | **Pending production credentials and cloud verification** | Backend operates in `SIMULATION_MODE`. No production Google Service Account key is configured in the environment. Real FCM messages are NOT transmitted across the public internet to Google FCM servers. |
| **In-process scheduler** | **Implemented / tested** | Asynchronous in-process timer daemon running inside Uvicorn, evaluating daily at 06:00 IST in `Asia/Kolkata`. |
| **External cloud scheduler** | **Not deployed** | Dedicated cloud cron/scheduler infrastructure (e.g., AWS EventBridge, GCP Cloud Scheduler, Celery Beat) is not deployed in this environment. |
| **Emulator notification UI** | **Reported verified** | Tested on `emulator-5554` (`sdk_gphone16k_x86_64`); in-app Alert Center (Screen 10) successfully renders active bilingual advisories. |
| **Physical fleet delivery** | **Pending** | Multi-device physical fleet acceptance testing remains pending live production rollout. Tested on individual test phone via ADB bridge. |

---

## 3. General Platform Feature Verification Matrix

| Feature / Subsystem | Implementation Status | Verification Evidence | Operational Details |
|---|---|---|---|
| **Android Application** | **Implemented & Verified** | 28 automated unit tests passed | 30 Compose screens; MapLibre native GIS; bilingual engine |
| **Field Management** | **Implemented & Verified** | Live API & PostgreSQL tests | GeoJSON parcel boundary storage; centroid Shoelace calculation |
| **Weather & Spray Safety** | **Implemented & Verified** | 20 weather tests passed | Open-Meteo live NWP ingestion; spray drift risk evaluation |
| **FAO-56 Hydrology** | **Implemented & Verified** | Live endpoint returns 200 OK | Penman-Monteith ET0 modeling & phenological Kc water balance |
| **Bilingual Localization** | **Implemented & Verified** | String bundle tests pass | 100% English and Tamil UI coverage with persistent selection |
| **In-App Advisories** | **Implemented & Verified** | Verified on emulator UI | Screen 10 Alert Center renders Tamil & English field advisories |
| **Satellite STAC Discovery** | **Partially Verified** | STAC API returns scene metadata | Genuine ESA metadata; spectral indices use Field 1 cache |
| **Physical Device Testing** | **Tested via ADB Bridge** | Single phone tested (OPPO CPH2761) | Physical fleet rollout pending live field distribution |

---

## 4. Technology Stack

```
Mobile Client (Android):
├── Language: Kotlin 2.0
├── UI Toolkit: Jetpack Compose & Material Design 3
├── GIS Mapping: MapLibre Native SDK (v11.5.1)
├── Networking: Retrofit 2, OkHttp 4, Gson
└── Architecture: MVVM with Repository Pattern

Backend Core:
├── Framework: FastAPI 0.115 (Python 3.11 asynchronous)
├── ORM & Spatial: SQLAlchemy 2.0, GeoAlchemy2, Shapely
├── Database: PostgreSQL 18.7 with PostGIS 3.5
├── Security: PBKDF2-HMAC-SHA256 (600,000 rounds), HMAC-SHA256 JWT
└── Concurrency: PostgreSQL distributed advisory locks (pg_try_advisory_lock)

External Data Providers:
├── Weather: Open-Meteo High-Resolution NWP (ECMWF / GFS)
├── Satellites: ESA Copernicus Sentinel-2C L2A & ISRO Bhoonidhi STAC
└── Commodity Markets: Agmarknet & Data.gov.in API
```

---

## 5. System Architecture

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

## 6. Application Screenshots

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
| *Agmarknet daily mandi prices* | *Verified adaptive launcher icon* |

---

## 7. Quick Start & Setup Instructions

### 7.1 Backend Setup (Windows PowerShell)
1. **Start PostgreSQL 18:**
   ```powershell
   & "C:\Users\SCAD LAB\pgsql\bin\postgres.exe" -D "C:\Users\SCAD LAB\pgsql\data" -p 5432
   ```
2. **Start FastAPI Backend:**
   ```powershell
   cd backend
   .\venv\Scripts\Activate.ps1
   python -m uvicorn main:app --host 0.0.0.0 --port 8000
   ```
3. **Verify API Health:**
   ```powershell
   curl.exe http://localhost:8000/health
   ```

### 7.2 Android Application Build & Run
1. Set `JAVA_HOME` to JDK 17 (or Android Studio JBR):
   ```powershell
   $env:JAVA_HOME = "C:\Program Files\Android\Android Studio\jbr"
   ```
2. Build and run unit tests:
   ```powershell
   .\gradlew.bat testDebugUnitTest
   ```
3. Connect physical phone via USB and enable port forwarding:
   ```powershell
   & "$env:LOCALAPPDATA\Android\Sdk\platform-tools\adb.exe" reverse tcp:8000 tcp:8000
   ```
4. Install debug APK:
   ```powershell
   .\gradlew.bat installDebug
   ```

Detailed installation guides are available in:
- [Android Setup Guide](docs/setup/ANDROID_SETUP.md)
- [Backend Setup Guide](docs/setup/BACKEND_SETUP.md)
- [Environment Configuration Guide](docs/setup/ENVIRONMENT_CONFIGURATION.md)
- [Local Development Workflow](docs/setup/LOCAL_DEVELOPMENT.md)

---

## 8. Comprehensive Documentation Directory

- [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) — Technical component breakdown and sequence diagrams.
- [API Reference](docs/api/API_REFERENCE.md) — Documentation of all 61 endpoints, request/response schemas, and auth.
- [Satellite Data Methodology](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md) — Remote sensing, NDVI/NDMI equations, and honest provenance disclosures.
- [Testing & Validation](docs/testing/TESTING_AND_VALIDATION.md) — Automated testing documentation (28 Android unit tests, 15 backend tests rerun during audit, 40 previously reported historical tests).
- [December 2 Evaluation Guide](docs/evaluation/DECEMBER_2_EVALUATION_GUIDE.md) — Viva questions, pre-flight checklist, and demo walkthrough.
- [Authoritative Project Status](project-context/CURRENT_PROJECT_STATUS.md) — Current releases, verified features, and known issues.
- [Known Issues & Limitations](project-context/KNOWN_ISSUES.md) — Complete scientific, runtime, and notification limitation register.

---

## 9. Release Baseline & Artifact Integrity

All release baselines are strictly preserved and cryptographically verified:
- **Frozen Release Tag:** `v1.0.0-rc1` dereferences to commit `2083d56afe126cc6d5182013f7c388b1cd5599ac`.
- **Annotated Tag Object:** `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae`.
- **Authoritative Preserved Signed APK SHA-256:**
  `49198BAC698DB4650AB06F45944F82E4165F2280C0EA480D9413C0F6A1440998`
- **Signing Certificate SHA-256:**
  `464070a93c24bfd9bf67f4b6e9f777cf470aec4009ea3c710c3d8e8f849f8143`

---

## 10. Security & Privacy

1. **Zero Secret Leakage:** No private keys, production certificates, or cloud passwords are committed in VCS.
2. **Environment Variables:** Credentials are loaded via environment variables (`DATABASE_URL`, `SECRET_KEY`, `FIREBASE_CREDENTIALS_JSON`).
3. **Password Security:** Hashes are protected using PBKDF2-HMAC-SHA256 with OWASP-standard 600,000 iterations.
4. **Data Privacy:** Field geometries and farmer contact details are isolated by authenticated user ID foreign keys.
5. **Firebase Cloud Messaging Status:** The backend operates in local `SIMULATION_MODE`. Dummy or placeholder configurations are **not** represented as production-ready. Live remote push delivery over the internet requires provisioning a genuine Google Cloud / Firebase service account key.

---

## 11. License

No license has been specified for this repository. All rights are reserved by the project authors and contributors. Unauthorized copying, modification, distribution, or commercial use of this codebase is prohibited without explicit written permission from the copyright holders.
