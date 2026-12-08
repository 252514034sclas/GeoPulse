# GeoPulse ML — Data Provenance, Validation & Leakage Controls (`ML_DATA_PROVENANCE.md`)

## 1. Raw vs. Processed Storage Separation
- **Immutable Raw Data (`backend/ml/datasets/raw/`, gitignored):** Stores untouched external payloads and CSVs exactly as fetched:
  - `icrisat_allcrops.csv` (`2,135,214 bytes`) + `India_dld.{shp,dbf,shx,prj}`
  - `nasa_power/nasa_power_dist_*.json` (`90` district multi-decade JSON files) + `nasa_power_district_annual_1990_2017.csv` (`2,520` rows)
  - `open_meteo/era5_daily_*.json` (`9` hub JSON files) + `era5_daily_all_hubs.csv` (`22,743` rows)
  - `agmarknet/<crop>/<2012..2017>.csv` (`36` yearly CSVs, `168.63 MB`)
  - `sentinel2/sentinel2_observations.json` + `.csv` (`56` cloud-masked pixel-extraction payloads)
- **Validated Feature Tables (`backend/ml/datasets/processed/`, gitignored):** Reproducibly regenerated from raw inputs via `backend/ml/feature_store/builders.py` and `backend/ml/pipelines/run_all.py`.

## 2. Exact Source-to-Target Lineage
1. **Sentinel-2 Radiometry:** Extracted via `RasterProcessingService._fetch_band_window` + `_band_to_reflectance` applying BOA baseline `>= 4.0` `-1000 / 10000` correction, masking 20m `SCL in (0, 1, 3, 8, 9, 10)`, and discarding scenes with `> 30%` field cloud cover or `< 10` valid 10m pixels.
2. **AGMARKNET Alignment:** Only rows with exact parsed `%d %b %Y` dates, `min_price <= modal_price <= max_price` (5% rounding tolerance), and price inside `[100, 50000]` INR/quintal are retained; target `target_price_7d` strictly requires an actual observed trading row between `t+5` and `t+9` days (never linearly interpolated). Note: filtering `134` top/Tamil Nadu dense markets + forward-window matching accounts for `2,144,146 -> 181,667` row reduction.
3. **ICRISAT + NASA POWER District Matching:** `ingest_nasa_power.py` matches `(State Name, Dist Name)` against `India_dld.dbf/.shp` using exact -> composite-token -> `difflib` matching, keeping all years where NASA POWER reports `>= 300` valid daily records (`> -900.0` non-fill). Yield outliers (`<= 0.05` or exceeding crop physical caps) and micro-acreage (`< 0.5` thousand ha) are rejected cleanly.
4. **ERA5 Daily Quality Screening:** `validators.py:clean_era5_daily` strips missing values, enforces `(hub_id, time)` uniqueness, validates Indian bounds (`6–38°N, 68–98°E`), and rejects physically impossible bounds (e.g. `2` out-of-range rows dropped from `22,743 -> 22,741`).

## 3. Data Leakage & Contamination Defenses
- **Temporal Causality Assertions (`assert_chronological_no_leakage`):** Verified programmatically across **every** train/validation/test split before training:
  - ICRISAT Crop Suitability & Yield: `train <= 2011`, `val 2012–2014`, `test 2015–2017`
  - AGMARKNET Market Panel: `train <= 2015`, `val 2016`, `test >= 2017`
  - Open-Meteo ERA5 Hydrology/Risk/Sowing/Spray: `train <= 2024`, `val 2025`, `test >= 2026`
  - Sentinel-2 Anomaly & Trajectory: chronological acquisition ordering (`<=2024` / `70/30`)
- **Causal Lag Construction:** Yield `prev_year_yield_t_ha` and `hist_3yr_mean_yield_t_ha` use `.shift(1)` per `(crop_type, dist_code)`; ERA5 moisture/weather features use strictly antecedent `[t-14d..t]` windows; Market rolling features use strictly `[i-14..i]`.
- **Geographic Leakage Diagnostic:** Crop suitability additionally runs 5-fold `GroupKFold(groups=state_name)` (`assert_group_no_leakage` verified in tests) to quantify cross-state domain shift transparently.
- **Test vs. Production Isolation:** Synthetic test fixtures in `backend/ml/tests/test_ml_suite.py` operate strictly in ephemeral `%TEMP%` SQLite DBs and in-memory DataFrames—never touching raw/processed training datasets.
