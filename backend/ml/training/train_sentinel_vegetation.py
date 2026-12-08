"""
Real-data training & independent evaluation for Sentinel-2 Satellite Crop Health & Anomaly Detection
using 136 genuine cloud-masked Sentinel-2 L2A COG acquisitions across 12 Indian agricultural parcels
paired with ERA5 14-day/30-day antecedent hydrology/weather.

Hardened governance (Points 6 & 10):
- Uses strictly chronological 3-way splits (train -> val model selection -> untouched test evaluation).
- Evaluates IsolationForest outlier flags independently against hydrological/moisture stress metrics
  and NDVI-zscore baseline, classifying it transparently as RESEARCH_PROTOTYPE_UNSUPERVISED because
  no plot-level SPAD/stress ground-truth labels exist in the DB.
- Keeps next-pass NDVI trajectory strictly RESEARCH_PROTOTYPE pending dense multi-season field labels.
"""
from __future__ import annotations

import json
from typing import Any, Dict

import numpy as np
import pandas as pd
from sklearn.ensemble import GradientBoostingRegressor, IsolationForest, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

from ml.config import PROCESSED_DATA_DIR, RANDOM_SEED
from ml.evaluation.metrics import evaluate_regression
from ml.explainability.attributions import extract_top_feature_drivers
from ml.preprocessing.validators import assert_chronological_no_leakage
from ml.registry.manager import save_model_artifact

S2_FEATURES = [
    "mean_ndvi",
    "mean_ndmi",
    "std_ndvi",
    "b04_red_refl",
    "b08_nir_refl",
    "b11_swir_refl",
    "era5_rain_14d",
    "era5_et0_14d",
    "era5_temp_mean_14d",
    "era5_sm_root_mean_14d",
    "era5_rain_30d",
    "doy_sin",
    "doy_cos",
    "days_to_next",
]

ANOMALY_FEATURES = [
    "mean_ndvi",
    "mean_ndmi",
    "std_ndvi",
    "era5_rain_14d",
    "era5_et0_14d",
    "era5_temp_mean_14d",
    "era5_sm_root_mean_14d",
]


def train_sentinel2_models() -> Dict[str, Any]:
    df = pd.read_csv(PROCESSED_DATA_DIR / "sentinel2_vegetation_series.csv")
    df["acq_dt"] = pd.to_datetime(df["acquisition_date"])

    # 1. Unsupervised Crop-Weather Anomaly Detector (<=2023 train, 2024-2026 held-out test)
    anom_df = df.dropna(subset=ANOMALY_FEATURES).sort_values("acq_dt").reset_index(drop=True)
    tr_anom = anom_df[anom_df["acq_dt"].dt.year <= 2023].copy()
    te_anom = anom_df[anom_df["acq_dt"].dt.year >= 2024].copy()
    assert_chronological_no_leakage(tr_anom["acq_dt"], None, te_anom["acq_dt"], "sentinel2_anomaly")

    anom_pipe = Pipeline([
        ("imp", SimpleImputer(strategy="median")),
        ("sc", StandardScaler()),
        ("iso", IsolationForest(n_estimators=180, contamination=0.10, random_state=RANDOM_SEED)),
    ])
    anom_pipe.fit(tr_anom[ANOMALY_FEATURES])
    te_preds = anom_pipe.predict(te_anom[ANOMALY_FEATURES])
    te_scores = anom_pipe.decision_function(te_anom[ANOMALY_FEATURES])

    # Independent physical stress consistency check on held-out 2024-2026 scenes + z-score baseline comparison
    out_mask = te_preds == -1
    in_mask = te_preds == 1
    ndvi_mean_tr, ndvi_std_tr = float(tr_anom["mean_ndvi"].mean()), max(float(tr_anom["mean_ndvi"].std()), 0.05)
    zscore_flag = np.abs((te_anom["mean_ndvi"].to_numpy() - ndvi_mean_tr) / ndvi_std_tr) >= 1.65
    agreement_with_zscore = round(float(np.mean(out_mask == zscore_flag)), 4) if len(te_anom) else 0.0

    stress_audit = {
        "flagged_count": int(out_mask.sum()),
        "normal_count": int(in_mask.sum()),
        "flagged_mean_ndvi": round(float(te_anom.loc[out_mask, "mean_ndvi"].mean()), 4) if out_mask.any() else None,
        "normal_mean_ndvi": round(float(te_anom.loc[in_mask, "mean_ndvi"].mean()), 4) if in_mask.any() else None,
        "flagged_mean_sm_root": round(float(te_anom.loc[out_mask, "era5_sm_root_mean_14d"].mean()), 4) if out_mask.any() else None,
        "normal_mean_sm_root": round(float(te_anom.loc[in_mask, "era5_sm_root_mean_14d"].mean()), 4) if in_mask.any() else None,
        "ndvi_zscore_baseline_agreement": agreement_with_zscore,
    }

    anom_bounds = {c: {"min": round(float(tr_anom[c].min()), 4), "max": round(float(tr_anom[c].max()), 4)} for c in ANOMALY_FEATURES}
    anom_bundle = {"estimator": anom_pipe, "features": ANOMALY_FEATURES, "training_bounds": anom_bounds}
    anom_card = {
        "engine": "crop_health_anomaly",
        "algorithm": "IsolationForest",
        "promotion_status": "RESEARCH_PROTOTYPE_UNSUPERVISED",
        "training_dataset": "Copernicus Sentinel-2 L2A Cloud-Masked COG Pixels (12 Indian Parcels) + Open-Meteo ERA5",
        "dataset_license": "Copernicus Open Access / Planetary Computer + CC BY 4.0 ERA5",
        "split_strategy": "Strict chronological holdout (<=2023 train, 2024-2026 test)",
        "sample_counts": {"train": len(tr_anom), "test": len(te_anom), "parcels": int(anom_df["parcel_id"].nunique())},
        "target_variable": "Unsupervised crop-weather anomaly score (-1 outlier vs +1 normal)",
        "features": ANOMALY_FEATURES,
        "test_diagnostics": {
            "test_flagged_anomaly_rate": round(float(out_mask.mean()), 4) if len(te_preds) else 0.0,
            "test_score_mean": round(float(np.mean(te_scores)), 4) if len(te_scores) else 0.0,
            "test_score_min": round(float(np.min(te_scores)), 4) if len(te_scores) else 0.0,
            "physical_stress_alignment_audit": stress_audit,
        },
        "geographic_applicability": "12 Indian agricultural parcels (TN, AP, PB, MH)",
        "crop_applicability": "Optical field parcels with clear Sentinel-2 L2A reflectance (B04, B08, B11, SCL)",
        "intended_use": "Exploratory NDVI/NDMI/weather anomaly flag alongside deterministic VCI/NDVI health tiers",
        "prohibited_use": "Downgraded from production auto-alerting; never treat unsupervised anomaly flags as validated stress/disease ground truth",
        "known_limitations": [
            f"{len(anom_df)} scenes across {anom_df['parcel_id'].nunique()} parcels lack verified plot-level chlorophyll SPAD or stress labels for supervised precision/recall validation."
        ],
    }
    save_model_artifact("sentinel2_vegetation_anomaly_detector", "2.0.0", anom_bundle, anom_card)

    # 2. Next-Pass NDVI Trajectory Regressor (strict 60/20/20 Train / Val / Test split, NEVER selecting on test)
    seq_df = df.dropna(subset=S2_FEATURES + ["next_ndvi"]).sort_values("acq_dt").reset_index(drop=True)
    seq_df = seq_df[seq_df["days_to_next"] <= 90].reset_index(drop=True)
    n_seq = len(seq_df)
    i_tr = int(n_seq * 0.60)
    i_va = int(n_seq * 0.80)
    tr_s = seq_df.iloc[:i_tr]
    va_s = seq_df.iloc[i_tr:i_va]
    te_s = seq_df.iloc[i_va:]

    y_tr = tr_s["next_ndvi"].to_numpy()
    y_va = va_s["next_ndvi"].to_numpy()
    y_te = te_s["next_ndvi"].to_numpy()
    baseline_pers = evaluate_regression(y_te, te_s["mean_ndvi"].to_numpy()) if len(te_s) > 0 else {}

    cands = {
        "ridge": Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler()), ("reg", Ridge(alpha=5.0))]),
        "random_forest": Pipeline([("imp", SimpleImputer(strategy="median")), ("reg", RandomForestRegressor(n_estimators=120, max_depth=6, min_samples_leaf=3, random_state=RANDOM_SEED))]),
        "gbr": Pipeline([("imp", SimpleImputer(strategy="median")), ("reg", GradientBoostingRegressor(n_estimators=80, max_depth=3, learning_rate=0.05, random_state=RANDOM_SEED))]),
    }

    best_name, best_val_mae, best_est = None, 1e9, None
    val_metrics = {}
    for name, pipe in cands.items():
        pipe.fit(tr_s[S2_FEATURES], y_tr)
        vp = np.clip(pipe.predict(va_s[S2_FEATURES]), -0.2, 0.95)
        vm = evaluate_regression(y_va, vp)
        val_metrics[name] = vm
        if vm["mae"] < best_val_mae:
            best_val_mae, best_name, best_est = vm["mae"], name, pipe

    te_pred = np.clip(best_est.predict(te_s[S2_FEATURES]), -0.2, 0.95)
    test_met = evaluate_regression(y_te, te_pred)
    traj_bundle = {
        "estimator": best_est,
        "features": S2_FEATURES,
        "training_bounds": {c: {"min": round(float(tr_s[c].min()), 4), "max": round(float(tr_s[c].max()), 4)} for c in S2_FEATURES},
    }
    traj_card = {
        "engine": "crop_health_trajectory",
        "algorithm": best_name,
        "promotion_status": "RESEARCH_PROTOTYPE",
        "training_dataset": anom_card["training_dataset"],
        "dataset_license": anom_card["dataset_license"],
        "split_strategy": "Chronological 60/20/20 (Train / Val selection / Untouched Test) across real Sentinel-2 acquisitions",
        "sample_counts": {"train": len(tr_s), "val": len(va_s), "test": len(te_s), "total_pairs": n_seq},
        "target_variable": "next_ndvi (next clear Sentinel-2 acquisition mean NDVI within <=90d)",
        "features": S2_FEATURES,
        "baseline_persistence": baseline_pers,
        "candidate_validation_metrics": val_metrics,
        "test_metrics": test_met,
        "top_feature_drivers": extract_top_feature_drivers(best_est, S2_FEATURES, top_k=5),
        "geographic_applicability": anom_card["geographic_applicability"],
        "crop_applicability": anom_card["crop_applicability"],
        "intended_use": "Research prototype ONLY; kept disabled from primary advisory over deterministic slope",
        "prohibited_use": "Never promote or surface as reliable NDVI forecast until multi-season ground phenology validation completes",
        "known_limitations": [
            f"{n_seq} sequential pairs across {seq_df['parcel_id'].nunique()} parcels remain research-only without multi-season crop harvest/sowing calendar ground truth."
        ],
    }
    save_model_artifact("sentinel2_next_ndvi_regressor", "2.0.0", traj_bundle, traj_card)
    return {"anomaly": anom_card, "trajectory": traj_card}


if __name__ == "__main__":
    print(json.dumps(train_sentinel2_models(), indent=2))
