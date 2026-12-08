# GeoPulse ML — Honest Limitations, Gaps & Failure-Mode Documentation (`ML_LIMITATIONS.md`)

> GeoPulse records every dataset gap, scale boundary, connectivity constraint, and failure mode transparently so engineers, evaluators, and farmers never mistake a regional or modeled signal for measured field ground truth.

---

## 1. Ground-Truth Data Gaps in Application Databases
- **`0` Field Harvest Weight Records:** Inspection of `backend/geopulse.db` (`26` users, `26` fields) and `geopulse.db` (`1` user, `8` fields) confirmed `0` `farmer_observations` rows. Consequently:
  - `crop_yield_regressor` is trained on **district-season ICRISAT averages (`1990–2017`)**, not parcel-level yield weights. When a parcel lacks prior yield history, inference seeds lag yield from regional averages and widens conformal intervals (`1.15x`).
- **`0` In-Situ Soil Moisture Sensors / Soil Tests:** Because `0` physical TDR/tensiometer probe logs and `0` `soil_test_npk` rows exist, `soil_moisture_root_t1_regressor` and `t3_regressor` calibrate against **ECMWF ERA5-Land `7–28 cm` reanalysis**, which cannot observe localized canal or borewell irrigations unless logged by the farmer.
- **`0` Labeled Crop Pathology / Pest Images:** `disease_pest_intelligence` remains strictly `DATA_INSUFFICIENT_PIPELINE_READY`. Weather-conducive fungal/pest humidity advisories are never labeled as visual disease diagnoses.
- **`0` Paired Fertilizer Response Trials:** `fertilizer_response_model` remains `SCIENTIFIC_ENGINE_PRESERVED` (ICAR/TNAU STCR tables) and is explicitly prohibited from synthetic rule distillation.

---

## 2. External Data & API Connectivity Constraints
1. **Live `api.data.gov.in` Key Returned `HTTP 403` (`"Key not authorised"`):**
   - Because live AGMARKNET API requests fail with `403` / `20–40s` timeouts, market ML models (`mandi_price_7d_regressor`, `mandi_direction_7d_classifier`) were trained on genuine **`2012–2017` AGMARKNET daily records (`181,667` panels across `134` markets)** predicting *relative log-return* (`log(P_{t+7}/P_t)`) rather than absolute inflation-era INR levels.
   - **Runtime Requirement:** Live 7-day projections depend on a valid live mandi spot price (`mandi_prices`, user-reported prices, or renewed `AGMARKNET_API_KEY`); if spot price `<= 0` or the commodity is outside the 6 trained commodities (`Rice`, `Maize`, `Wheat`, `Soyabean`, `Black Gram Urd Beans`, `Green Gram Moong`), `MLInferenceService` sets `fallback_used = True`.
2. **ISRIC SoilGrids v2 (`rest.isric.org`) Timed Out (`20s`):**
   - Remote soil grid enrichment timed out during acquisition; `fertilizer_calculator.py` relies on farmer Soil Health Card inputs or crop/soil defaults.
3. **Hourly Open-Meteo ERA5 Endpoint Rate-Limited (`HTTP 429`):**
   - Daily ERA5 archive succeeded (`22,741` clean rows across hubs), while high-volume hourly bursts triggered `HTTP 429`. Spray suitability targets (`spray_morning_window_classifier`) therefore use daily ERA5 physical wind/gust/rain/Stull $\Delta T$ thresholds and remain hard-gated by real-time hourly `weather_engine.evaluate_spray_safety`.
4. **ISRO Bhoonidhi EOS-04 SAR Moisture `NOT_IMPLEMENTED`:**
   - `IsroBhoonidhiAdapter.authenticate()` succeeded live (JWT returned), and optical LISS-III catalog/download exists, but radar backscatter soil-moisture inversion is not implemented.

---

## 3. Geographic, Crop & Sample-Size Boundaries
- **India Spatial Envelope (`6–38°N, 68–98°E`):** Coordinates outside India trigger an explicit OOD flag and `status = "OUT_OF_REGION_PROVISIONAL"` / `fallback_used = True`.
- **Cross-State Shift in Crop Suitability:** While `crop_suitability_classifier` achieves `0.8409` chronological test accuracy within trained districts, 5-fold State `GroupKFold` drops to `0.5687` mean accuracy (`0.3412` Macro-F1), proving unseen agro-economic states differ substantially from trained states.
- **Crop Coverage Limits:**
  - `crop_suitability_classifier` & `crop_yield_regressor` cover **only `5` staple crops** (`Rice`, `Wheat`, `Cotton`, `Groundnut`, `Sugarcane`). Vegetables, pulses, banana, and horticultural crops automatically trigger `fallback_used = True` back to static benchmarks/advisories.
  - `Cotton` held-out yield R² is modest (`0.1891`, conformal coverage `0.7972` vs nominal `0.90`), reflecting non-climate pest/boll-worm and cultivar variance.
- **Sentinel-2 Next-NDVI Prototype (`42` Pairs `< 80` Threshold):** `sentinel2_next_ndvi_regressor` achieved test `R² = 0.6336` (`MAE = 0.0541`), but covers only `56` scenes (`42` sequential pairs `<=90d`) across `4` Tamil Nadu parcels. It is explicitly held at `RESEARCH_PROTOTYPE_SMALL_SAMPLE` and NOT promoted into primary runtime advice until `>= 80` pairs are harvested.
- **Unsupervised Vegetation Anomaly Detector (`IsolationForest`):** `sentinel2_vegetation_anomaly_detector` flags statistical canopy-weather outliers (`18.75%` on `16` test scenes) without ground-truth SPAD/stress labels, so anomaly alerts are diagnostic flags rather than proven pathology diagnoses.

---

## 4. Infrastructure & Deployment Limitations
- **Local PostgreSQL Service Stopped:** Local verification on Windows used isolated ephemeral SQLite because PostgreSQL `127.0.0.1:5432` was stopped; thus `test_production_delivery_closure.py::test_concurrent_worker_duplicate_prevention` (PostgreSQL advisory lock test) was **skipped (`skipped=1`)** locally and requires validation against a live PostgreSQL instance before production rollout.
- **32-bit vs. 64-bit Python on Windows:** The pre-existing `backend/venv` runs **32-bit Windows Python 3.11.1**, which cannot install binary wheels for `scikit-learn`, `lightgbm`, or `xgboost`. ML training and full ML inference on Windows require 64-bit `backend\.venv-ml` (`Python 3.11.18 x86_64`), whereas CI and Linux containers (`ubuntu-latest`) install natively on 64-bit Linux.
- **Android / Web Verification Scope:** After adding optional ML cards and DTO fields, Android `46` JUnit tests and Web `19` Vitest tests + TypeScript + Vite production build passed; physical handset/browser UI screenshot re-capture was not re-run specifically for the new optional ML chips.
