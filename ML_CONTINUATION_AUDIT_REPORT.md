# GeoPulse ML — Scientific Audit, Reproduction & Hardening Report (`ML_CONTINUATION_AUDIT_REPORT.md`)

> **Date:** `2026-12-08` | **Status:** All `17` models audited, reproduced/retrained with leakage-free validation selection, benchmarked against fresh `2025–2026` real datasets, integrated across Backend + Web + Android, and strictly reclassified for production readiness.

---

## 1. Scientific Audit Defects Found & Resolved
1. **Test-Set Calibration Peeking Removed:** Legacy `train_crop_and_yield.py` and `train_hydrology_weather_spray_sowing.py` compared raw vs calibrated probabilities on `test` metrics (`cal_test_metrics <= raw_test_metrics`) and `train_sentinel_vegetation.py` selected algorithms directly on `test`. All training modules now use 5-fold CV calibration on `train` or strict `train / val / untouched test` 3-way splits (`<= val` selection only).
2. **Crop Suitability Coordinate Memorization & ICRISAT `-1.0` Sentinel Fix:**
   - Removed `-1.0` missing-area sentinels in `builders.py` (previously collapsed `crop_share` max from `1.4503` -> **`1.0`**).
   - Removed raw `latitude`/`longitude` from `crop_suitability_classifier v2.0.0` (`21` pure agro-climate features across `179` districts / `18` states): State `GroupKFold` accuracy jumped **`0.5687 -> 0.6557`**, while Unseen-District Spatio-Temporal (`2015–2017`) reached **`0.7649`** (`Macro-F1 0.5570`) and Chronological Test (`n=532`) achieved **`0.8139`** (`Top-2 0.9530`, `Macro-F1 0.7114`).
   - Reclassified honestly to **`APPROVED_PRODUCTION_REGIONAL_ENVELOPE`** with a hard runtime `2.5°` ICRISAT envelope check in `MLInferenceService.predict_crop_suitability`.
3. **Soil Moisture Spatial Integrity Catch (`12` Indian Hubs, `30,322` rows):**
   - Expanding ERA5-Land from `9` TN hubs -> **`12` Indian hubs** (`+ap_guntur`, `+pb_ludhiana`, `+mh_nagpur`) and adding strict Leave-One-Hub-Out (`LOHO`) validation exposed that `t+3d` slightly trailed Persistence across unseen non-TN hubs (`LOHO mean MAE 0.0152 vs 0.0151`)!
   - Automatically downgraded **`soil_moisture_root_t3_regressor` -> `REJECTED_BASELINE_NOT_BEATEN`** (returning `None` at runtime instead of masking failure), while promoting **`soil_moisture_root_t1_regressor v2.0.0` (`APPROVED_PRODUCTION_REANALYSIS`, Test `MAE 0.0050, R² 0.9852, cov 91.09%`, LOHO `0.0056 vs 0.0061`)** explicitly flagged `is_in_situ_sensor=False`.
4. **Crop Yield Expansion & Transparency (`179` districts, `15,710` rows):**
   - Overall Test (`n = 1,692`): **MAE `0.4876 t/ha`, RMSE `0.8090`, R² `0.9011`** (beating `District3YrRollingMean` `0.5094`). Beat rolling-mean baseline on `Cotton` (`0.2218` vs `0.2357`), `Groundnut` (`0.3624` vs `0.3706`), `Sugarcane` (`1.1434` vs `1.1904`), and `Wheat` (`0.3271` vs `0.3783`), and tied `Rice` (`0.4100` vs `0.4095`, `R² 0.7260`). Explicit Cotton Bt/irrigation variance caveat documented and `is_parcel_measured=False` enforced.
5. **Upgraded Market Data (`2010–2026-10`) & Honest Market Downgrades:**
   - `api.data.gov.in` timed out at `15s` on both `AGMARKNET_API_KEY` and `DATA_GOV_IN_API_KEY`.
   - Ingested **WFP / India Dept. of Consumer Affairs (`1994–2026-10-15`, `69,583` panels)** and **Zenodo `20152373` TN Cotton Salem/Perambalur (`2010–2025`, `1,646` weeks)**. Both persistence benchmarks proved strong on random-walk monthly/weekly horizons (`WFP Test MAE 1.4745 vs 1.4195`, `Cotton 220.24 vs 209.87`), so both new models were honestly gated as `RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE`, and `2012–2017` AGMARKNET models were downgraded to **`HISTORICAL_BASELINE_2017_ONLY`**.
6. **Sentinel-2 Expansion & Rare-Event Risk Pruning:**
   - Expanded Sentinel-2 COG ingestion to **`12` Indian parcels (`136` scenes, `99` pairs)**; audited `IsolationForest` against physical soil moisture/NDVI stress (downgraded to **`RESEARCH_PROTOTYPE_UNSUPERVISED`**) and kept `next_ndvi` at **`RESEARCH_PROTOTYPE`** (`MAE 0.0710 vs 0.0715`).
   - Downgraded rare-class ERA5 classifiers with `F1 < 0.50 / PR-AUC < 0.40` (`weather_heavy_rain_48h_classifier` `F1=0.3144`, `spray_morning_window_classifier` `F1=0.3670`) to **`RESEARCH_PROTOTYPE_LOW_PRECISION`** so NWP & `evaluate_spray_safety` govern safety.
7. **Disease & Fertilizer Pipelines (`ingest_disease.py`, `ingest_fertilizer_trials.py`):**
   - Verified `112` deduplicated PIL-checked `CC0` PlantVillage images (`66/23/23` splits) with clinical diagnosis disabled; verified `224` replicated `CC0` Zenodo `5026751` N-rate yield plots (`0–275 kg/ha`) while preserving `FertilizerCalculator` ICAR/TNAU STCR rules.

---

## 2. Production Readiness Summary (`17` Cards / `26` Artifacts Preserved)
- **Active in Production (`6`):** `crop_suitability_classifier v2.0.0` (`APPROVED_PRODUCTION_REGIONAL_ENVELOPE`), `crop_yield_regressor v2.0.0` (`APPROVED_PRODUCTION_DISTRICT_BENCHMARK`), `soil_moisture_root_t1_regressor v2.0.0` (`APPROVED_PRODUCTION_REANALYSIS`), `weather_heat_stress_48h_classifier v2.0.0` (`APPROVED_PRODUCTION`), `weather_dry_spell_7d_classifier v2.0.0` (`APPROVED_PRODUCTION`), `sowing_establishment_classifier v2.0.0` (`APPROVED_PRODUCTION`).
- **Gated / Research / Pipeline-Only (`11`):** `soil_moisture_root_t3_regressor` (`REJECTED_BASELINE_NOT_BEATEN`), `weather_heavy_rain_48h_classifier`, `spray_morning_window_classifier`, `wfp_india_monthly_price_regressor`, `tn_cotton_weekly_price_regressor`, `sentinel2_vegetation_anomaly_detector`, `sentinel2_next_ndvi_regressor`, `mandi_price_7d_regressor` & `mandi_direction_7d_classifier` (`HISTORICAL_BASELINE_2017_ONLY`), `disease_pest_intelligence` (`DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED`), `fertilizer_response_model` (`SCIENTIFIC_ENGINE_PRESERVED`).

---

## 3. Verification Matrix & Outstanding Infrastructure Blockers
- **PostgreSQL 18 Blocker (Item 8):** `C:\Program Files\PostgreSQL\18\bin` on the Windows workstation lacks `initdb.exe` / `pg_ctl.exe`, `C:\Program Files\PostgreSQL\18\data` returns `Access is denied`, `sc.exe query postgresql-x64-18` reports `FAILED 1060` (service absent), and TCP `127.0.0.1:5432` refuses connections (`docker` absent, `wsl` has no distros). Therefore `test_concurrent_worker_duplicate_prevention` remains **`skipped=1`** locally until PostgreSQL 18 is provisioned by an administrator.
- **Automated Test Suites Executed Cleanly:**
  - Backend + ML CI (`15` suites via `backend\.venv-ml`): `compileall` clean + **`Ran 155 tests in 34.050s — OK (skipped=1)`**
  - Web (`web/` via `cmd /c`): `tsc --noEmit` + `vitest run` (**`19 passed (19)`**) + `vite build` (`18.94s`, exit `0`)
  - Android (`.\run_gradle.bat testDebugUnitTest --rerun-tasks`): **`BUILD SUCCESSFUL` (`46` tests across `7` XML files: `0` failures, `0` errors, `0` skipped)**
- **Live HTTP + Concurrency + Browser Verification:**
  - Live Uvicorn (`127.0.0.1:8000`) + `verify_live_backend.py`: all `7` ML/intelligence endpoints returned `HTTP 200` + `12` parallel requests all returned `200`, validating `is_parcel_measured=False`, `is_in_situ_sensor=False`, `predicted_t3d_awc_pct=None`, and `InferenceMonitor` counts.
  - Live Vite Web UI (`http://127.0.0.1:5173`) browser verification (`BROWSER_HOST_FACTS` verified): zero JS console errors, zero HTTP `>= 500` responses, honest Estimated/Benchmark wording confirmed across Advisory, Satellite/Yield, and Nutrition/Market.
- **Frozen Tag & Release Binary Integrity:** `v1.0.0-rc1` (`2f54e627...`) & `app-release.apk` SHA-256 (`0D7C2198...`) remain untouched.
