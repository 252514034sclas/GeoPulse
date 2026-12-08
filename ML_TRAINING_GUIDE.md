# GeoPulse ML — Reproducible Training Guide (`ML_TRAINING_GUIDE.md`)

## 1. Environment Setup (64-bit Python 3.11+)
> **Important Windows Architecture Note:** Standard 32-bit Windows Python lacks binary wheels for `scikit-learn` / `lightgbm` / `xgboost`. Use 64-bit Python `3.11` (`backend\.venv-ml` locally via `uv`, or 64-bit Ubuntu/Linux in GitHub Actions CI):
```powershell
uv python install 3.11.18
uv venv backend\.venv-ml --python 3.11.18
uv pip install --python backend\.venv-ml\Scripts\python.exe -r backend\requirements.txt
```

## 2. Step-by-Step Real-Data Ingestion Commands
All commands run from repository root with `PYTHONPATH=backend`:
```powershell
$env:PYTHONPATH = "backend"
# 1. NASA POWER (1990-2017) aligned with ICRISAT district centroids (90 districts, 20 states)
backend\.venv-ml\Scripts\python.exe -m ml.datasets.ingest_nasa_power

# 2. Open-Meteo ERA5 Historical Archive (2020-2026 daily across Tamil Nadu hubs)
backend\.venv-ml\Scripts\python.exe -m ml.datasets.ingest_open_meteo

# 3. Copernicus Sentinel-2 L2A Cloud-Masked COG Pixels via Planetary Computer STAC
backend\.venv-ml\Scripts\python.exe -m ml.datasets.ingest_sentinel2
```
*(ICRISAT `icrisat_allcrops.csv`, `India_dld.*`, and `agmarknet/*.csv` reside under `backend/ml/datasets/raw/` when downloaded cleanly via GitHub source URLs documented in `ML_DATASET_CATALOG.md`.)*

## 3. Single-Command Feature Build + Training + Evaluation + Registry Update
```powershell
$env:PYTHONPATH = "backend"
backend\.venv-ml\Scripts\python.exe -m ml.pipelines.run_all
```
This deterministically (`RANDOM_SEED = 42`):
1. Runs `validators.py` quality/bounds/chronological checks on all raw inputs.
2. Builds processed tables under `backend/ml/datasets/processed/`.
3. Executes candidate algorithm tournaments across `LogisticRegression`, `Ridge`, `RandomForest`, `LightGBM`, `XGBoost`, `GradientBoosting`, and `IsolationForest`.
4. Computes split-conformal 90% prediction intervals on validation splits (`alpha=0.10`).
5. Evaluates held-out chronological test splits against strong domain baselines (`NaivePersistence`, `District3YrRollingMean`, `TrainCropMeanBenchmark`, `MajorityClass`, climatology) and saves `.joblib` artifacts + JSON Model Cards ONLY when promotion gates pass (`APPROVED_PRODUCTION` vs `RESEARCH_PROTOTYPE`).

## 4. Running Automated ML, Security & Scientific Constraint Tests
```powershell
$env:PYTHONPATH = "backend"
$env:DATABASE_URL = "sqlite:///$($env:TEMP.Replace('\','/'))/geopulse_ml_verify.db"
$env:SECRET_KEY = "test_secret_key_for_geopulse_backend_verify_2026_clean"
backend\.venv-ml\Scripts\python.exe -m unittest ml.tests.test_ml_suite -v
```
