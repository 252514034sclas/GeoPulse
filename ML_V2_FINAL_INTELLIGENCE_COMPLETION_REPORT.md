# GeoPulse ML v2.0.0 — Final Intelligence Completion & Live Emulator Verification Report

**Date:** `2026-12-08`  
**Status:** **Completed & Verified across Backend (`23/23` + `74/74`), Web (`20/20` Vitest + TypeScript + Vite Build), Android Unit Tests (`46/46`), and Live Android Emulator (`Pixel_10_Pro`, Android 17)**  
**Release Freeze Integrity:**
- Frozen tag `v1.0.0-rc1`: `2f54e627bf4de272bebd04ec730a6aa32cc2a4ae` (**Unchanged**)
- Release APK `app/build/outputs/apk/release/app-release.apk` SHA-256: `0D7C21986BB2C8EBE4C7BD56E0303464AC9453966B38C2D0D1E07C48BB7E1850` (**Unchanged**)
- Live Runtime Database State: Running host backend (`PID 17868`) operates against local SQLite `backend/geopulse.db` (PostgreSQL TCP port `5432` was not active on host; no PostgreSQL verification is claimed).

---

## 1. Engine-Wide Fallback Matrix (`FallbackMatrixService`)
- Implemented `backend/services/fallback_matrix_service.py` covering **all `17` ML model registry entries** plus the **non-ML ICAR/FAO-56 agronomic engine (`18` total engines)** across all 8 required dimensions: primary ML model & readiness status, primary real-world data source, alternative real-world sources, historical/regional fallback, scientific calculation fallback, safe farmer-facing output when models are unavailable, data freshness & confidence, and prediction-prevention conditions.
- Exposed live via `GET /api/v1/intelligence/fallback-matrix` and cross-referenced in `GET /api/v1/ml/registry` under `"fallback_matrix_summary"`.

---

## 2. Unified Engine Response Contract (`unified_contract.py`)
- Implemented `backend/services/unified_contract.py` (`ContractResultType`: `OBSERVED`, `ML_PREDICTED`, `REANALYSIS_ESTIMATED`, `SCIENTIFICALLY_CALCULATED`, `HISTORICAL_ESTIMATE`, `RULE_BASED`) and `build_unified_contract`.
- Preserves missing telemetry/pixels cleanly as `None` (never coerces missing observations to `0`), omits arbitrary uncalibrated percentage confidence scores, and sets `model_name=None` / `model_version=None` when rule, historical, or scientific fallbacks run.
- Wired `contract` across direct & unified endpoints in `backend/main.py` and `backend/services/unified_intelligence_service.py` (including `/api/v1/satellite/health/{field_id}`, `/api/v1/satellite/moisture/{field_id}`, `/api/v1/weather/current`, `/api/v1/weather/spray-window`, `/api/v1/fields/{field_id}/sowing-recommendation`, `/api/v1/mandi/prices`, `/api/v1/fertilizer/calculate`, `/api/v1/fields/{field_id}/irrigation`, `/api/v1/intelligence/crop-recommendation`, `/api/v1/intelligence/weather-risks`, and `/api/v1/intelligence/disease-risk/{field_id}`).

---

## 3. Domain Scientific Audits, Expansions & Governance Completion

### A. Crop Disease & Pest Risk Screening (`DiseaseRiskService`)
- Upgraded `backend/services/disease_risk_service.py` while keeping `PlantVillage` image classification strictly gated (`image_classification = {"enabled": False, "status": "GATED_NOT_ENABLED"}`).
- Enforces the 4-way distinction across backend, Web (`AdvisoryPage.tsx`), and Android (`GeoComponents.kt`, `NetworkModels.kt`):
  1. Environmental hygrothermal drivers (`_magnus_dewpoint_c`, `leaf_wetness_proxy`, `_season_and_zone_context`).
  2. Unconfirmed possible symptoms (`possible_symptoms`).
  3. Clinical confirmation explicitly withheld (`diagnosis_confirmed: False`, `confirmed_diagnosis: None`).
  4. Preventive scouting & IPM guidance (`recommended_scouting_and_ipm`).

### B. Fertilizer Trial Feasibility & Soil Assumptions
- Audited `n=224` validated US Rice plots across `10` site-years (`backend/ml/evaluation/fertilizer_feasibility_audit.json`): Leave-One-Site-Year-Out CV (`n=214`) yielded Mean baseline `MAE 35.40 g`, Ridge `MAE 33.44 g (R² -0.0171)`, and RandomForest `MAE 33.42 g (R² 0.0008)`.
- Confirmed ISRIC SoilGrids REST probe (`HTTP 200`), preserved authoritative ICAR/TNAU STCR deterministic calculations, enforced zero-area safety lock (`0.0` kg bulk output when `area_acres <= 0`), and exposed explicit baseline `soil_assumptions` (`assumed_ph_range`: `6.5 - 7.5`, `assumed_organic_carbon`: `Medium (~0.5%)`) across API, Web (`NutritionMarketPage.tsx`), and Android (`GeoComponents.kt`).

### C. Market Deep Generalization & Stale Archive Controls
- Audited `backend/ml/evaluation/market_deep_evaluation.json`:
  - **TN Cotton (2010–2025):** `1w` Persistence `RMSE 257.459` vs RF `258.633`; `4w` Persistence `RMSE 379.316` vs RF `405.593`; LODO `Perambalur 211.029 vs 241.266`, `Salem 692.081 vs 699.653`.
  - **WFP India (2026-10, `n=105`/commodity):** Seasonal median only beat persistence on `Potatoes` (`1.234 vs 1.575 INR/kg`).
- Kept weak models gated; surfaced `latest_verified_observation`, `observation_date`, `age_days`, `is_stale_archive`, and prominent `stale_warning` notices across API, Web, and Android.

### D. Weather & Morning Spray Calibration Audit
- Audited `backend/ml/evaluation/weather_spray_deep_audit.json`:
  - `weather_heavy_rain_48h_classifier` (`n=4,020`, `pos_rate=5.6%`): `PR-AUC 0.288`, `Brier 0.0489`, peak `F1 0.3459 @ 0.25` vs deterministic `10mm` `F1 0.298`; per-hub `PR-AUC 0.0823–0.602`.
  - `spray_morning_window_classifier` (`n=4,008`, `pos_rate=4.32%`): `PR-AUC 0.3172`, `Brier 0.0344`, peak `F1 0.3846 @ 0.20`; per-hub `PR-AUC 0.1531–0.6274`.
- Both remain safely gated (`RESEARCH_PROTOTYPE_LOW_PRECISION`) behind live Open-Meteo NWP and deterministic `evaluate_spray_safety` rules.

### E. Sentinel-2 Optical Expansion & Spatial Generalization
- Expanded raw Copernicus STAC L2A observations (`backend/ml/datasets/raw/sentinel2/sentinel2_observations.csv`) to `150` cloud-masked COG scenes across `15` Indian parcels through `2026-10-04`, while Leave-One-Parcel-Out CV (`n=99` sequential pairs across `12` ERA5-paired parcels in `backend/ml/evaluation/satellite_deep_audit.json`) confirmed Persistence `MAE 0.0723` (`RMSE 0.1135`) vs RF `MAE 0.0923` (`RMSE 0.1215`).
- Kept `sentinel2_next_ndvi_regressor` gated as `RESEARCH_PROTOTYPE`; cloudy parcels serve latest verified optical scene or agro-climatic canopy screening with `ndvi_value=None` (never fabricated).

---

## 4. Emulator & UI Defect Fixes Applied
1. **SQLite Runtime Column Migration (`backend/main.py`):** Extended `apply_phase1_schema_migrations()` to idempotently add `soil_type` and all 6 `land_validation_*` columns on live SQLite `geopulse.db`, resolving `HTTP 500` on `/api/v1/fields` and `/api/v1/fields/geojson`.
2. **Weather Adapter Outage Resilience (`backend/services/unified_intelligence_service.py`):** Wrapped `NasaPowerAdapter.get_agroclimatology` in `try/except` so dual Open-Meteo + NASA POWER outages cleanly cascade to Tier 3/4 climatology instead of raising an unhandled exception.
3. **Android Stale Token & Startup Guard (`ApiClient.kt`, `MainActivity.kt`, `Screen7Activity.kt`, `SplashActivity.kt`):** Emits `sessionExpired` on HTTP `401` for non-`/auth/` calls, clears stale sessions, guards FCM registration, and redirects cleanly to `LoginActivity`.
4. **Zero-Empty-Intelligence Android Map, KPI Cards & Pluralization (`backend/main.py`, `InteractiveSatelliteFarmMap.kt`, `PremiumComponents.kt`, `Screen7Activity.kt`, `seed_sowing_engine.py`):**
   - Eliminated `"No Observation"`, `"Not available"`, `"No Obs."`, and `"Unmeasured"` across `/api/v1/fields/geojson` and Android map/telemetry cards.
   - Prevented badge overflow clipping on Home map card (`"My Parcel 1"` + `"Canopy Screening"` / `"Revisit screening · Climate Screening"`) and 3-column Fields KPI pills (`"Canopy Stress Watch"`), and fixed `"1 standard bag"` singular grammar.

---

## 5. Verification Results (Post-Final Edit)
- **Backend ML v2 + Zero-Empty + ML Suite (`test_ml_v2_completion`, `test_zero_empty_intelligence`, `ml.tests.test_ml_suite` with isolated SQLite DB):** `Ran 23 tests in 7.564s — OK` (`0` failures, `0` errors).
- **Backend Core Engines (`test_agricultural_prediction_engine`, `test_unified_ai_intelligence`, `test_weather_accuracy_audit`, `test_land_validation`, `test_notification_audit` with isolated SQLite DB):** `Ran 74 tests in 7.239s — OK`.
- **Web (`web/`):** `npx vitest run` (`20/20` tests passed in `GeoPulseWeb.test.tsx`), `npx tsc --noEmit` + `vite build` exited `0` (`dist/` built cleanly).
- **Android (`app/`):** `testDebugUnitTest` + `installDebug` exited `0` (`46` JUnit tests across 7 suites: `0` failures, `0` errors, `0` skipped), verified live on `emulator-5554` against `127.0.0.1:8000` with `HTTP 200 OK` across `/dashboard`, `/fields/geojson`, `/weather/current`, `/weather/spray-window`, `/satellite/health/27`, `/satellite/moisture/27`, and `/notifications/devices/register`.
