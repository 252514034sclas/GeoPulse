# GeoPulse — Zero-Empty-Intelligence Engineering Report

**Objective:** Eliminate dead-end `"Data unavailable"` / `"No Satellite Observation"` / HTTP `404` / HTTP `503` user experiences across Backend, Web, and Native Android by implementing ML-powered gap filling, verified historical/reanalysis fallbacks, transparent provenance metadata (`information_type`, `source`, `timestamp`, `prediction_horizon`, `geographic_resolution`, `fallback_method`, `limitations`), and farmer-first EN/TA UI displays—without fabricating sensor/pixel readings or loosening scientific safety constraints.

---

## 1. Engine-by-Engine Audit & Multi-Tier Fallback Architecture

| Engine | Primary Live / Direct Sources | Fallback Hierarchy Implemented | Explicit Provenance & Limitations | Safety Guardrails Preserved |
| :--- | :--- | :--- | :--- | :--- |
| **Vegetation & Canopy Health** (`/api/v1/satellite/health/{field_id}`, `resolve_vegetation`) | Copernicus Sentinel-2 L2A STAC / ISRO Bhoonidhi STAC (`ndvi_value`, `ndwi_value`) | **1.** Recent cloud-free optical pass (`<= 14d`, `OBSERVED`)<br>**2.** Latest valid persisted `SatelliteRecordModel` (`is_sample=False`, `HISTORICAL_ARCHIVE`) with real `recorded_date`<br>**3.** GDD crop stage + temperature + soil-moisture canopy-stress screening (`CANOPY_SCREENING_FALLBACK`, `ndvi_value=None`) | Preserves `ndvi_value = None` during cloud cover; never fabricates pixel values; explicitly notes GDD screening != raw spectral reflectance. | `satellite_engine.interpret_ndvi(None)` left untouched for low-level honesty invariants; `LandValidationService` gate respected. |
| **Soil Moisture & Root Hydration** (`/api/v1/satellite/moisture/{field_id}`, `resolve_soil_moisture`) | In-field soil probe (`soil_sensor`, `MEASURED`) | **1.** `soil_sensor` (`MEASURED`)<br>**2.** Farmer check (`USER_REPORTED`) & recent valid DB record (`HISTORICAL`)<br>**3.** Open-Meteo FAO-56 root-zone + Era5-Land `soil_moisture_root_t1_regressor` ML (`MODEL_ESTIMATED`)<br>**4.** Sentinel-2 NDMI leaf-water proxy (`AI_INFERRED`)<br>**5.** Soil-texture / crop-physiology baseline (`MODEL_ESTIMATED`, Tier 5) | Enriched with `soil_hydraulic_profile` (`theta_fc`, `theta_wp`, USDA/FAO-56 AWC), `prediction_horizon`, `geographic_resolution`, `limitations` (`"Estimated water-balance/canopy proxy — NOT a physical lab or TDR probe measurement"`). | Android `SoilMoistureModule` `smOffline` suppression removed so Tier 4/5 estimates render transparently as estimated guides instead of `"UNAVAILABLE"`. |
| **Weather & Historical Climate** (`/api/v1/weather/current`, `/api/v1/weather/history`, `resolve_weather`) | Open-Meteo NWP forecast & Archive API (`PROVIDER_FORECAST`) | **1.** Live Open-Meteo NWP<br>**2.** NASA POWER solar irradiance (`LIVE_SUCCESS`)<br>**3.** Farmer observation (`USER_REPORTED`) & verified **Open-Meteo-sourced** DB cache (non-NWP climatology rows excluded from promotion to Tier 3B)<br>**4.** Nearest **ERA5-Land 12-Hub Daily Archive** (`era5_daily_all_hubs.csv`, `HISTORICAL_ARCHIVE_HUB`) + regional monthly climatology | `/api/v1/weather/history` never fails with HTTP 503 when archive is unreachable; returns `HISTORICAL_ARCHIVE_HUB` with hub name, distance km, date range, and `limitations`. | **Offline Spray Lock:** When weather falls back to Tier 4 climatology (`fallback_level >= 4`), `/api/v1/weather/spray-window` & `build_unified_field_advisory` force `is_safe_now = False` pending visual wind/sky inspection. |
| **Market Price Intelligence** (`/api/v1/mandi/rates`, `/api/v1/mandi/rates/{commodity}`, `/api/v1/mandi/prices`, `resolve_market`) | AGMARKNET / `data.gov.in` live arrivals (`OBSERVED`) | **1.** Live AGMARKNET records<br>**2.** Farmer local offer (`USER_REPORTED`) / DB `MandiPriceModel` rows (`HISTORICAL`)<br>**3.** Local Verified Archives (`HistoricalArchiveService`): **TN Cotton APMC 2010–2025** wholesale INR/quintal & **WFP India 2026-10-15** consumer retail context<br>**4.** Comparable MSP / APMC regional price bands (`MODEL_ESTIMATED`) | Strictly separates consumer retail (`INR/kg`) from wholesale APMC (`INR/quintal`); never raises HTTP 404 on `/mandi/rates/{commodity}` or returns `status="UNAVAILABLE"` on `/mandi/prices`. | Carries explicit `limitations` advising moisture & grade deduction verification with local buyers. |
| **Pest & Disease Risk Screening** (`/api/v1/intelligence/disease-risk/{field_id}`, `DiseaseRiskService`) | Crop type + weather (`T`, `RH`, `rain`) + GDD phenology + `FarmerObservationModel` + optical stress | Evaluates ICAR/TNAU pathogen & sucking/borer pest pressure across **Paddy, Cotton, Maize/Corn, Wheat, Groundnut, General**; incorporates farmer scouting keywords & low NDVI flags. | Always tagged `information_type="RULE_BASED_SCREENING"` with explicit limitation: `"NOT a visual leaf pathology diagnosis"`. | **Spray Gate Coupling:** Suppresses immediate foliar spray suggestions when `spray_safe_now == False`, prioritizing W-pattern scouting, pheromone/sticky traps, and draining. |
| **Irrigation, Fertilizer, Sowing, Crop Suitability & Yield** | Field geometry, soil texture, sowing date, Soil Health Card NPK, `FarmerObservationModel` | Multi-tier fallbacks across `IrrigationEngine`, ICAR/TNAU `fertilizer_calculator`, `SeedSowingEngine`, LightGBM `crop_yield_regressor` + 90% conformal interval, `crop_suitability_classifier` OOD envelope (`>2.5 deg`), and KVK/TNAU knowledge service. | Unified metadata contract (`prediction_horizon`, `geographic_resolution`, `fallback_method`, `limitations`) standardized in `build_variable_assessment`. | Zero-area parcels withhold bulk fertilizer kg (`urea_total_kg = 0.0`, `provisional = True`) and water volume; non-agricultural parcels stay blocked by `LandValidationService`. |

---

## 2. Files Added & Modified

### Backend & ML Infrastructure
- **Created:** `backend/services/historical_archive_service.py` — ERA5-Land 12-hub nearest-hub archive fallback (`era5_daily_all_hubs.csv`) and market archive lookup (`tn_cotton_weekly_2010_2025.csv`, `wfp_food_prices_ind.csv`, `agmarknet_7d_panel.csv`).
- **Created:** `backend/services/disease_risk_service.py` — ICAR/TNAU agronomic weather + stage + observation pest/disease risk screening service with spray-lock enforcement.
- **Updated:** `backend/services/unified_intelligence_service.py` — Standardized `prediction_horizon`, `geographic_resolution`, `fallback_method`, `limitations` in `build_variable_assessment`; added `resolve_vegetation`, market Tier 3 verified archives, soil hydraulic enrichment, fixed Tier 3B non-NWP cache promotion bug, and wired `disease_risk` + offline spray lock in `build_unified_field_advisory`.
- **Updated:** `backend/main.py` & `backend/schemas.py` — Added `GET /api/v1/intelligence/disease-risk/{field_id}`; upgraded `/satellite/health/{field_id}`, `/satellite/moisture/{field_id}`, `/weather/history`, `/weather/spray-window`, `/mandi/rates`, `/mandi/rates/{commodity}`, and `/mandi/prices` to eliminate HTTP 404/503/empty dead ends.
- **Created:** `backend/test_zero_empty_intelligence.py` — 6 comprehensive outage, ML-failure, OOD coordinate, anti-IDOR, and spray-lock tests.

### Web Application (`web/`)
- **Updated:** `web/src/components/InfoBadge.tsx`, `web/src/types/api.ts` — Added badges & types for `RULE_BASED_SCREENING`, `CANOPY_SCREENING_FALLBACK`, `HISTORICAL_ARCHIVE`, and `disease_risk_detail`.
- **Updated:** `web/src/pages/SatelliteYieldPage.tsx`, `web/src/pages/WeatherPage.tsx`, `web/src/pages/AdvisoryPage.tsx`, `web/src/pages/DashboardPage.tsx` — Eliminated `"Waiting for clear sky view"`, `"No clear image yet"`, `"No clear-sky satellite photo..."`, `"7-day rain bars are unavailable right now"`, and `"Unavailable"` strings; added Pest & Disease Screening card and Cloud-Obstructed Orbit Fallback cards.
- **Updated:** `web/src/test/GeoPulseWeb.test.tsx` — Added Vitest regression for `MODEL_ESTIMATED` canopy screening + `RULE_BASED_SCREENING` disease risk display.

### Native Android Application (`app/`)
- **Updated:** `app/src/main/java/com/geopulse/app/network/NetworkModels.kt` — Added `limitations` on `SoilMoistureDto` and `DiseaseRiskDetailDto` on `UnifiedFieldAdvisoryDto`.
- **Updated:** `app/src/main/java/com/geopulse/app/util/SecondaryScreenModels.kt` — Added explicit `CANOPY_SCREENING_FALLBACK` state handling in `evaluateSatelliteVigorUi` while preserving `"UNAVAILABLE"` unit honesty checks.
- **Updated:** `app/src/main/java/com/geopulse/app/GeoComponents.kt` & `Screen7Activity.kt` — Removed `smOffline` suppression bug (`fallbackLevel >= 5`); eliminated `"Unavailable"` / `"கிடைக்கவில்லை"` / `"தகவல் இல்லை"` dead-end UI strings across Satellite, Soil Moisture, Irrigation, Spray Window, Sowing, Market, Agronomist, and `ClassificationBadge`; surfaced `diseaseRiskDetail` EN/TA card.
- **Updated:** `app/src/test/java/com/geopulse/app/RealWorldMapAndDataRegressionTest.kt` — Verified `CANOPY_SCREENING_FALLBACK` UI state never emits `"Unavailable"`.

---

## 3. Verification Results (Post-Final-Edit)

- **Python Compilation:** `backend\.venv-ml\Scripts\python.exe -m compileall -q` across backend modules -> **Exit `0`**.
- **Backend + ML Test Suites (`backend/`):** 13 suites (`test_zero_empty_intelligence`, `test_unified_ai_intelligence`, `test_satellite_p0_fixes`, `test_open_meteo_no_fabrication`, `test_provider_health_honesty`, `test_scientific_rigor`, `test_land_validation`, `test_agricultural_prediction_engine`, `test_data_integrity_security`, `test_field_security_regression`, `test_multi_user_isolation`, `test_phase1_security_remediation`, `ml.tests.test_ml_suite`) using isolated SQLite test DB (`DATABASE_URL=sqlite:///./test_zero_full.db`) -> **`108` tests run, `108` passed, `0` failures, `0` errors**.
- **Web Application (`web/`):**
  - `npx vitest run` -> **`20/20` tests passed** (`GeoPulseWeb.test.tsx`).
  - `npx tsc --noEmit && vite build` -> **`0` TypeScript errors, production bundle built cleanly**.
- **Native Android (`app/`):**
  - `.\run_gradle.bat testDebugUnitTest --rerun-tasks` -> **`BUILD SUCCESSFUL`, `7` test files, `46` JUnit tests, `0` failures, `0` errors, `0` skipped**.
- **Frozen Release Artifacts:**
  - `git rev-parse v1.0.0-rc1` -> `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` (unchanged).
  - `app/build/outputs/apk/release/app-release.apk` SHA-256 -> `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (unchanged).
