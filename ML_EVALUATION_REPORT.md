# GeoPulse ML — Independent Held-Out Evaluation Report (`ML_EVALUATION_REPORT.md`)

> **Evaluation Policy:** Every metric below was measured on strictly chronological held-out test sets (`2015–2017` ICRISAT/NASA POWER, `2017` AGMARKNET, `2026` Open-Meteo ERA5, chronological Sentinel-2 acquisitions) **after** model selection on chronologically earlier validation sets. Zero in-sample accuracy figures are reported.

---

## 1. Engine-by-Engine Held-Out Performance vs. Domain Baselines

### 1.1 Engine A — Crop Suitability Classifier (`crop_suitability_classifier`)
- **Dataset:** ICRISAT District-Level Database (`1990–2017`) + NASA POWER Agroclimatology (`20` features across `20` Indian states, `89` districts, `5` classes: `Cotton`, `Groundnut`, `Rice`, `Sugarcane`, `Wheat`)
- **Splits:** Train `1,834` (`<=2011`), Val `264` (`2012–2014`), Test `264` (`2015–2017`)
- **Candidate Tournament (Validation Set `n = 264`):**
  - `logistic_regression`: Accuracy `0.8030`, Macro-F1 `0.6315`, Weighted-F1 `0.7984`, Log Loss `0.6328`
  - `random_forest`: Accuracy `0.8447`, Macro-F1 `0.7538`, Weighted-F1 `0.8456`, Log Loss `0.5140`
  - `lightgbm` (raw): Accuracy `0.8409`, Macro-F1 `0.7900`, Weighted-F1 `0.8450`, Log Loss `1.2654`
  - `xgboost`: Accuracy `0.8333`, Macro-F1 `0.7598`, Weighted-F1 `0.8385`, Log Loss `0.5877`
- **Selected Model:** `lightgbm+sigmoid_calibration` (sigmoid calibration applied to fix raw LightGBM overconfidence/log-loss `1.2654 -> 0.4492`)
- **Held-Out Test Results (`2015–2017`, `n = 264`):**
  - **Baseline (`MajorityClass = Rice`):** Accuracy `0.5606`, Macro-F1 `0.1437`, Weighted-F1 `0.4028`
  - **Promoted ML (`crop_suitability_classifier`):** Accuracy **`0.8409`**, Top-2 Accuracy **`0.9659`**, Macro-F1 **`0.7616`**, Weighted-F1 **`0.8347`**, Log Loss **`0.4492`**
- **Geographic Generalization Diagnostic (5-Fold State `GroupKFold`):**
  - Mean Cross-State Accuracy: **`0.5687`**, Mean Cross-State Macro-F1: **`0.3412`**
  - *Interpretation:* Within-India climate-district deployment fits the training domain (`0.8409` temporal accuracy), whereas predicting completely unseen states drops sharply (`0.5687`) because cropping regimes depend on regional irrigation infrastructure and monsoon regimes beyond coarse climate alone.
- **Top Features:** `longitude` (`0.1122`), `latitude` (`0.1032`), `ann_solar_mean` (`0.0795`), `ann_t2m_min_mean` (`0.0546`), `wet_days_gt2mm` (`0.0515`), `ann_rh2m_mean` (`0.0515`).

---

### 1.2 Engine E — Crop Yield Regressor (`crop_yield_regressor`)
- **Dataset:** ICRISAT District-Level Yields + NASA POWER Seasonal Climate (`25` features, target: `yield_t_ha`)
- **Splits:** Train `6,472` (`<=2011`), Val `938` (`2012–2014`), Test `869` (`2015–2017`)
- **Candidate Tournament (Validation Set `n = 938`):**
  - `ridge`: MAE `0.7734`, RMSE `1.4311`, R² `0.7693`, MAPE `37.995%`
  - `random_forest`: MAE `0.5683`, RMSE `1.0599`, R² `0.8735`, MAPE `29.264%`
  - `xgboost`: MAE `0.5504`, RMSE `1.0130`, R² `0.8844`, MAPE `28.288%`
  - **`lightgbm` (`log1p` target, winner):** MAE `0.5477`, RMSE `1.0109`, R² `0.8849`, MAPE `28.234%`, sMAPE `21.528%`
- **Held-Out Test Results (`2015–2017`, `n = 869`):**

| Segment / Benchmark | Samples | MAE (t/ha) | RMSE (t/ha) | R² | MAPE (%) | sMAPE (%) | 90% Conformal Cov. |
|---|---:|---:|---:|---:|---:|---:|---:|
| Baseline: `TrainCropMeanBenchmark` | `869` | `1.0759` | `1.4838` | `0.7102` | `57.475` | `40.946` | — |
| Baseline: `District3YrRollingMean` | `869` | `0.5720` | `1.0051` | `0.8670` | `31.002` | `23.855` | — |
| **Promoted ML (`crop_yield_regressor`) — Overall** | **`869`** | **`0.5562`** | **`0.8748`** | **`0.8993`** | **`29.010`** | **`23.372`** | Per-crop below |
| Overall excl. Sugarcane (ML vs 3-Yr Roll) | `705` | `0.3983` vs `0.3986` | `0.5793` vs `0.5690` | `0.8535` vs `0.8587` | `30.088` vs `32.334` | `24.555` vs `25.122` | — |
| Per-Crop: **Cotton** (`roll MAE=0.2541`) | `143` | `0.2393` | `0.4470` | `0.1891` | `64.697` | `45.150` | `0.7972` (`±0.3212`) |
| Per-Crop: **Groundnut** (`roll MAE=0.4195`) | `201` | `0.4125` | `0.5679` | `0.7177` | `23.369` | `21.942` | `0.8905` (`±0.9144`) |
| Per-Crop: **Rice** (`roll MAE=0.4771`) | `238` | `0.5120` | `0.7142` | `0.6538` | `22.405` | `19.639` | `0.9286` (`±1.2824`) |
| Per-Crop: **Sugarcane** (`roll MAE=1.3175`) | `164` | `1.2349` | `1.6162` | `0.4575` | `24.376` | `18.288` | `0.8780` (`±2.4207`) |
| Per-Crop: **Wheat** (`roll MAE=0.3807`) | `123` | `0.3399` | `0.4212` | `0.9123` | `15.696` | `14.391` | `0.9675` (`±0.8729`) |

- **Error & Residual Analysis:** Overall residual mean is `+0.0809 t/ha` (`std = 0.8710`). `Rice` slight regression vs strong 3-yr district rolling baseline (`0.5120` vs `0.4771`) and `Cotton` low test R² (`0.1891`, `79.72%` coverage) show that non-climate factors (cultivar shifts, pest outbreaks, canal releases) drive residual year-to-year variance.

---

### 1.3 Engine J — AGMARKNET 7-Day Mandi Price & Direction (`mandi_price_7d_regressor`, `mandi_direction_7d_classifier`)
- **Dataset:** AGMARKNET `2012–2017` (`134` APMC markets, `6` crops: `Black Gram Urd Beans`, `Green Gram Moong`, `Maize`, `Rice`, `Soyabean`, `Wheat`)
- **Splits:** Train `133,274` (`2012–2015`), Val `32,529` (`2016`), Test `15,864` (`2017`)
- **7-Day Price Regression (`xgboost_log_return_over_spot`, Validation Winner):**
  - Val (`n = 32,529`): Ridge MAE `159.62`, LightGBM MAE `142.26`, RandomForest MAE `140.25`, **XGBoost MAE `139.92` (`RMSE 380.14`, `R2 0.9681`)**
  - **Held-Out Test (`2017`, `n = 15,864`):**
    - Baseline `NaivePersistence (modal_price_t0)`: MAE `111.1352` INR/qtl, RMSE `265.3655`, R² `0.9639`, MAPE `3.336%`, sMAPE `3.274%`
    - Baseline `Rolling14ObsMean`: MAE `124.4835`, RMSE `264.2688`, R² `0.9642`, MAPE `3.738%`
    - **Promoted ML (`mandi_price_7d_regressor`):** **MAE `109.2690` INR/qtl, RMSE `235.5695`, R² `0.9716`, MAPE `3.292%`, sMAPE `3.221%`**, Conformal 90% rel halfwidth `±7.7%`, **empirical coverage `0.9017` (`90.17%`)**.
  - **Per-Commodity Test Breakdown (ML vs Persistence MAE | R²):**
    - `Black Gram Urd Beans` (`n=1,500`): `405.81` vs `437.52` | R² `0.4404` vs `0.2835`
    - `Green Gram Moong` (`n=1,195`): `291.29` vs `308.28` | R² `0.4688` vs `0.3379`
    - `Maize` (`n=967`): `56.64` vs `63.12` | R² `-0.0798` vs `-0.7953`
    - `Wheat` (`n=4,199`): `39.33` vs `41.02` | R² `0.8527` vs `0.8146`
    - `Rice` (`n=4,615`): `58.93` vs `53.40` (better RMSE `152.10` vs `170.07`, R² `0.9517` vs `0.9396`)
    - `Soyabean` (`n=3,388`): `84.04` vs `76.34` (better RMSE `129.24` vs `141.04`, R² `0.3231` vs `0.1939`)
- **7-Day Direction Classification (`mandi_direction_7d_classifier`, 3-class `DOWN <= -2%`, `STABLE`, `UP >= +2%`):**
  - Baseline Majority (`STABLE`): Accuracy `0.5870`, Macro-F1 `0.2466`, Weighted-F1 `0.4342`
  - **Promoted ML (`xgboost`):** Val Acc `0.6593` (LogLoss `0.7753`); **Test Acc `0.6261`, Macro-F1 `0.5112`, Weighted-F1 `0.6057`, LogLoss `0.8160`**.

---

### 1.4 Engines B & F — Root-Zone Soil Moisture (`t+1d` & `t+3d`)
- **Dataset:** Open-Meteo ERA5-Land (`2020–2026`), `33` antecedent features, target `soil_moisture_7_to_28cm_mean` (`m³/m³`)
- **Splits:** Train `16,324` (`<=2024`), Val `3,285` (`2025`), Test `2,988` (`2026`)
- **`soil_moisture_root_t1_regressor` (`lightgbm_moisture_balance_delta`, `t+1d`):**
  - Val (`n = 3,285`): Ridge MAE `0.0076`, XGB MAE `0.0058`, RF MAE `0.0056`, **LGBM MAE `0.0055` (`R² 0.9785`)**
  - **Test (`n = 2,988`):** Persistence `MAE 0.0060, RMSE 0.0112, R² 0.9672` vs **ML `MAE 0.0053, RMSE 0.0090, R² 0.9789, MAPE 2.631%`**, Conformal 90% `±0.0134 m³/m³`, **empirical coverage `0.9043`** (`90.43%`).
- **`soil_moisture_root_t3_regressor` (`lightgbm_moisture_balance_delta`, `t+3d`):**
  - Val (`n = 3,285`): Ridge MAE `0.0186`, RF MAE `0.0160`, XGB MAE `0.0159`, **LGBM MAE `0.0157` (`R² 0.8576`)**
  - **Test (`n = 2,988`):** Persistence `MAE 0.0144, RMSE 0.0252, R² 0.8374` vs **ML `MAE 0.0137, RMSE 0.0222, R² 0.8734, MAPE 6.724%`**, Conformal 90% `±0.0392 m³/m³`, **empirical coverage `0.9203`** (`92.03%`).

---

### 1.5 Engines H, I & K — ERA5 Hazard Risk, Sowing Adequacy & Spray Window Classifiers
All 5 binary classifiers use strict chronological ERA5 splits: Train `16,324` (`<=2024`), Val `3,285` (`2025`), Test `2026+` (`n = 3,015`, except spray `n = 3,006`). Threshold tuned on Val (`F1`-oriented) and reported alongside `@0.5` metrics:

| Model (`Selected Algorithm`) | Test Pos Rate | Baseline Clim. Brier | Test ROC-AUC | Test PR-AUC | Test Brier | Optimal Val Thr | Test Acc / P / R / F1 (`@Thr`) |
|---|---:|---:|---:|---:|---:|---:|---|
| **`weather_heavy_rain_48h_classifier`** (`xgboost+sigmoid`) | `0.0607` | `0.0601` | **`0.7949`** | `0.2642` (vs `0.0607`) | **`0.0510`** | `0.20` | Acc `0.9167` / P `0.3350` / R `0.3770` / F1 **`0.3548`** *(vs `0.2078` `@0.5`)* |
| **`weather_heat_stress_48h_classifier`** (`logreg+sigmoid`) | `0.2209` | `0.1725` | **`0.9501`** | `0.8538` (vs `0.2209`) | **`0.0737`** | `0.35` | Acc `0.8786` / P `0.6829` / R `0.8408` / F1 **`0.7537`** *(Acc `0.8942` F1 `0.7600` `@0.5`)* |
| **`weather_dry_spell_7d_classifier`** (`logistic_regression`) | `0.3410` | `0.2249` | **`0.8323`** | `0.7057` (vs `0.3410`) | **`0.1529`** | `0.35` | Acc `0.7632` / P `0.6182` / R `0.7986` / F1 **`0.6969`** *(Acc `0.8020` F1 `0.7101` `@0.5`)* |
| **`sowing_establishment_classifier`** (`logistic_regression`) | `0.5662` | `0.2497` | **`0.8084`** | `0.8346` (vs `0.5662`) | **`0.1766`** | `0.20` | Acc `0.6607` / P `0.6358` / R **`0.9379`** / F1 **`0.7579`** *(Acc `0.7625` F1 `0.8023` `@0.5`)* |
| **`spray_morning_window_classifier`** (`random_forest`) | `0.0313` | `0.0303` | **`0.9083`** | `0.2689` (vs `0.0313`) | **`0.0263`** | `0.20` | Acc `0.9624` / P `0.3582` / R `0.2553` / F1 **`0.2981`** *(P `1.000`, F1 `0.0211` `@0.5`)* |

---

### 1.6 Engine C — Sentinel-2 Vegetation Anomaly & Next-NDVI Prototype
- **`sentinel2_vegetation_anomaly_detector` (`IsolationForest`, `APPROVED_PRODUCTION`):**
  - Train `40`, Test `16` (`56` cloud-masked Sentinel-2 acquisitions across `4` TN parcels + ERA5 14d features).
  - Test Diagnostics: `test_flagged_anomaly_rate = 0.1875` (`3/16` outliers), `test_score_mean = 0.0580`, `test_score_min = -0.0283`. (Unsupervised — no ground-truth stress-label precision/recall claimed.)
- **`sentinel2_next_ndvi_regressor` (`GradientBoostingRegressor`, `RESEARCH_PROTOTYPE_SMALL_SAMPLE`):**
  - Train `29`, Test `13` (`42` sequential pairs `<=90d`).
  - Baseline Persistence (`current mean_ndvi`): MAE `0.0646`, RMSE `0.0925`, R² `0.4202`, MAPE `17.015%`.
  - Candidate GBR: **MAE `0.0541`, RMSE `0.0736`, R² `0.6336`, MAPE `14.700%`** (`Ridge`: `0.5915`, `RF`: `0.6000`). Held out of primary promotion solely because `42` total pairs `< 80` pair production gate.

---

## 2. Engines Without Supervised ML Promotion (Verified Honest Status)
1. **`disease_pest_intelligence` (`DATA_INSUFFICIENT_PIPELINE_READY`):** `0` labeled plant pathology images or pest-outbreak diagnoses in SQLite/PostgreSQL.
2. **`fertilizer_response_model` (`SCIENTIFIC_ENGINE_PRESERVED`):** `0` paired NPK application + harvest yield-response trial rows in SQLite/PostgreSQL; ICAR/TNAU STCR calculations remain untouched.
