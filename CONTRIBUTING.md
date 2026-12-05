# Contributing to GeoPulse

Welcome to **GeoPulse**! We appreciate contributors across mobile development, Python backends, GIS/remote sensing, agricultural science, localization, UI/UX, and technical writing.

**Language Note:** All technical discussions, issues, pull requests, code comments, and documentation use **English**. Knowledge of Tamil is helpful only if you specifically choose to work on Tamil localization—it is **not required** for any code, GIS, backend, or documentation contribution.

---

## Table of Contents

- [Who Can Help?](#who-can-help)
- [Supported Environments](#supported-environments)
- [First-Time Setup (No External Accounts Required)](#first-time-setup-no-external-accounts-required)
- [Architecture & Code Ownership Map](#architecture--code-ownership-map)
- [Branch Naming & Workflow](#branch-naming--workflow)
- [Coding & Scientific Integrity Standards](#coding--scientific-integrity-standards)
- [Running Automated Tests](#running-automated-tests)
- [Pull Request Expectations](#pull-request-expectations)
- [Getting Help & Community Standards](#getting-help--community-standards)

---

## Who Can Help?

You do not need deep agronomy training or commercial cloud accounts to make meaningful contributions:
- **Android / Kotlin / Compose:** Accessibility (`contentDescription`), UI state polish, dark/light contrast, Jetpack Compose unit tests, MapLibre interactions.
- **Python / FastAPI:** Pydantic v2 modernization, datetime timezone cleanup, query optimization, endpoint schema docs, and offline `unittest` coverage.
- **GIS & Satellite Remote Sensing:** Sentinel-2/Bhoonidhi STAC filtering, GeoTIFF raster windowing edge cases, GeoJSON validation, and PostGIS spatial queries.
- **Agriculture & Hydrology:** Validating FAO-56 crop coefficients ($K_c$), GDD phenology thresholds, spray-window safety heuristics, and smallholder clarity across all 30 screens.
- **Documentation & Localization:** Setup walkthroughs, architecture diagrams, API examples, and Tamil (`ta`) or future regional locale improvements.

---

## Supported Environments

GeoPulse builds cleanly on **Windows**, **macOS**, and **Linux**:

| Component | Minimum Requirement | Notes |
|---|---|---|
| **Git** | `2.30+` | Fork & feature-branch workflow |
| **Python** | `3.11+` | Uses standard `venv` + `pip` |
| **JDK** | Java `17+` | OpenJDK 17 or Android Studio bundled JetBrains Runtime (`jbr`) |
| **Android Studio / SDK** | Android SDK Platform `37` (`API 37`), Gradle `9.8.0` wrapper | Needed only if building/testing Android |
| **Database** | SQLite (built-in) or PostgreSQL `18` | SQLite works immediately for local development and CI tests |

---

## First-Time Setup (No External Accounts Required)

### 1. Fork & Clone

```bash
git clone https://github.com/<your-username>/GeoPulse.git
cd GeoPulse
```

### 2. Backend Setup (Windows / macOS / Linux)

```bash
cd backend
# Windows PowerShell: python -m venv venv && .\venv\Scripts\Activate.ps1
# macOS / Linux:        python3 -m venv venv && source venv/bin/activate
pip install --upgrade pip
pip install -r requirements.txt
```

Create `backend/.env` from `backend/.env.example`:
- Windows: `copy .env.example .env`
- macOS / Linux: `cp .env.example .env`

Generate a random local `SECRET_KEY` (the API intentionally refuses blank or placeholder values):

```bash
python -c "import secrets; print(secrets.token_urlsafe(48))"
```

Keep `DATABASE_URL=sqlite:///./geopulse.db` for quick start. External API keys (`BHOONIDHI_*`, `DATA_GOV_IN_API_KEY`, `FIREBASE_CREDENTIALS*`, SMTP) are **completely optional**—the backend degrades cleanly to `NOT_CONFIGURED`, `UNAVAILABLE`, `SIMULATION_MODE`, or `DELIVERY_UNAVAILABLE`.

Start Uvicorn:
```bash
python -m uvicorn main:app --host 0.0.0.0 --port 8000 --reload
```

### 3. Android Setup

1. Open the root `GeoPulse/` directory in Android Studio (or run `./gradlew` from terminal).
2. Configure Gradle JDK to **JDK 17+** (or bundled `jbr`).
3. Verify offline unit tests and lint:
   - Windows: `.\gradlew.bat testDebugUnitTest lintDebug --no-daemon`
   - macOS / Linux: `./gradlew testDebugUnitTest lintDebug --no-daemon`

---

## Architecture & Code Ownership Map

| Path | Ownership & Responsibility |
|---|---|
| `app/src/main/java/com/geopulse/app/` | Activities, Compose UI (`GeoComponents.kt`), localization (`util/GeoLanguageManager.kt`), honest secondary models (`util/SecondaryScreenModels.kt`) |
| `app/src/main/java/com/geopulse/app/map/` | MapLibre Native GIS map components (`MapLibreGisMap.kt`) & polygon drawing |
| `app/src/main/java/com/geopulse/app/network/` | Retrofit service, OkHttp interceptor, repository, and DTO models (`NetworkModels.kt`) |
| `app/src/main/java/com/geopulse/app/notifications/` | Android Firebase Cloud Messaging service & notification channels |
| `app/src/test/java/com/geopulse/app/` | Fast JVM unit tests (`SecondaryScreenDataHonestyTest.kt`, `SecurityAndFieldIntegrityTest.kt`, etc.) |
| `backend/main.py`, `models.py`, `schemas.py` | FastAPI routes, SQLAlchemy ORM tables, Pydantic validation |
| `backend/adapters/` | Keyless Open-Meteo, Copernicus STAC, NASA POWER, ISRO Bhoonidhi, and AGMARKNET adapters |
| `backend/services/` | FAO-56 irrigation, GDD/agronomic engine, 7-rule decision engine, raster processing, scheduler, FCM client |
| `backend/test_*.py` | CI offline SQLite suites and live PostgreSQL integration suites |
| `docs/` | Setup guides, architecture docs, satellite methodology, and verified screenshots |

---

## Branch Naming & Workflow

Create a focused branch from the latest `main`:
- Features: `feature/<short-description>`
- Bug fixes: `fix/<short-description>`
- Documentation: `docs/<short-description>`
- Refactoring / tooling: `chore/<short-description>`

*(Note: Both `.github/workflows/backend.yml` and clean PR flows expect descriptive branch prefixes such as `feature/**`, `fix/**`, or `chore/**`.)*

---

## Coding & Scientific Integrity Standards

1. **Zero Fabrication Rule:** Never return hardcoded sample NDVI/NDMI values, moisture measurements, mandi prices, or crop yields when data is missing or unconfigured. Surface honest statuses (`UNAVAILABLE`, `NOT_CONFIGURED`, `ESTIMATED`, `DELIVERY_UNAVAILABLE`).
2. **Agronomic Distinction:** Keep deterministic physics models (FAO-56 water balance, GDD, spray $\Delta T$) clearly labeled as estimates rather than physical soil probe measurements.
3. **Zero Secrets Policy:** Never commit `backend/.env`, `*.jks` / `*.keystore`, service-account JSON keys, or real passwords/tokens. Check `git status` and `git diff` carefully before committing.
4. **Cross-Platform Docs:** Always avoid machine-specific paths (`C:\Users\...`) and show both Windows and macOS/Linux commands when documenting shell steps.
5. **Style:** Follow [PEP 8](https://peps.python.org/pep-0008/) + type hints in Python, and standard Kotlin coding conventions in Android. Keep edits focused on the scoped issue.

---

## Running Automated Tests

Before opening a pull request, run the offline suites relevant to your changes:

```bash
# Backend bytecode & CI 14-module offline suite (from backend/)
python -m compileall -q .
python -m unittest test_data_integrity_security.py test_unified_ai_intelligence.py test_production_delivery_closure.py test_fcm_notifications.py test_fcm_real_integration.py test_satellite_p0_fixes.py test_scientific_rigor.py test_weather_accuracy_audit.py test_open_meteo_no_fabrication.py test_provider_health_honesty.py test_notification_audit.py test_final_release_security.py test_field_security_regression.py test_land_validation.py
```

```bash
# Optional: Seed a local zero-credential SQLite sandbox farm (Paddy + Cotton + sample observations)
cd backend
python scripts/seed_contributor_sandbox.py
```

```bash
# Android tests & lint (from repo root)
./gradlew testDebugUnitTest lintDebug --no-daemon
```

---

## Pull Request Expectations

- Reference any related issue (`Fixes #...` or `Closes #...`).
- Fill out [.github/PULL_REQUEST_TEMPLATE.md](.github/PULL_REQUEST_TEMPLATE.md) accurately—only list checks you actually executed after your final edit.
- Keep PRs small and single-purpose so maintainers can review quickly.
- Include screenshots when modifying Android screens or GIS styling.

---

## Getting Help & Community Standards

- Browse [open issues](https://github.com/252514034sclas/GeoPulse/issues) for tasks tagged `good first issue` or `help wanted` (comment on an issue before starting if you want to coordinate).
- Review our curated starter backlog in [docs/community/GOOD_FIRST_ISSUES.md](docs/community/GOOD_FIRST_ISSUES.md).
- See [SUPPORT.md](SUPPORT.md) if you hit local setup issues (GitHub Discussions is currently disabled on this repository, so please open an issue for setup or documentation questions).
- All participation is governed by our [Code of Conduct](CODE_OF_CONDUCT.md).
- To report a security vulnerability privately, follow [SECURITY.md](SECURITY.md).
