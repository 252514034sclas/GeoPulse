# GeoPulse ML — Model Cards (`ML_MODEL_CARDS.md`)

> Formal model governance documentation matching `backend/ml/registry/*.json` and `FallbackMatrixService` as of `2026-12-08` (`17` registered ML entries + `1` non-ML ICAR/FAO-56 scientific engine: **`6` production-approved domain-scoped models**, **`2` historical-2017 baselines**, **`1` persistence-rejected (`t+3d`)**, **`6` gated research prototypes**, **`2` clinical/trial pipelines**). Every production and degraded fallback response conforms to the Task 7 `build_unified_contract` schema.

---

## 1. `crop_suitability_classifier` (`v2.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION_REGIONAL_ENVELOPE` (`ml/models/crop_suitability_classifier__2.0.0.joblib`)
- **Dataset & License:** ICRISAT District-Level Database (`1990–2017`, `179` districts) + NASA POWER Agroclimatology (`MIT / ICRISAT DLD + NASA Open Data`)
- **Splits (`3,628 / 526 / 532`):** Pure climate features only (raw `latitude`/`longitude` removed in `v2.0.0`); District-Group / Chronological holdouts.
- **Intended / Prohibited Use:** Ranks regional seasonal crops within `2.5°` of the ICRISAT training envelope (`fallback_used=True` outside India); adjusted transparently for parcel soil texture and Soil Health Card NPK when provided. Never claims unmeasured plot chemistry.

## 2. `crop_yield_regressor` (`v2.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION_DISTRICT_BENCHMARK` (`ml/models/crop_yield_regressor__2.0.0.joblib`)
- **Dataset & Splits (`12,227 / 1,791 / 1,692`):** ICRISAT DLD + NASA POWER `179` districts; `log1p` LightGBM + per-crop 90% conformal bands.
- **Intended / Prohibited Use:** Emits `DISTRICT_SCALE_BENCHMARK` (`is_parcel_measured=False`); suppresses bulk field tonnage if `area_acres <= 0`; falls back to ICAR/TNAU benchmark ranges (`_YIELD_BENCHMARKS_TONNES_PER_HA`).

## 3. `soil_moisture_root_t1_regressor` (`v2.0.0`) & 4. `soil_moisture_root_t3_regressor` (`v2.0.0`)
- **Dataset & Splits (`21,766 / 4,380 / 3,984`):** Open-Meteo ERA5-Land `12` Indian hubs (`2020–2026`, `CC BY 4.0`).
- **`t+1d` (`APPROVED_PRODUCTION_REANALYSIS`):** RandomForest delta + 90% conformal interval (`is_in_situ_sensor=False`, `REANALYSIS_MODEL_ESTIMATED`), clipped to hydraulic bounds `[0.04, 0.55] m³/m³`.
- **`t+3d` (`REJECTED_BASELINE_NOT_BEATEN`):** Failed 12-hub Leave-One-Hub-Out validation (`0.0152` vs Persistence `0.0151`); strictly gated (`None`) at runtime in favor of deterministic FAO-56 depletion + rainfall deferral.

## 5–9. ERA5 Agro-Weather Risk, Sowing & Spray Classifiers (`v2.0.0`)
Shared Open-Meteo ERA5 `12`-hub chronological split (`21,766` train / `4,380` val / `4,008–4,020` test `2026+`):
- **5. `weather_heat_stress_48h_classifier` (`APPROVED_PRODUCTION`, `XGBoost`):** `ROC-AUC 0.959` (`Tmax >= 37.5°C`). Active advisory hazard flag.
- **6. `weather_dry_spell_7d_classifier` (`APPROVED_PRODUCTION`, `LogisticRegression`):** `ROC-AUC 0.8429` (`rain < 5 mm` over `7d`). Active advisory hazard flag.
- **7. `sowing_establishment_classifier` (`APPROVED_PRODUCTION`, `RandomForest`):** `ROC-AUC 0.8219` (`14d` moisture adequacy). Active on `/sowing-recommendation` & `/weather-risks`.
- **8. `weather_heavy_rain_48h_classifier` (`RESEARCH_PROTOTYPE_LOW_PRECISION`, `RandomForest`):** Audited `PR-AUC 0.288`, `Brier 0.0489`, positive rate `5.6%`, best threshold `0.25` (`F1 0.3459`, `Precision 0.2909`, `Recall 0.4267` vs deterministic `10mm` `F1 0.298`), per-hub PR-AUC `0.0823–0.602`. **Gated** (`weather_spray_deep_audit.json`); live NWP forecasts remain authoritative.
- **9. `spray_morning_window_classifier` (`RESEARCH_PROTOTYPE_LOW_PRECISION`, `XGBoost`):** Audited `PR-AUC 0.3172`, `Brier 0.0344`, positive rate `4.32%`, best threshold `0.20` (`F1 0.3846`, `Precision 0.316`, `Recall 0.4913` vs persistence `F1 0.2586`), per-hub PR-AUC `0.1531` (`tn_tirunelveli`) to `0.6274` (`tn_tiruppur`). **Gated**; deterministic `evaluate_spray_safety` & Stull Delta-T safety rules remain authoritative.

## 10–13. Market Price & Direction Models
- **10. `wfp_india_monthly_price_regressor` (`v2.0.0`, `RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE`):** WFP / Dept. Consumer Affairs (`2010–2026-10`, `68,303 / 440 / 840`). Deep audit (`market_deep_evaluation.json`): across `n=105` test points per commodity, seasonal median only beats random-walk persistence on `Potatoes` (`1.234 vs 1.575 INR/kg`). Surfacing uses `latest_verified_observation`, `observation_date`, `is_stale_archive`, and `stale_warning`.
- **11. `tn_cotton_weekly_price_regressor` (`v1.0.0`, `RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE`):** Zenodo `20152373` Salem & Perambalur (`1,340 / 210 / 96`). Audited `1w Persistence RMSE 257.459 vs RF 258.633`, `4w Persistence RMSE 379.316 vs RF 405.593`, LODO `Perambalur 211.029 vs 241.266`, `Salem 692.081 vs 699.653`. Gated behind verified observations & MSP reference bands.
- **12. `mandi_price_7d_regressor` (`v1.0.0`) & 13. `mandi_direction_7d_classifier` (`v1.0.0`):** `HISTORICAL_BASELINE_2017_ONLY` (`AGMARKNET 2012–2017`, `133,274 / 32,529 / 15,864`). Gated while `api.data.gov.in` is unavailable; comparable APMC bands and dated historical observations serve farmers with explicit `is_stale_archive` warnings.

## 14–15. Satellite Vegetation Models
- **14. `sentinel2_vegetation_anomaly_detector` (`v2.0.0`, `RESEARCH_PROTOTYPE_UNSUPERVISED`):** `IsolationForest` on Sentinel-2 L2A + ERA5 (`97 / 39`). Kept gated behind deterministic NDVI thresholds.
- **15. `sentinel2_next_ndvi_regressor` (`v2.0.0`, `RESEARCH_PROTOTYPE`):** `150` raw Copernicus STAC L2A scenes across `15` Indian parcels through `2026-10-04` (`136` ERA5-paired scenes / `99` pairs across `12` parcels audited in `satellite_deep_audit.json`). Leave-One-Parcel-Out CV (`n=99`): Persistence `MAE 0.0723` (`RMSE 0.1135`) vs RF `MAE 0.0923` (`RMSE 0.1215`). Kept gated; carried-forward clear scene + GDD/weather canopy screening (`ndvi_value=None`) serves cloudy parcels.

## 16–17. Clinical Pathology & Nutrient Trial Pipelines (Safely Gated)
- **16. `disease_pest_intelligence` (`v1.0.0-pipeline`, `DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED`):** PlantVillage `CC0-1.0` (`112` images across `7` Corn/Tomato classes; `66/23/23`). Clinical image diagnosis remains strictly disabled (`image_classification.enabled=false`). Production `DiseaseRiskService` provides environmental + crop growth-stage + Magnus dew-point leaf-wetness risk screening (`diagnosis_confirmed=false`, `confirmed_diagnosis=null`) with `possible_symptoms` and preventive IPM clearly separated.
- **17. `fertilizer_response_model` (`v1.0.0-pipeline`, `SCIENTIFIC_ENGINE_PRESERVED`):** Zenodo `5026751` (`224` US rice N plots across `10` site-years; lacking Soil P/K/pH/SOC). Audited Leave-One-Site-Year-Out CV (`n=214`): Mean baseline `MAE 35.40 g`, Ridge `MAE 33.44 g (R2 -0.0171)`, RF `MAE 33.42 g (R2 0.0008)`. Deterministic ICAR/TNAU STCR calculations remain authoritative with explicit `soil_assumptions` (`pH=6.5`, `SOC=0.5%`).
