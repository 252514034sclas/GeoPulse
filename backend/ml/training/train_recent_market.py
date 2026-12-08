"""
Recent Real-Data Market Forecasting Trainers (Upgrading 2017-stale AGMARKNET):
1) WFP / India Dept. of Consumer Affairs Monthly Commodity Price Forecaster (2010 -> 2026-10-15)
   Strict chronological holdout: <=2023 train, 2024 val, 2025-2026 test.
2) Zenodo 20152373 Salem & Perambalur Tamil Nadu Cotton Weekly Forecaster (2010 -> 2025)
   Strict chronological holdout: <=2022 train, 2023-2024 val, 2025 test.
"""
from __future__ import annotations

import json
from typing import Any, Dict

import numpy as np
import pandas as pd
from lightgbm import LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBRegressor

from ml.config import PROCESSED_DATA_DIR, RANDOM_SEED
from ml.evaluation.metrics import evaluate_regression
from ml.explainability.attributions import extract_top_feature_drivers
from ml.preprocessing.validators import assert_chronological_no_leakage
from ml.registry.manager import save_model_artifact


def train_wfp_india_monthly_model() -> Dict[str, Any]:
    df = pd.read_csv(PROCESSED_DATA_DIR / "wfp_india_monthly_panel.csv")
    tr = df[df["year"] <= 2023].copy()
    va = df[df["year"] == 2024].copy()
    te = df[df["year"] >= 2025].copy()
    assert_chronological_no_leakage(tr["date"], va["date"], te["date"], "wfp_india_monthly")

    num_cols = ["month", "doy_sin", "doy_cos", "price_t0_inr_kg", "ret_1m", "ret_3m", "ret_6m", "roll_mean_6m", "roll_std_6m"]
    cat_cols = ["commodity", "state"]
    all_cols = num_cols + cat_cols

    pre_ohe = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])
    pre_tree = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])

    y_tr_ratio = np.log(tr["target_price_1m_inr_kg"].to_numpy() / tr["price_t0_inr_kg"].to_numpy())
    y_va = va["target_price_1m_inr_kg"].to_numpy()
    y_te = te["target_price_1m_inr_kg"].to_numpy()

    pers_test = te["price_t0_inr_kg"].to_numpy()
    pers_base = {"name": "NaivePersistence (price_t0_inr_kg)", **evaluate_regression(y_te, pers_test)}

    cands = {
        "ridge": Pipeline([("pre", pre_ohe), ("reg", Ridge(alpha=10.0))]),
        "random_forest": Pipeline([("pre", pre_tree), ("reg", RandomForestRegressor(n_estimators=160, max_depth=12, min_samples_leaf=8, random_state=RANDOM_SEED, n_jobs=-1))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("reg", LGBMRegressor(n_estimators=260, learning_rate=0.04, num_leaves=31, random_state=RANDOM_SEED, verbose=-1))]),
        "xgboost": Pipeline([("pre", pre_tree), ("reg", XGBRegressor(n_estimators=260, max_depth=5, learning_rate=0.04, random_state=RANDOM_SEED, n_jobs=-1))]),
    }

    val_res = {}
    best_name, best_mae, best_pipe = None, 1e9, None
    for name, pipe in cands.items():
        pipe.fit(tr[all_cols], y_tr_ratio)
        vp = va["price_t0_inr_kg"].to_numpy() * np.exp(np.clip(pipe.predict(va[all_cols]), -0.45, 0.45))
        vm = evaluate_regression(y_va, vp)
        val_res[name] = vm
        if vm["mae"] < best_mae:
            best_mae, best_name, best_pipe = vm["mae"], name, pipe

    vp_best = va["price_t0_inr_kg"].to_numpy() * np.exp(np.clip(best_pipe.predict(va[all_cols]), -0.45, 0.45))
    tp_best = te["price_t0_inr_kg"].to_numpy() * np.exp(np.clip(best_pipe.predict(te[all_cols]), -0.45, 0.45))
    rel_err = np.abs(y_va - vp_best) / np.maximum(va["price_t0_inr_kg"].to_numpy(), 1.0)
    rel_q90 = round(float(np.quantile(rel_err, min(1.0, 0.90 * (len(rel_err) + 1) / len(rel_err)))), 4)
    cov90 = round(float(np.mean(np.abs(y_te - tp_best) <= te["price_t0_inr_kg"].to_numpy() * rel_q90)), 4)

    tmet = evaluate_regression(y_te, tp_best)
    tmet["conformal_90_rel_halfwidth"] = rel_q90
    tmet["conformal_90_coverage"] = cov90

    per_comm = {}
    for c in sorted(df["commodity"].unique()):
        m = te["commodity"] == c
        if m.sum() > 0:
            per_comm[c] = {
                "ml": evaluate_regression(y_te[m], tp_best[m]),
                "persistence": evaluate_regression(y_te[m], pers_test[m]),
            }

    beats = tmet["mae"] < pers_base["mae"]
    feat_names = list(best_pipe.named_steps["pre"].get_feature_names_out())
    drivers = extract_top_feature_drivers(best_pipe.named_steps["reg"], feat_names, top_k=6)

    bundle = {
        "estimator": best_pipe,
        "features": all_cols,
        "num_features": num_cols,
        "cat_features": cat_cols,
        "conformal_90_rel_halfwidth": rel_q90,
        "training_bounds": {c: {"min": round(float(tr[c].quantile(0.005)), 4), "max": round(float(tr[c].quantile(0.995)), 4)} for c in num_cols},
    }
    card = {
        "engine": "market_intelligence_2026_monthly",
        "algorithm": f"{best_name}_log_return_1m",
        "promotion_status": "APPROVED_PRODUCTION_MONTHLY_RETAIL" if beats else "RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE",
        "training_dataset": "WFP / India Dept. of Consumer Affairs Food Prices (2010-2026-10-15, HDX CC BY-IGO)",
        "dataset_license": "CC BY-IGO (World Food Programme / India Dept. of Consumer Affairs)",
        "split_strategy": "Chronological holdout (<=2023 train, 2024 val, 2025-2026-10 test)",
        "sample_counts": {"train": len(tr), "val": len(va), "test": len(te)},
        "target_variable": "target_price_1m_inr_kg (next-month retail market price INR/kg; convert x100 for INR/qtl retail index)",
        "features": all_cols,
        "baselines": {"persistence": pers_base},
        "candidate_validation_metrics": val_res,
        "test_metrics": tmet,
        "per_commodity_test": per_comm,
        "top_feature_drivers": drivers,
        "geographic_applicability": "India states & retail/monitoring markets including Tamil Nadu through October 2026",
        "crop_applicability": sorted(df["commodity"].unique().tolist()),
        "intended_use": "Up-to-date 2025-2026 monthly commodity price direction and uncertainty outlook",
        "prohibited_use": "Represents monthly consumer retail price index (INR/kg), NOT daily wholesale APMC auction clearing prices",
        "known_limitations": [
            "Tracks monthly Consumer Affairs / WFP price series (not daily mandi arrivals) because live api.data.gov.in key is blocked/timing out.",
        ],
    }
    save_model_artifact("wfp_india_monthly_price_regressor", "2.0.0", bundle, card)
    return card


def train_tn_cotton_weekly_model() -> Dict[str, Any]:
    df = pd.read_csv(PROCESSED_DATA_DIR / "tn_cotton_weekly_2010_2025.csv")
    tr = df[df["year"] <= 2022].copy()
    va = df[(df["year"] >= 2023) & (df["year"] <= 2024)].copy()
    te = df[df["year"] >= 2025].copy()
    assert_chronological_no_leakage(tr["year"], va["year"], te["year"], "tn_cotton_2010_2025")

    num_cols = ["woy_sin", "woy_cos", "tmin", "tmax", "rf_mm", "rh_pct", "rf_4w", "tmax_4w", "rh_4w", "price_t0_inr_qtl", "ret_1w", "ret_4w", "ret_8w", "roll_mean_8w", "roll_std_8w"]
    cat_cols = ["district"]
    all_cols = num_cols + cat_cols

    pre_ohe = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])
    pre_tree = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), num_cols),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), cat_cols),
    ])

    y_tr = np.log(tr["target_price_4w_inr_qtl"].to_numpy() / tr["price_t0_inr_qtl"].to_numpy())
    y_va = va["target_price_4w_inr_qtl"].to_numpy()
    y_te = te["target_price_4w_inr_qtl"].to_numpy()
    pers_base = evaluate_regression(y_te, te["price_t0_inr_qtl"].to_numpy())

    cands = {
        "ridge": Pipeline([("pre", pre_ohe), ("reg", Ridge(alpha=20.0))]),
        "random_forest": Pipeline([("pre", pre_tree), ("reg", RandomForestRegressor(n_estimators=150, max_depth=8, min_samples_leaf=8, random_state=RANDOM_SEED))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("reg", LGBMRegressor(n_estimators=150, learning_rate=0.03, num_leaves=15, min_child_samples=15, random_state=RANDOM_SEED, verbose=-1))]),
    }

    val_res, best_name, best_mae, best_pipe = {}, None, 1e9, None
    for name, pipe in cands.items():
        pipe.fit(tr[all_cols], y_tr)
        vp = va["price_t0_inr_qtl"].to_numpy() * np.exp(np.clip(pipe.predict(va[all_cols]), -0.4, 0.4))
        vm = evaluate_regression(y_va, vp)
        val_res[name] = vm
        if vm["mae"] < best_mae:
            best_mae, best_name, best_pipe = vm["mae"], name, pipe

    tp = te["price_t0_inr_qtl"].to_numpy() * np.exp(np.clip(best_pipe.predict(te[all_cols]), -0.4, 0.4))
    tmet = evaluate_regression(y_te, tp)
    beats = tmet["mae"] < pers_base["mae"]
    card = {
        "engine": "tn_cotton_market_4w",
        "algorithm": f"{best_name}_log_return_4w",
        "promotion_status": "APPROVED_PRODUCTION" if beats else "RESEARCH_PROTOTYPE_PERSISTENCE_COMPETITIVE",
        "training_dataset": "Zenodo 20152373 Salem & Perambalur TN Cotton Weekly Price & Weather (2010-2025)",
        "dataset_license": "CC BY 4.0",
        "split_strategy": "Chronological holdout (<=2022 train, 2023-2024 val, 2025 test)",
        "sample_counts": {"train": len(tr), "val": len(va), "test": len(te)},
        "target_variable": "target_price_4w_inr_qtl (Cotton 4-week ahead price INR/quintal)",
        "features": all_cols,
        "baselines": {"persistence": pers_base},
        "candidate_validation_metrics": val_res,
        "test_metrics": tmet,
        "geographic_applicability": "Salem & Perambalur, Tamil Nadu",
        "crop_applicability": ["Cotton"],
        "intended_use": "Tamil Nadu cotton 4-week price benchmark vs persistence",
        "prohibited_use": "Only covers 2 TN cotton districts through 2025; do not treat as guaranteed clearing price",
        "known_limitations": [
            "Limited to Salem and Perambalur districts (1,646 weeks total) ending 2025."
        ],
    }
    save_model_artifact("tn_cotton_weekly_price_regressor", "1.0.0", {"estimator": best_pipe, "features": all_cols}, card)
    return card


if __name__ == "__main__":
    print("=== WFP 2010-2026 ===", json.dumps({k: v for k, v in train_wfp_india_monthly_model().items() if k in ("promotion_status", "sample_counts", "baselines", "test_metrics")}, indent=2))
    print("=== TN COTTON 2010-2025 ===", json.dumps({k: v for k, v in train_tn_cotton_weekly_model().items() if k in ("promotion_status", "sample_counts", "baselines", "test_metrics")}, indent=2))
