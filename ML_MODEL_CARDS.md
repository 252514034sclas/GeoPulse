# GeoPulse ML — Model Cards (`ML_MODEL_CARDS.md`)

> Formal model governance documentation matching `backend/ml/registry/*.json` as of `2026-12-08` (`15` registered entries: `12` `APPROVED_PRODUCTION`, `1` `RESEARCH_PROTOTYPE_SMALL_SAMPLE`, `1` `DATA_INSUFFICIENT_PIPELINE_READY`, `1` `SCIENTIFIC_ENGINE_PRESERVED`).

---

## 1. `crop_suitability_classifier` (`v1.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION` (`ml/models/crop_suitability_classifier__1.0.0.joblib`, `3865.3 KB`)
- **Dataset & License:** ICRISAT District-Level Database (`1990–2017`) + NASA POWER Agroclimatology (`MIT / ICRISAT DLD + NASA Open Data`)
- **Splits (`1,834 / 264 / 264`):** Chronological (`<=2011` train, `2012–2014` val, `2015–2017` test) + 5-fold State `GroupKFold`
- **Features (`20`):** `latitude`, `longitude`, `ann_t2m_mean`, `ann_t2m_max_mean`, `ann_t2m_min_mean`, `ann_rain_mm`, `ann_rh2m_mean`, `ann_solar_mean`, `ann_gwetroot_mean`, `ann_gwettop_mean`, `heat_days_gt35`, `heat_days_gt38`, `wet_days_gt2mm`, `heavy_rain_days_gt25mm`, Kharif/Rabi rain/temp/gwetroot means
- **Target:** `dominant_crop` (`Cotton`, `Groundnut`, `Rice`, `Sugarcane`, `Wheat`)
- **Test Metrics (`n=264`):** Accuracy `0.8409`, Top-2 `0.9659`, Macro-F1 `0.7616`, Log Loss `0.4492` (vs Majority Acc `0.5606`); 5-fold State CV Mean Acc `0.5687`
- **Intended / Prohibited Use:** Climate-region crop suitability ranking paired with parcel soil texture & Soil Health Card checks; prohibited from claiming unmeasured NPK/pH or generalizing outside `6–38°N, 68–98°E`.

## 2. `crop_yield_regressor` (`v1.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION` (`ml/models/crop_yield_regressor__1.0.0.joblib`, `867.82 KB`)
- **Dataset & License:** ICRISAT DLD (`1990–2017`) + NASA POWER (`MIT / ICRISAT DLD + NASA Open Data`)
- **Splits (`6,472 / 938 / 869`):** Strict chronological (`<=2011` / `2012–2014` / `2015–2017`)
- **Features (`25`):** Same `20` climate features + `area_1000_ha`, `prev_year_yield_t_ha`, `hist_3yr_mean_yield_t_ha`, `crop_type`, `state_name`
- **Target:** `yield_t_ha` (`t/ha`) with `log1p` transform and per-crop 90% conformal bands clamped by `PHYSICAL_BOUNDS["yield_t_ha_max"]`
- **Test Metrics (`n=869`):** `MAE 0.5562`, `RMSE 0.8748`, `R² 0.8993`, `MAPE 29.010%`, `sMAPE 23.372%` (vs `District3YrRollingMean` `MAE 0.5720`)
- **Intended / Prohibited Use:** District-season regional benchmark forecasting; must not be represented as measured farm harvest weight.

## 3. `mandi_price_7d_regressor` (`v1.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION` (`ml/models/mandi_price_7d_regressor__1.0.0.joblib`, `637.0 KB`)
- **Dataset & License:** AGMARKNET Wholesale Daily Arrivals & Prices `2012–2017` (`Open Government Market Archive`)
- **Splits (`133,274 / 32,529 / 15,864`):** Chronological (`2012–2015` / `2016` / `2017`) across `134` markets, `6` crops
- **Features (`14`):** `month`, `doy_sin/cos`, `modal_price_t0`, `price_spread_t0`, `arrivals_t0`, `ret_1obs/3obs/7obs`, `roll_mean_14obs`, `roll_std_14obs`, `roll_arrivals_mean`, `commodity`, `state`
- **Target:** Forward `[t+5, t+9]` observed `modal_price` via log-return over `t0`
- **Test Metrics (`n=15,864`):** `MAE 109.2690`, `RMSE 235.5695`, `R² 0.9716`, `MAPE 3.292%`, 90% conformal band `±7.7%` (`90.17%` empirical coverage) vs Persistence `MAE 111.1352`
- **Limitations:** Historical nominal training regime; requires valid spot price (`api.data.gov.in` returned `HTTP 403`).

## 4. `mandi_direction_7d_classifier` (`v1.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION` (`ml/models/mandi_direction_7d_classifier__1.0.0.joblib`, `1774.8 KB`)
- **Dataset / Splits / Features:** Identical to `mandi_price_7d_regressor` (`xgboost`, `3` classes `DOWN <= -2%`, `STABLE`, `UP >= +2%`)
- **Test Metrics (`n=15,864`):** Acc `0.6261`, Macro-F1 `0.5112`, Weighted-F1 `0.6057`, Log Loss `0.8160` (vs Majority Acc `0.5870`, Macro-F1 `0.2466`).

## 5. `soil_moisture_root_t1_regressor` (`v1.0.0`) & 6. `soil_moisture_root_t3_regressor` (`v1.0.0`)
- **Status / Artifacts:** Both `APPROVED_PRODUCTION` (`778.8 KB` & `775.0 KB`, `lightgbm_moisture_balance_delta`)
- **Dataset & License:** Open-Meteo ERA5-Land `2020–2026` (`CC BY 4.0`), `33` antecedent features
- **Splits (`16,324 / 3,285 / 2,988`):** Chronological (`<=2024` / `2025` / `2026`)
- **Target:** `7–28 cm` volumetric root-zone moisture (`m³/m³`) at `t+1d` & `t+3d`
- **Test Metrics (`n=2,988`):**
  - `t+1d`: `MAE 0.0053`, `RMSE 0.0090`, `R² 0.9789`, conformal 90% `±0.0134` (`0.9043` cov) vs Persistence `MAE 0.0060`
  - `t+3d`: `MAE 0.0137`, `RMSE 0.0222`, `R² 0.8734`, conformal 90% `±0.0392` (`0.9203` cov) vs Persistence `MAE 0.0144`
- **Constraints / Limitations:** Clipped to `[0.04, 0.55] m³/m³` and scaled via `IrrigationEngine.get_soil_properties(soil_type)`; never replaces FAO-56 safety caps or physical soil probes.

## 7–11. ERA5 Agro-Weather Risk, Sowing & Spray Classifiers (`v1.0.0`)
All share the `33`-feature Open-Meteo ERA5 dataset (`16,324 / 3,285 / 3,015` splits; spray `3,006` test, `CC BY 4.0`):
- **7. `weather_heavy_rain_48h_classifier` (`xgboost+sigmoid_calibration`, `506.4 KB`):** Next-48h rain `>=20 mm`. Test ROC-AUC `0.7949`, Brier `0.0510` (Clim `0.0601`), F1 `0.3548` `@0.20`.
- **8. `weather_heat_stress_48h_classifier` (`logistic_regression+sigmoid_calibration`, `8.8 KB`):** Next-48h `Tmax >= 37.5°C`. Test ROC-AUC `0.9501`, PR-AUC `0.8538`, Brier `0.0737` (Clim `0.1725`), Recall `0.8408` / F1 `0.7537` `@0.35`.
- **9. `weather_dry_spell_7d_classifier` (`logistic_regression`, `7.6 KB`):** Next-7d rain `< 5 mm`. Test ROC-AUC `0.8323`, Brier `0.1529` (Clim `0.2249`), F1 `0.6969` `@0.35`.
- **10. `sowing_establishment_classifier` (`logistic_regression`, `7.6 KB`):** 14d germination moisture adequacy (`rain >= 20 mm` or `SM >= 0.24`). Test ROC-AUC `0.8084`, PR-AUC `0.8346`, Brier `0.1766`, Recall `0.9379` `@0.20`.
- **11. `spray_morning_window_classifier` (`random_forest`, `5435.9 KB`):** Next-morning spray suitability (`06:00–10:00 IST`). Test ROC-AUC `0.9083`, Brier `0.0263`, Acc `0.9624` `@0.20`; hard-gated by `evaluate_spray_safety`.

## 12. `sentinel2_vegetation_anomaly_detector` (`v1.0.0`)
- **Status / Artifact:** `APPROVED_PRODUCTION` (`ml/models/sentinel2_vegetation_anomaly_detector__1.0.0.joblib`, `648.2 KB`, `IsolationForest`)
- **Dataset / Splits (`40 / 16`):** Copernicus Sentinel-2 L2A Cloud-Masked COG pixels (`4` TN parcels) + ERA5 14d weather (`7` features). Test outlier rate `0.1875`; unsupervised anomaly flag only (not disease proof).

## 13. `sentinel2_next_ndvi_regressor` (`v1.0.0`)
- **Status / Artifact:** `RESEARCH_PROTOTYPE_SMALL_SAMPLE` (`ml/models/sentinel2_next_ndvi_regressor__1.0.0.joblib`, `115.8 KB`, `GradientBoostingRegressor`)
- **Splits (`29 / 13`):** `14` spectral + ERA5 + `days_to_next` features. Test `MAE 0.0541`, `RMSE 0.0736`, `R² 0.6336` vs Persistence `R² 0.4202`. Held back from production promotion because `42 < 80` pairs threshold.

## 14. `disease_pest_intelligence` (`0.0.0-pipeline`) & 15. `fertilizer_response_model` (`0.0.0-scientific`)
- **`disease_pest_intelligence`:** `DATA_INSUFFICIENT_PIPELINE_READY` — `0` verified disease images/diagnoses in DB; only `FarmerObservationModel` harvesting pipeline + weather-risk alerts active.
- **`fertilizer_response_model`:** `SCIENTIFIC_ENGINE_PRESERVED` — `0` paired NPK trial yields in DB; deterministic ICAR/TNAU STCR calculations strictly retained.
