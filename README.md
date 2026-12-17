# GeoPulse

**Real-Data ML & Scientific Precision Agriculture Platform (Android Jetpack Compose + FastAPI)**

[![Backend CI](https://github.com/252514034sclas/GeoPulse/actions/workflows/backend.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/backend.yml)
[![Android CI](https://github.com/252514034sclas/GeoPulse/actions/workflows/android.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/android.yml)
[![Appium Android E2E](https://github.com/252514034sclas/GeoPulse/actions/workflows/appium-e2e.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/appium-e2e.yml)
[![Security & CodeQL](https://github.com/252514034sclas/GeoPulse/actions/workflows/security-scan.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/security-scan.yml)
[![Dependency Scan](https://github.com/252514034sclas/GeoPulse/actions/workflows/dependency-scan.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/dependency-scan.yml)
[![k6 Load Test](https://github.com/252514034sclas/GeoPulse/actions/workflows/k6-load-test.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/k6-load-test.yml)
[![Full Regression](https://github.com/252514034sclas/GeoPulse/actions/workflows/full-regression.yml/badge.svg?branch=feature/latest-project-updates)](https://github.com/252514034sclas/GeoPulse/actions/workflows/full-regression.yml)
[![License: Apache-2.0](https://img.shields.io/badge/License-Apache--2.0-blue.svg)](LICENSE)

GeoPulse helps smallholder farmers, agronomists, and agricultural researchers monitor field parcels using satellite Earth observation, numerical weather forecasts, FAO-56 hydrological modeling, ICAR/TNAU nutrient scheduling, agricultural land-suitability validation, and real-data Machine Learning v2 advisories in English and Tamil (`EN` / `தமிழ்`).

It powers the **Android (`Kotlin 2.2` + `Jetpack Compose` + `MapLibre Native`) mobile application** in this repository and the companion **[GeoPulse-Web](https://github.com/252514034sclas/GeoPulse-Web)** React farmer web client from a shared Python **FastAPI** backend (`89` API routes) supporting PostgreSQL `18` and isolated local SQLite.

> **Branch Note:** The `main` branch enforces Pull Request protection; latest platform features (Real-Data ML v2, Zero-Empty-Intelligence fallback matrix, farmer-simplified UI, and full automated QA/CI workflows) live on **`feature/latest-project-updates`** ready to merge into `main` via Pull Request.

[Quick Start](#quick-start) · [Hybrid ML & Scientific Engines](#hybrid-machine-learning--scientific-architecture) · [Screenshots](#screenshots) · [Provider Honesty](#data-sources--honesty-guarantees) · [QA & CI Suite](#qa-automation-security--load-testing) · [Documentation Index](#documentation-index)

---

## Why GeoPulse?

Climate variability, high-wind pesticide drift, and uncertain groundwater availability make day-to-day field operations costly for smallholder farmers:
- **Spraying in high wind (`> 15 km/h`) or high evaporation ($\Delta T$)** causes chemical drift and crop burn.
- **Irrigating ahead of rainfall or without crop-stage context** wastes water and energy.
- **Generic agri-apps** frequently hide missing feeds, invent satellite/sensor readings during cloudy monsoon days, or present stale datasets as live market quotes.

**What makes GeoPulse different:**
- **Real-Data Hybrid Intelligence (`ML v2` + Physics):** Combines `6` production-approved ML models (`XGBoost`, `LightGBM`, `RandomForest`, `LogisticRegression`) trained on real ICRISAT, NASA POWER, and Open-Meteo ERA5-Land records with FAO-56 water balance and ICAR/TNAU safety guardrails—while gating `11` research/historical entries honestly.
- **Zero-Empty-Intelligence & Provenance Contract:** Every engine response enforces a unified schema (`result_type`: `OBSERVED`, `ML_PREDICTED`, `REANALYSIS_ESTIMATED`, `SCIENTIFICALLY_CALCULATED`, `HISTORICAL_ESTIMATE`, `RULE_BASED`, `data_source`, `observation_date`, `fallback_used`, `limitations`) so farmers receive actionable fallback guidance without fabricated numbers.
- **Agricultural Land Gate:** Checks ESA WorldCover `10m`, OpenStreetMap building footprints, and Sentinel-2 `NDVI`/`NDBI` via `POST /api/v1/fields/validate-land` before saving parcels so urban/residential polygons cannot receive farm advice.
- **Open Local Development:** Works cleanly with zero paid cloud keys (`Open-Meteo`, `Planetary Computer STAC`, local SQLite/PostgreSQL, and safe simulated FCM delivery).

---

## Hybrid Machine Learning & Scientific Architecture

GeoPulse uses **no external generative LLM** to guess agricultural prescriptions. Instead, `Real Data -> Feature Engineering -> ML Prediction -> Scientific Safety Constraints -> Farmer Advisory` ensures physical safety rules always override unsafe ML outputs.

### Approved Production ML Models (`6` Active — Full `17`-Entry Inventory in [ML_MODEL_INVENTORY.md](ML_MODEL_INVENTORY.md))

| Model / Engine | Algorithm | Real Training Dataset | Promotion Status | Runtime Behavior & Guardrails |
|---|---|---|---|---|
| **Crop Suitability Classifier** (`v2.0.0`) | `XGBoost` (pure climate, no lat/lon) | ICRISAT + NASA POWER (`179` districts: `3,628 / 526 / 532`) | `APPROVED_PRODUCTION_REGIONAL_ENVELOPE` | Active within `2.5°` ICRISAT envelope; falls back outside distribution |
| **Crop Yield Regressor** (`v2.0.0`) | `LightGBM` (`log1p` + 90% Conformal) | ICRISAT + NASA POWER (`179` districts: `12,227 / 1,791 / 1,692`) | `APPROVED_PRODUCTION_DISTRICT_BENCHMARK` | Explicitly labeled district-scale estimate (`is_parcel_measured=False`) |
| **Root Soil Moisture (`t+1d`)** (`v2.0.0`) | `RandomForest` (Delta + Conformal 90%) | Open-Meteo ERA5-Land `12` hubs (`21,766 / 4,380 / 3,984`) | `APPROVED_PRODUCTION_REANALYSIS` | Explicitly labeled `REANALYSIS_MODEL_ESTIMATED` (not field IoT probe) |
| **48h Heat Stress Classifier** (`v2.0.0`) | `XGBoost` (`ROC-AUC 0.959`) | Open-Meteo ERA5 `12` hubs (`21,766 / 4,380 / 4,020`) | `APPROVED_PRODUCTION` | Emits heat-stress advisory probability |
| **7d Dry-Spell Classifier** (`v2.0.0`) | `LogisticRegression` (`ROC-AUC 0.8429`) | Open-Meteo ERA5 `12` hubs (`21,766 / 4,380 / 4,020`) | `APPROVED_PRODUCTION` | Links dry spells directly to FAO-56 watering guidance |
| **14d Sowing Adequacy** (`v2.0.0`) | `RandomForest` (`ROC-AUC 0.8219`) | Open-Meteo ERA5 `12` hubs (`21,766 / 4,380 / 4,020`) | `APPROVED_PRODUCTION` | Supports seasonal crop-calendar sowing checks |

### Gated Research, Historical & Deterministic Engines (`11` Entries)
- **Research / Persistence-Competitive Market & Satellite Prototypes:** `WFP India Monthly` (`2010–2026-10`, `69,583` rows), `TN Cotton Weekly` (`2010–2025`, `1,646` rows, Zenodo `20152373`), `AGMARKNET 7d` (`2012–2017` archive), `Sentinel-2 Vegetation Anomaly` (`IsolationForest`), `Next-NDVI Regressor`, `Root Moisture t+3d`, `48h Heavy Rain`, and `Next-Day Spray` remain gated when out-of-envelope or beaten by deterministic baselines, falling back to latest observed records with explicit freshness stamps or deterministic rules (`evaluate_spray_safety`, NDVI vigor tiers).
- **Authoritative Deterministic Engines Preserved:** Penman-Monteith **FAO-56** ($K_c \times ET_0$, NRCS effective rainfall, `1 mm/ha = 10,000 L`), **Sentinel-2** optical indices ($\text{NDVI} = \frac{B08 - B04}{B08 + B04}$, $\text{NDMI} = \frac{B08 - B11}{B08 + B11}$ with SCL cloud masking and Collection `2.1` `-1000` DN offset), **ICAR/TNAU STCR** fertilizer scheduling (`SCIENTIFIC_ENGINE_PRESERVED`), Stull (2011) $\Delta T$ spray windows, and **Disease Risk Screening** (`DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED`; weather/stage risk only—never claims confirmed diagnosis).
- Inspect live promotion states & fallback paths anytime via `GET /api/v1/ml/registry` and `GET /api/v1/intelligence/fallback-matrix`.

---

## Screenshots

Verified captures from the GeoPulse Android app connected to the local FastAPI backend:

| Field Dashboard | Interactive GIS Map | Weather & Spray Advisory | Farm Advisories Center |
|:---:|:---:|:---:|:---:|
| ![Field Dashboard](docs/screenshots/01_dashboard_home.png) | ![GIS Satellite Map](docs/screenshots/02_gis_satellite_map.png) | ![Weather Advisory](docs/screenshots/03_field_weather.png) | ![Farm Advisories](docs/screenshots/05_farm_advisories_notifications.png) |
| *Farm condition, telemetry & provenance* | *MapLibre satellite basemap & polygon trace* | *Open-Meteo wind & spray safety window* | *Prioritized push & rule alerts* |

<details>
<summary>More screenshots (Tamil localization, soil water balance, mandi rates, adaptive icon)</summary>

| Tamil Localization (தமிழ்) | Soil Water Balance | Mandi Commodity Board | Adaptive Launcher Icon |
|:---:|:---:|:---:|:---:|
| ![Tamil Localization](docs/screenshots/04_weather_tamil_localization.png) | ![Soil Moisture](docs/screenshots/06_soil_moisture_irrigation.png) | ![Mandi Rates](docs/screenshots/07_mandi_commodity_rates.png) | ![Launcher Icon](docs/screenshots/08_android_launcher_icon.png) |

</details>

---

## Architecture

```mermaid
flowchart LR
    subgraph Android ["Android Client (Kotlin 2.2 · Compose · MapLibre 11.11)"]
        UI["Compose Tabs & Screens 7-30"]
        Map["MapLibre Native + Boundary Tracer"]
        Lang["GeoLanguageManager (EN / TA)"]
        Net["Retrofit 2 + OkHttp 4 Client"]
    end

    subgraph Web ["GeoPulse-Web (React 19 · TypeScript · Separate Repo)"]
        SPA["12 Routes · Recharts · MapLibre GL"]
    end

    subgraph Backend ["Shared FastAPI Backend (Python 3.11+ · Port 8000)"]
        API["89 REST Endpoints · JWT + Token Version"]
        ML["ML v2 Inference & Fallback Matrix (17 Models)"]
        Agro["FAO-56, STCR Fertilizer & Disease Risk Engines"]
        Raster["STAC Discovery & GeoTIFF Processor"]
        Sched["Advisory Scheduler & FCM Service"]
    end

    DB[("SQLite (Dev/CI) / PostgreSQL 18 (Prod)")]
    Ext["Open-Meteo · Planetary Computer STAC · Optional Bhoonidhi / data.gov.in / FCM"]

    UI --> Map
    UI --> Lang
    UI --> Net
    Net -- "HTTP/JSON + Bearer JWT" --> API
    SPA -- "HTTP/JSON + Bearer JWT" --> API
    API --> ML
    API --> Agro
    API --> Raster
    Sched --> Agro
    API --> DB
    Sched --> DB
    ML --> DB
    Agro --> Ext
    Raster --> Ext
```

---

## Technology Stack

| Layer | Technologies Used |
|---|---|
| **Android App** | Kotlin `2.2.10`, Jetpack Compose BOM `2026.02.01`, Material 3, MapLibre Native `11.11.0`, Retrofit `2.11.0`, OkHttp `4.12.0`, Firebase BoM `33.12.0` (`minSdk 26`, `compileSdk`/`targetSdk 37`, AGP `9.4.1`) |
| **Web Companion** | React `19`, TypeScript `5.7`, Vite `6`, TanStack Query, MapLibre GL `5.1`, Recharts, Tailwind CSS ([GeoPulse-Web](https://github.com/252514034sclas/GeoPulse-Web)) |
| **Backend API & ML** | Python `3.11+`, FastAPI, Uvicorn, Pydantic v2, SQLAlchemy `2.0`, Alembic, `scikit-learn`, `xgboost`, `lightgbm`, `catboost`, `httpx`, `psycopg2-binary` |
| **Geospatial & Raster** | `shapely`, `numpy`, `tifffile`, `pyproj`, `rasterio` / GDAL windowing, `pillow` |
| **Auth & Security** | PBKDF2-HMAC-SHA256 (`600,000` rounds), HS256 JWT + DB `token_version` revocation, HTTP security headers, sliding-window rate limiting |
| **QA & DevSecOps** | Pytest, Python Unittest, Gradle JUnit & Android Connected Emulator Tests, Appium (`UiAutomator2`), Selenium (`Chrome`), Vitest, `k6`, CodeQL (`python`, `java-kotlin`, `js-ts`), OWASP ZAP Baseline, Bandit, `pip-audit`, `npm audit`, `detect-secrets`, `mobsfscan`, Trivy |

---

## Quick Start

### 1. Start the FastAPI Backend

```bash
git clone -b feature/latest-project-updates https://github.com/252514034sclas/GeoPulse.git
cd GeoPulse/backend

# Create & activate virtual environment
# Windows (PowerShell): python -m venv .venv-ml; .\.venv-ml\Scripts\Activate.ps1
# macOS / Linux:        python3 -m venv .venv-ml && source .venv-ml/bin/activate

pip install --upgrade pip
pip install -r requirements.txt
```

Create local `backend/.env` (gitignored) with an ephemeral generated `SECRET_KEY`:

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Set `SECRET_KEY=` in `backend/.env`. Keep `DATABASE_URL=sqlite:///./geopulse.db` for local SQLite (or configure PostgreSQL `18` + `alembic upgrade head` per [docs/setup/BACKEND_SETUP.md](docs/setup/BACKEND_SETUP.md)), then launch FastAPI:

```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

Verify at [http://127.0.0.1:8000/health](http://127.0.0.1:8000/health) or interactive OpenAPI docs at [http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs).

### 2. Build & Run the Android App

- **Requirements:** Android Studio with **SDK Platform 37** (`API 37`), **JDK 17+** (Android Studio `jbr`), and Android Emulator / USB phone.
- From `GeoPulse/`:

```bash
# Windows (PowerShell)
.\run_gradle.bat testDebugUnitTest compileDebugAndroidTestKotlin lintDebug assembleDebug --no-daemon

# macOS / Linux
./gradlew testDebugUnitTest compileDebugAndroidTestKotlin lintDebug assembleDebug --no-daemon
```

- **Backend connectivity (`ApiClient.kt`):** Debug builds default to `http://127.0.0.1:8000/`. Forward port `8000` cleanly to either an emulator or USB physical phone:

```bash
adb reverse tcp:8000 tcp:8000
```

- Release builds enforce HTTPS (`cleartextTrafficPermitted="false"` in release network config and `ApiClient.setAndPersistBaseUrl`).

### 3. Companion Web Client (`GeoPulse-Web`)

See **[https://github.com/252514034sclas/GeoPulse-Web](https://github.com/252514034sclas/GeoPulse-Web)** (`React 19 + TypeScript + Vite` on `http://127.0.0.1:5173`, proxying `/api/*` and `/health` to `127.0.0.1:8000`).

---

## Data Sources & Honesty Guarantees

| Provider / Capability | API Key Required? | Behavior Without Credentials | Verified Status & Caveats |
|---|---|---|---|
| **Open-Meteo Weather & ERA5-Land** | No (keyless) | Live NWP forecast & ERA5 archive active | CC BY 4.0 attribution; degraded forecast falls back to NASA POWER / climatology |
| **Copernicus Sentinel-2 L2A (Planetary Computer STAC)** | No (keyless STAC) | Live metadata & COG raster windowing | Requires `<60%` cloud cover; cloudy periods retain latest valid date + weather risk fallback |
| **ISRO / NRSC Bhoonidhi STAC** | Optional (`BHOONIDHI_*`) | Reports `NOT_CONFIGURED` cleanly | Catalogue auth & discovery supported; SAR soil moisture remains non-measured |
| **Market & Mandi Intelligence (`data.gov.in`, WFP, Zenodo)** | Optional (`DATA_GOV_IN_API_KEY`) | Uses real historical WFP India (`2010–2026-10`), TN Cotton (`2010–2025`), and AGMARKNET (`2012–2017`) baselines | Explicitly flags observation freshness dates & estimate-only guidance (never claims stale data as live spot futures) |
| **Firebase Cloud Messaging (HTTP v1)** | Optional (`FIREBASE_CREDENTIALS*`) | Safe `SIMULATION_MODE` active cleanly | Per-user token binding; logout deactivates tokens cleanly while preserving history |
| **Password Reset Email (SMTP)** | Optional | Returns `DELIVERY_UNAVAILABLE` | Never fakes inbox confirmation |

---

## QA Automation, Security & Load Testing

All quality checks run in isolated staging environments (never polluting host `backend/geopulse.db` or live third-party providers) across **7 GitHub Actions workflows** in `GeoPulse` (`100%` passing on `feature/latest-project-updates`) and **5 workflows** in `GeoPulse-Web`:

| Check / Suite | Scope & Tooling | Verified Result |
|---|---|---|
| **Backend Pytest API Suite** | `pytest backend/tests_pytest` | **`18 / 18` passed** (`qa/reports/pytest_api_junit.xml`) |
| **Backend Unittest Regression** | `15` CI modules (`backend.yml` / `full-regression.yml`) | **`154` passed, `1` transparent SQLite PG-lock skip** (`0` failures) |
| **Android Unit, Lint & Emulator Tests** | `./gradlew testDebugUnitTest lintDebug` + CI API 34 `connectedDebugAndroidTest` | **`46 / 46` unit tests passed**, **`0` Lint errors**, Connected API 34 Emulator passed (`android.yml`) |
| **Appium Android E2E** | `qa/appium/test_android_e2e.py` (`UiAutomator2` on API 34 CI emulator) | **`2 / 2` full E2E flows passed** (`appium-e2e.yml`) |
| **Selenium Chrome E2E (`GeoPulse-Web`)** | `web/qa/selenium/test_web_e2e.py` (`1440x900` + `390x844`, `0` console SEVERE) | **`5 / 5` passed**, plus **`20 / 20` Vitest** & clean `tsc`/`vite build` (`GeoPulse-Web` CI) |
| **Vulnerability & Supply-Chain Scans** | CodeQL (`python`, `java-kotlin`, `js-ts`), OWASP ZAP (API + Web), Bandit, `pip-audit`, `npm audit`, `detect-secrets`, `mobsfscan`, Trivy | **`0` Bandit MEDIUM/HIGH**, **`0` `pip-audit` CVEs**, **`0` `npm audit` CVEs** (`368` pkgs), **`0` actionable secrets** (`463` tracked files) |
| **k6 Load & Performance Benchmarks** | `qa/k6/` & `web/qa/k6/` (external API calls isolated to `setup()`) | API: `898` reqs (`0%` fail, `p95=857.79ms`) · Auth: `10` reqs (`0%` fail, `p95=206.71ms`) · Web: `741` reqs (`0%` fail, `p95=6.87ms`) |
| **4 × 300 QA Workbook (`1,200` Cases)** | [GeoPulse_300_Test_Cases.xlsx](GeoPulse_300_Test_Cases.xlsx) (`API Testing`, `Appium`, `Selenium`, `Vulnerability`, `Execution Summary`) | **`1,200` unique scenarios** (`281` `Pass`, `1` `Skipped`, `918` `Not Executed (Manual)`, `0` `Fail`) verified by `full-regression.yml` |

See full reproduction commands in [qa/README.md](qa/README.md) and resolved defects (`DEF-QA-01`–`06`, `DEF-CI-01`–`05`) in [qa/DEFECTS_AND_FIXES.md](qa/DEFECTS_AND_FIXES.md).

---

## Current Limitations

- **Branch Promotion Pending Merge:** Latest ML v2, QA automation, and updated documentation live on `feature/latest-project-updates`; `main` still reflects an earlier baseline pending Pull Request review/merge.
- **Estimates vs. Field Sensors:** Root-zone soil moisture and water volume estimates use weather, ERA5-Land, and FAO-56 modeling unless a farmer records physical observations; Sentinel-2 optical indices cannot penetrate heavy clouds and cannot measure soil chemical NPK directly (requiring a Soil Health Card test).
- **Live APMC & SMTP Credentials:** Unconfigured optional `DATA_GOV_IN_API_KEY` or `SMTP_*` keys cause endpoints to fall back cleanly to historical datasets or `DELIVERY_UNAVAILABLE` rather than live market feeds or emails.

---

## Releases & Baseline Artifacts

- **Frozen Release Candidate Baseline:** Git annotated tag `v1.0.0-rc1` (`2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` pointing cleanly to commit `2083d56afe126cc6d5182013f7c388b1cd5599ac`) remains immutable and untouched.
- Automated APK release workflow lives in [.github/workflows/release-publish.yml](.github/workflows/release-publish.yml) (`workflow_dispatch` / release tag `v*`).
- Local debug builds output cleanly to `app/build/outputs/apk/debug/app-debug.apk`.

---

## Contributing

Contributions are welcome across Android (`Kotlin`/`Compose`), Python (`FastAPI`), GIS/remote sensing, agricultural data science, QA automation, and Tamil/English localization.

- Read [CONTRIBUTING.md](CONTRIBUTING.md), [ROADMAP.md](ROADMAP.md), [CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md), [SECURITY.md](SECURITY.md), and [SUPPORT.md](SUPPORT.md), or open an issue via [Issue Templates](.github/ISSUE_TEMPLATE/config.yml).

---

## Documentation Index

- **Setup & Development:** [Android Setup](docs/setup/ANDROID_SETUP.md) · [Backend Setup](docs/setup/BACKEND_SETUP.md) · [Environment Config](docs/setup/ENVIRONMENT_CONFIGURATION.md) · [Local Workflow](docs/setup/LOCAL_DEVELOPMENT.md)
- **Engineering & Science:** [System Architecture](docs/architecture/SYSTEM_ARCHITECTURE.md) · [Agronomic Prediction Engine](docs/architecture/AGRICULTURAL_PREDICTION_ENGINE.md) · [API Reference](docs/api/API_REFERENCE.md) · [Satellite Methodology](docs/satellite-data/SATELLITE_DATA_METHODOLOGY.md) · [Bhoonidhi Guide](docs/satellite-data/BHOONIDHI_SETUP_GUIDE.md)
- **Machine Learning v2 & Fallback:** [ML Architecture](ML_ARCHITECTURE.md) · [ML Model Inventory](ML_MODEL_INVENTORY.md) · [ML Model Cards](ML_MODEL_CARDS.md) · [ML Evaluation Report](ML_EVALUATION_REPORT.md) · [ML Data Provenance](ML_DATA_PROVENANCE.md) · [Zero-Empty-Intelligence Report](ZERO_EMPTY_INTELLIGENCE_REPORT.md)
- **QA, Security & CI:** [QA Guide](qa/README.md) · [Defects & CI Fixes](qa/DEFECTS_AND_FIXES.md) · [4×300 Excel Workbook](GeoPulse_300_Test_Cases.xlsx) · [Testing & Validation](docs/testing/TESTING_AND_VALIDATION.md)

---

## License & Attribution

GeoPulse is licensed under the **[Apache License, Version 2.0](LICENSE)** (`Apache-2.0`).

- **Custom Attribution (`NOTICE`):** Per **Section 4(d)** of the Apache License 2.0, any redistribution or derivative work must preserve the attribution notice in **[NOTICE](NOTICE)**, crediting **Nithish T** ([LinkedIn](https://www.linkedin.com/in/nithish101) · [GitHub](https://github.com/252514034sclas)) and the official GeoPulse repositories, together with third-party Earth observation, meteorological, mapping, and agronomic dataset notices (`Open-Meteo CC BY 4.0`, `ESA WorldCover CC BY 4.0`, `Copernicus Sentinel-2`, `OpenStreetMap ODbL`, `NASA POWER`, `ISRO Bhoonidhi`, `FAO-56`, `ICAR/TNAU`, `ICRISAT`, `WFP`, `AGMARKNET`, and `Zenodo`).
