# GeoPulse ML — Production Deployment & Operations Guide (`ML_DEPLOYMENT_GUIDE.md`)

---

## 1. Runtime Python & OS Requirements
- **Architecture Requirement:** `scikit-learn`, `lightgbm`, `xgboost`, and `scipy` require **64-bit Python 3.11+**.
  - **Linux / Docker / GitHub Actions (`ubuntu-latest`):** `pip install -r backend/requirements.txt` installs all FastAPI + ML wheels natively on 64-bit Python.
  - **Windows Local Dev:** Because legacy `backend/venv` is 32-bit Python `3.11.1`, use 64-bit `backend\.venv-ml` (`Python 3.11.18 x86_64`) to serve the ML-enabled FastAPI app or run ML pipelines:
    ```powershell
    cd backend
    $env:PYTHONPATH = "."
    .\.venv-ml\Scripts\python.exe -m uvicorn main:app --host 0.0.0.0 --port 8000
    ```
- **Graceful Degradation Guarantee:** `MLInferenceService` (`backend/ml/inference/service.py`) uses lazy `import pandas` inside prediction methods and wraps missing artifacts/libraries in `try/except`, returning `ml_used=False, fallback_used=True` so unrelated API routes never crash even if `.joblib` artifacts or ML packages are absent.

---

## 2. Required Environment Variables & Secrets Hygiene
- **Core Backend Env (`backend/.env`, gitignored — never commit):**
  - `DATABASE_URL`: PostgreSQL 18 connection URI in production (or SQLite path in isolated dev/tests)
  - `SECRET_KEY`: HMAC-SHA256 JWT signing key (`>= 32` chars)
  - `FIREBASE_CREDENTIALS_JSON` / `FCM` config (optional push delivery)
  - `AGMARKNET_API_KEY`: Renewed `api.data.gov.in` key required for live 2026 mandi spot feeds (currently `HTTP 403` on the legacy key)
  - `BHOONIDHI_USER_ID` / password (verified `HTTP 200 OK` JWT authentication)
- **Zero-Secret Registry Policy:** `backend/ml/registry/*.json` and `/api/v1/ml/registry` expose strictly aggregate dataset provenance, splits, metrics, and runtime call counts (`inference_monitor.snapshot()`).

---

## 3. Artifact Footprint & Memory Lifecycle
- **Deployed Artifacts Tracked / Available in `backend/ml/models/` (`13` `.joblib` files):**
  - Largest models: `spray_morning_window_classifier__1.0.0.joblib` (`5,435.9 KB`), `crop_suitability_classifier__1.0.0.joblib` (`3,865.3 KB`), `mandi_direction_7d_classifier__1.0.0.joblib` (`1,774.8 KB`). Total model bundle footprint is `15.07 MB`.
- **Lazy Loading & Thread Safety:** Models load once on first inference call under `threading.Lock()` in `MLInferenceService._cache`, avoiding slow cold-start worker initialization while sharing estimators cleanly across concurrent FastAPI threads. Call `ml_inference_service.clear_cache()` after hot-swapping artifacts in-process.

---

## 4. Database Migrations & Retraining Lifecycle
1. **PostgreSQL Readiness Checklist Before Cutover:**
   - Start PostgreSQL `18` (`127.0.0.1:5432`) and run backend startup / test suite including `test_production_delivery_closure.py::test_concurrent_worker_duplicate_prevention` (which was skipped under SQLite locally).
   - Monitor `farmer_observations` table growth via `backend/ml/pipelines/observation_pipelines.py` (`harvest_pipeline_stats()` reads `yield_record`, `soil_test_npk` + harvest pairs, and `pest_disease` labels).
2. **Scheduled Offline Retraining (Never on Live Requests):**
   - Pull updated Open-Meteo ERA5 archives and Sentinel-2 scenes, then run:
     ```bash
     PYTHONPATH=backend python -m ml.pipelines.run_all
     ```
   - Promotion gates automatically block replacing production cards unless held-out chronological test metrics clear domain baselines (`Persistence`, `District3YrRollingMean`, `MajorityClass`, climatology) and sample-size minimums (`>= 80` pairs for Sentinel-2 NDVI forecasting).
3. **Monitoring Runtime Health:**
   - Poll `GET /api/v1/ml/registry` -> inspect `monitoring.per_engine` for `ood_rate`, `fallback_rate`, and `constraint_adjusted` counts to catch regional drift or missing live spot price feeds early.
