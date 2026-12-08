# GeoPulse Hybrid Scientific + ML Architecture (`ML_ARCHITECTURE.md`)

```mermaid
flowchart LR
    EXT["Real-World Feeds\nOpen-Meteo ERA5 · NASA POWER · Sentinel-2 STAC\nICRISAT DLD · AGMARKNET · Farmer Observations"]
    ING["backend/ml/datasets/\nRaw Immutable Storage"]
    VAL["backend/ml/preprocessing/validators.py\nPhysical Bounds · Dedup · Chronological & Group Leakage Guards"]
    FEAT["backend/ml/feature_store/builders.py\nCausal Lags & Seasonal Climate Panels"]
    TRN["backend/ml/training/\nAlgorithm Tournaments (LGBM, XGB, RF, Ridge, LogReg, IsoForest)\nConformal Intervals & Sigmoid Calibration"]
    REG["backend/ml/registry/ + models/\nVersioned .joblib Artifacts & JSON Model Cards\n(Promotion Gate vs Baselines)"]
    INF["backend/ml/inference/service.py\nThread-Safe Lazy Loader + OOD Bounds + Feature Drivers"]
    SAFE["Scientific Safety Gates (Preserved)\nFAO-56 Irrigation Limits · Stull (2011) Spray Gate\nICAR/TNAU Nutrient Caps · Yield Ceilings · Land Suitability"]
    API["FastAPI Backend (backend/main.py & UnifiedIntelligenceService)"]
    CLI["Android (Kotlin Compose) & GeoPulse-Web (React TS)"]

    EXT --> ING --> VAL --> FEAT --> TRN --> REG --> INF --> SAFE --> API --> CLI
```

## Architectural Design Principles
1. **No Training on API Requests:** Training and evaluation run offline/scheduled via `python -m ml.pipelines.run_all`; FastAPI lazy-loads pre-validated `.joblib` bundles via `MLInferenceService` (`backend/ml/inference/service.py`).
2. **Hybrid Scientific + ML Guardrails:** ML outputs (probabilities, regional yield forecasts, `t+1d`/`t+3d` soil moisture, 7-day mandi forecasts, vegetation outliers) never bypass FAO-56 water-balance limits (`IrrigationEngine`), chemical drift/rain spray locks (`weather_engine.evaluate_spray_safety`), ICAR/TNAU fertilizer split caps (`fertilizer_calculator.py`), or agricultural land validation (`LandValidationService`).
3. **Graceful Zero-Crash Fallback:** Missing `.joblib` files, OOD inputs (e.g., outside India `6–38°N, 68–98°E`), or unsupported crops/commodities trigger explicit `fallback_used=True` + `fallback_reason` routing back to scientific benchmarks without failing API responses.
4. **Clear UI Abstraction:** Technical evaluation metrics (`MAE`, `RMSE`, `ROC-AUC`, Model Cards) expose via `/api/v1/ml/registry`, whereas farmer mobile/web screens render plain-language outlooks, conformal ranges, confidence levels, and missing-data hints.
