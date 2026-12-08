"""
Real-data chronological training & evaluation on Open-Meteo ERA5-Land (2020-2026) across
ALL 12 Indian agro-climatic hubs (30,322 daily records):
  - Engine B/F: Root-zone Soil Moisture t+1d & t+3d Regressors (APPROVED_PRODUCTION_REANALYSIS)
  - Engine I:   48h Heat Stress, 7d Dry Spell Classifiers (APPROVED_PRODUCTION),
                48h Heavy Rain Classifier (downgraded if PR-AUC/F1 low)
  - Engine H:   14d Sowing Establishment Adequacy Classifier (APPROVED_PRODUCTION)
  - Engine K:   Next-Morning Spray Suitability (downgraded if rare-class precision/F1 low)

Leakage-free hardening:
- Calibration comparison (raw vs 5-fold CV sigmoid) uses ONLY Validation split (2025), never Test (2026).
- Soil moisture reports explicit Leave-One-Hub-Out spatial generalization & seasonal 2026 metrics.
"""
from __future__ import annotations

import json
from typing import Any, Dict, List

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.base import clone
from sklearn.calibration import CalibratedClassifierCV
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestClassifier, RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier, XGBRegressor

from ml.config import PROCESSED_DATA_DIR, RANDOM_SEED
from ml.evaluation.metrics import (
    conformal_coverage,
    conformal_interval_quantile,
    evaluate_binary_classification,
    evaluate_regression,
)
from ml.explainability.attributions import extract_top_feature_drivers
from ml.preprocessing.validators import assert_chronological_no_leakage
from ml.registry.manager import save_model_artifact

DAILY_NUM_FEATURES = [
    "latitude",
    "longitude",
    "doy_sin",
    "doy_cos",
    "temperature_2m_max",
    "temperature_2m_min",
    "temperature_2m_mean",
    "temp_range_c",
    "relative_humidity_2m_mean",
    "precipitation_sum",
    "et0_fao_evapotranspiration",
    "wind_speed_10m_max",
    "wind_gusts_10m_max",
    "shortwave_radiation_sum",
    "vapour_pressure_deficit_max",
    "soil_moisture_0_to_7cm_mean",
    "soil_moisture_7_to_28cm_mean",
    "sm_root_lag1",
    "sm_root_lag3",
    "sm_root_lag7",
    "sm_surf_lag1",
    "rain_3d",
    "rain_7d",
    "rain_14d",
    "et0_3d",
    "et0_7d",
    "water_balance_7d",
    "temp_mean_7d",
    "tmax_3d",
    "vpd_3d",
    "rh_3d",
    "wind_3d",
]
ALL_FEATURES = DAILY_NUM_FEATURES + ["hub_id"]


def _split_years(df: pd.DataFrame, date_col: str = "time", train_end_yr: int = 2024, val_yr: int = 2025):
    dt = pd.to_datetime(df[date_col])
    tr = df[dt.dt.year <= train_end_yr].copy()
    va = df[dt.dt.year == val_yr].copy()
    te = df[dt.dt.year > val_yr].copy()
    assert_chronological_no_leakage(tr[date_col], va[date_col], te[date_col], f"{date_col}_split")
    return tr, va, te


def _bounds(df: pd.DataFrame) -> Dict[str, Dict[str, float]]:
    return {c: {"min": round(float(df[c].quantile(0.005)), 4), "max": round(float(df[c].quantile(0.995)), 4)} for c in DAILY_NUM_FEATURES}


def _season_label(month: int) -> str:
    if month in (1, 2):
        return "Winter"
    if month in (3, 4, 5):
        return "Summer_PreMonsoon"
    if month in (6, 7, 8, 9):
        return "SW_Monsoon"
    return "NE_Monsoon_Post"


def _train_soil_regressor(df: pd.DataFrame, target_col: str, model_name: str, horizon_days: int) -> Dict[str, Any]:
    tr, va, te = _split_years(df, "time", 2024, 2025)
    pre_ohe = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), DAILY_NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["hub_id"]),
    ])
    pre_tree = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), DAILY_NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["hub_id"]),
    ])

    y_tr_delta = tr[target_col].to_numpy() - tr["soil_moisture_7_to_28cm_mean"].to_numpy()
    y_va = va[target_col].to_numpy()
    y_te = te[target_col].to_numpy()

    pers_test = te["soil_moisture_7_to_28cm_mean"].to_numpy()
    baseline_pers = {"name": "Persistence (current root-zone sm)", **evaluate_regression(y_te, pers_test)}

    cands = {
        "ridge": Pipeline([("pre", pre_ohe), ("reg", Ridge(alpha=10.0))]),
        "random_forest": Pipeline([("pre", pre_tree), ("reg", RandomForestRegressor(n_estimators=160, max_depth=14, min_samples_leaf=5, random_state=RANDOM_SEED, n_jobs=-1))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("reg", LGBMRegressor(n_estimators=260, learning_rate=0.04, num_leaves=31, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, verbose=-1))]),
        "xgboost": Pipeline([("pre", pre_tree), ("reg", XGBRegressor(n_estimators=260, max_depth=5, learning_rate=0.04, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, n_jobs=-1))]),
    }

    val_res = {}
    best_name, best_mae, best_pipe = None, 1e9, None
    for name, pipe in cands.items():
        pipe.fit(tr[ALL_FEATURES], y_tr_delta)
        vp = np.clip(va["soil_moisture_7_to_28cm_mean"].to_numpy() + pipe.predict(va[ALL_FEATURES]), 0.02, 0.65)
        vm = evaluate_regression(y_va, vp)
        val_res[name] = vm
        if vm["mae"] < best_mae:
            best_mae, best_name, best_pipe = vm["mae"], name, pipe

    vp_best = np.clip(va["soil_moisture_7_to_28cm_mean"].to_numpy() + best_pipe.predict(va[ALL_FEATURES]), 0.02, 0.65)
    tp_best = np.clip(te["soil_moisture_7_to_28cm_mean"].to_numpy() + best_pipe.predict(te[ALL_FEATURES]), 0.02, 0.65)
    q90 = conformal_interval_quantile(y_va, vp_best, alpha=0.10)
    cov90 = conformal_coverage(y_te, tp_best, q90)
    tmet = evaluate_regression(y_te, tp_best)
    tmet["conformal_90_halfwidth_m3"] = q90
    tmet["conformal_90_coverage"] = cov90

    # Seasonal 2026 breakdown
    te_months = pd.to_datetime(te["time"]).dt.month.map(_season_label)
    seasonal_test = {}
    for sname in sorted(te_months.unique()):
        m = (te_months == sname).to_numpy()
        if m.sum() >= 20:
            seasonal_test[sname] = evaluate_regression(y_te[m], tp_best[m])

    # Leave-One-Hub-Out spatial validation WITHOUT hub_id (<=2024 train -> >=2025 held-out hub)
    loho_results = {}
    for hub in sorted(df["hub_id"].unique()):
        tr_h = tr[tr["hub_id"] != hub]
        te_h = pd.concat([va[va["hub_id"] == hub], te[te["hub_id"] == hub]], ignore_index=True)
        if len(te_h) < 50:
            continue
        m_h = Pipeline([
            ("imp", SimpleImputer(strategy="median")),
            ("reg", LGBMRegressor(n_estimators=200, learning_rate=0.04, num_leaves=31, random_state=RANDOM_SEED, verbose=-1)),
        ])
        m_h.fit(tr_h[DAILY_NUM_FEATURES], tr_h[target_col].to_numpy() - tr_h["soil_moisture_7_to_28cm_mean"].to_numpy())
        p_h = np.clip(te_h["soil_moisture_7_to_28cm_mean"].to_numpy() + m_h.predict(te_h[DAILY_NUM_FEATURES]), 0.02, 0.65)
        hm = evaluate_regression(te_h[target_col].to_numpy(), p_h)
        hm["pers_mae"] = evaluate_regression(te_h[target_col].to_numpy(), te_h["soil_moisture_7_to_28cm_mean"].to_numpy())["mae"]
        loho_results[hub] = hm

    loho_maes = [v["mae"] for v in loho_results.values()]
    loho_pers = [v["pers_mae"] for v in loho_results.values()]
    beats = tmet["mae"] < baseline_pers["mae"] and (len(loho_maes) == 0 or np.mean(loho_maes) <= np.mean(loho_pers))

    feat_names = list(best_pipe.named_steps["pre"].get_feature_names_out())
    drivers = extract_top_feature_drivers(best_pipe.named_steps["reg"], feat_names, top_k=6)

    bundle = {
        "estimator": best_pipe,
        "predicts_delta": True,
        "base_col": "soil_moisture_7_to_28cm_mean",
        "features": ALL_FEATURES,
        "conformal_90_halfwidth_m3": q90,
        "training_bounds": _bounds(tr),
    }
    card = {
        "engine": f"soil_moisture_and_irrigation_t+{horizon_days}d",
        "algorithm": f"{best_name}_moisture_balance_delta",
        "promotion_status": "APPROVED_PRODUCTION_REANALYSIS" if beats else "REJECTED_BASELINE_NOT_BEATEN",
        "training_dataset": "Open-Meteo ERA5-Land Historical Hydrology & Weather (2020-2026, 12 Indian Agro-Climatic Hubs)",
        "dataset_license": "Open-Meteo / Copernicus C3S ERA5-Land (CC BY 4.0)",
        "split_strategy": "Strict chronological holdout (<=2024 train, 2025 val, 2026 test) + 12-Hub Leave-One-Hub-Out",
        "sample_counts": {"train": len(tr), "val": len(va), "test": len(te)},
        "target_variable": f"{target_col} (ERA5-Land ECMWF HTESSEL 7-28 cm reanalysis m3/m3; NOT physical field TDR probe)",
        "features": ALL_FEATURES,
        "baseline_persistence": baseline_pers,
        "candidate_validation_metrics": val_res,
        "test_metrics": tmet,
        "seasonal_test_metrics_2026": seasonal_test,
        "loho_spatial_summary": {
            "hubs_evaluated": len(loho_results),
            "mean_ml_mae": round(float(np.mean(loho_maes)), 4) if loho_maes else None,
            "mean_pers_mae": round(float(np.mean(loho_pers)), 4) if loho_pers else None,
            "per_hub": loho_results,
        },
        "top_feature_drivers": drivers,
        "geographic_applicability": "India 12 agro-climatic hubs (9 Tamil Nadu zones + Andhra Pradesh, Punjab, Maharashtra)",
        "crop_applicability": "Crop-independent soil hydrology (feeds into crop-specific FAO-56 IrrigationEngine limits)",
        "intended_use": f"Short-range ({horizon_days}-day) ERA5-Land reanalysis soil moisture forecast paired with FAO-56 physical constraints",
        "prohibited_use": "MUST NEVER label ERA5-Land reanalysis estimates as physical in-situ soil sensor / TDR measurements",
        "known_limitations": [
            "Calibrated strictly against ERA5-Land reanalysis because GeoPulse DB has 0 verified field soil probes.",
            "Unlogged local canal/borewell irrigation applications are invisible to ~9-11 km ERA5-Land reanalysis.",
        ],
    }
    save_model_artifact(model_name, "2.0.0", bundle, card)
    return card


def _train_binary_risk(
    df: pd.DataFrame,
    target_col: str,
    model_name: str,
    engine_label: str,
    target_desc: str,
    train_end_yr: int = 2024,
    val_yr: int = 2025,
) -> Dict[str, Any]:
    tr, va, te = _split_years(df, "time", train_end_yr, val_yr)
    y_tr = tr[target_col].astype(int).to_numpy()
    y_va = va[target_col].astype(int).to_numpy()
    y_te = te[target_col].astype(int).to_numpy()

    pre_ohe = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), DAILY_NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["hub_id"]),
    ])
    pre_tree = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), DAILY_NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), ["hub_id"]),
    ])

    cands = {
        "logistic_regression": Pipeline([("pre", pre_ohe), ("clf", LogisticRegression(max_iter=1000, random_state=RANDOM_SEED))]),
        "random_forest": Pipeline([("pre", pre_tree), ("clf", RandomForestClassifier(n_estimators=180, max_depth=12, min_samples_leaf=8, random_state=RANDOM_SEED, n_jobs=-1))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("clf", LGBMClassifier(n_estimators=220, learning_rate=0.04, num_leaves=31, min_child_samples=20, random_state=RANDOM_SEED, verbose=-1))]),
        "xgboost": Pipeline([("pre", pre_tree), ("clf", XGBClassifier(n_estimators=220, max_depth=5, learning_rate=0.04, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, eval_metric="logloss", n_jobs=-1))]),
    }

    val_res = {}
    best_name, best_score, best_pipe = None, -1.0, None
    for name, pipe in cands.items():
        pipe.fit(tr[ALL_FEATURES], y_tr)
        vprob = pipe.predict_proba(va[ALL_FEATURES])[:, 1]
        vm = evaluate_binary_classification(y_va, vprob, threshold=0.5)
        val_res[name] = vm
        score = vm.get("roc_auc", vm["f1"])
        if score > best_score:
            best_score, best_name, best_pipe = score, name, pipe

    # Strict validation-only calibration decision: fit 5-fold CV calibration on Train, compare on Val!
    cal = CalibratedClassifierCV(clone(cands[best_name]), method="sigmoid", cv=5)
    cal.fit(tr[ALL_FEATURES], y_tr)
    raw_val_m = val_res[best_name]
    cal_val_m = evaluate_binary_classification(y_va, cal.predict_proba(va[ALL_FEATURES])[:, 1], threshold=0.5)
    use_cal = cal_val_m["brier_score"] <= raw_val_m["brier_score"]

    final_est = cal if use_cal else best_pipe
    final_m = evaluate_binary_classification(y_te, final_est.predict_proba(te[ALL_FEATURES])[:, 1], threshold=0.5)

    val_prob_final = final_est.predict_proba(va[ALL_FEATURES])[:, 1]
    best_thr, best_vf1 = 0.5, -1.0
    for thr in np.linspace(0.20, 0.70, 11):
        f1_v = evaluate_binary_classification(y_va, val_prob_final, threshold=float(thr))["f1"]
        if f1_v > best_vf1:
            best_vf1, best_thr = f1_v, float(thr)
    final_m_tuned = evaluate_binary_classification(y_te, final_est.predict_proba(te[ALL_FEATURES])[:, 1], threshold=best_thr)
    final_m_tuned["optimal_val_threshold"] = round(best_thr, 2)

    clim_prob = np.full(len(y_te), float(np.mean(y_tr)))
    clim_base = evaluate_binary_classification(y_te, clim_prob, threshold=0.5)

    # Strict readiness gate: requires strong ROC-AUC AND operational F1 >= 0.50 & PR-AUC >= 0.40
    passes_prod_gate = (
        final_m_tuned.get("roc_auc", 0.5) >= 0.75
        and final_m_tuned["brier_score"] < clim_base["brier_score"]
        and final_m_tuned["f1"] >= 0.50
        and final_m_tuned.get("pr_auc", 0.0) >= 0.40
    )
    promo_status = "APPROVED_PRODUCTION" if passes_prod_gate else "RESEARCH_PROTOTYPE_LOW_PRECISION"

    feat_names = list(best_pipe.named_steps["pre"].get_feature_names_out())
    drivers = extract_top_feature_drivers(best_pipe.named_steps["clf"], feat_names, top_k=6)

    bundle = {
        "estimator": final_est,
        "base_estimator": best_pipe,
        "decision_threshold": round(best_thr, 2),
        "features": ALL_FEATURES,
        "training_bounds": _bounds(tr),
    }
    card = {
        "engine": engine_label,
        "algorithm": f"{best_name}{'+cv5_sigmoid_calibration' if use_cal else ''}",
        "promotion_status": promo_status,
        "training_dataset": "Open-Meteo ERA5 Historical Weather & Hydrology (2020-2026, 12 Hubs)",
        "dataset_license": "Open-Meteo / Copernicus C3S ERA5 (CC BY 4.0)",
        "split_strategy": f"Strict chronological holdout (<={train_end_yr} train, {val_yr} val, {val_yr + 1}+ test)",
        "sample_counts": {"train": len(tr), "val": len(va), "test": len(te)},
        "target_variable": target_desc,
        "features": ALL_FEATURES,
        "baseline_climatology": clim_base,
        "candidate_validation_metrics": val_res,
        "calibration_validation_check": {"raw_val_brier": raw_val_m["brier_score"], "cal_val_brier": cal_val_m["brier_score"], "selected_calibrated": use_cal},
        "test_metrics_at_0_5": final_m,
        "test_metrics": final_m_tuned,
        "top_feature_drivers": drivers,
        "geographic_applicability": "India 12 agro-climatic hubs (Tamil Nadu, AP, Punjab, Maharashtra)",
        "crop_applicability": "All regional field crops",
        "intended_use": "Probabilistic synoptic outlook complementing live NWP forecasts and safety rules",
        "prohibited_use": "Never override authoritative live NWP alerts or chemical spray wind/rain safety limits",
        "known_limitations": [
            "Synoptic persistence/lag predictors cannot foresee sudden convective storms or wind shifts as accurately as hourly NWP models.",
            "Rare-event models downgraded to RESEARCH_PROTOTYPE_LOW_PRECISION when held-out F1 < 0.50 or PR-AUC < 0.40.",
        ],
    }
    save_model_artifact(model_name, "2.0.0", bundle, card)
    return card


def train_all_era5_engines() -> Dict[str, Any]:
    sm_df = pd.read_csv(PROCESSED_DATA_DIR / "soil_moisture_forecast.csv")
    wr_df = pd.read_csv(PROCESSED_DATA_DIR / "weather_risk_forecast.csv")
    sw_df = pd.read_csv(PROCESSED_DATA_DIR / "sowing_establishment_risk.csv")
    sp_df = pd.read_csv(PROCESSED_DATA_DIR / "morning_spray_window.csv")

    return {
        "soil_t1": _train_soil_regressor(sm_df, "target_sm_root_t1", "soil_moisture_root_t1_regressor", 1),
        "soil_t3": _train_soil_regressor(sm_df, "target_sm_root_t3", "soil_moisture_root_t3_regressor", 3),
        "heavy_rain_48h": _train_binary_risk(wr_df, "target_heavy_rain_48h", "weather_heavy_rain_48h_classifier", "weather_risk", "Next-48h heavy rainfall >= 20 mm"),
        "heat_stress_48h": _train_binary_risk(wr_df, "target_heat_stress_48h", "weather_heat_stress_48h_classifier", "weather_risk", "Next-48h heat stress Tmax >= 37.5 C"),
        "dry_spell_7d": _train_binary_risk(wr_df, "target_dry_spell_7d", "weather_dry_spell_7d_classifier", "weather_risk", "Next-7d dry spell rain < 5 mm"),
        "sowing_14d": _train_binary_risk(sw_df, "target_sowing_adequate_14d", "sowing_establishment_classifier", "sowing_suitability", "14-day germination moisture adequacy (rain >= 20 mm or SM >= 0.24)"),
        "spray_morning": _train_binary_risk(sp_df, "target_morning_spray_safe", "spray_morning_window_classifier", "spray_suitability", "Next-morning physical spray suitability", train_end_yr=2024, val_yr=2025),
    }


if __name__ == "__main__":
    summary = train_all_era5_engines()
    print(json.dumps({k: {"status": v["promotion_status"], "samples": v["sample_counts"], "test": v["test_metrics"]} for k, v in summary.items()}, indent=2))
