"""
Real-data chronological training & evaluation for Market Intelligence (Engine J)
using genuine 2012-2017 AGMARKNET wholesale market prices.
Enforces strict temporal separation: <=2015 train, 2016 val, 2017 test.
"""
from __future__ import annotations

import json
from typing import Any, Dict

import numpy as np
import pandas as pd
from lightgbm import LGBMClassifier, LGBMRegressor
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import RandomForestRegressor
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression, Ridge
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler
from xgboost import XGBClassifier, XGBRegressor

from ml.config import PROCESSED_DATA_DIR, RANDOM_SEED
from ml.evaluation.metrics import (
    conformal_coverage,
    conformal_interval_quantile,
    evaluate_multiclass,
    evaluate_regression,
)
from ml.explainability.attributions import extract_top_feature_drivers
from ml.preprocessing.validators import assert_chronological_no_leakage
from ml.registry.manager import save_model_artifact

NUM_FEATURES = [
    "month",
    "doy_sin",
    "doy_cos",
    "modal_price_t0",
    "price_spread_t0",
    "arrivals_t0",
    "ret_1obs",
    "ret_3obs",
    "ret_7obs",
    "roll_mean_14obs",
    "roll_std_14obs",
    "roll_arrivals_mean",
]
CAT_FEATURES = ["commodity", "state"]
ALL_FEATURES = NUM_FEATURES + CAT_FEATURES


def train_agmarknet_market_models() -> Dict[str, Any]:
    df = pd.read_csv(PROCESSED_DATA_DIR / "agmarknet_7d_panel.csv")
    train = df[df["year"] <= 2015].copy()
    val = df[df["year"] == 2016].copy()
    test = df[df["year"] >= 2017].copy()
    assert_chronological_no_leakage(train["date"], val["date"], test["date"], "agmarknet_7d")

    pre_ohe = ColumnTransformer([
        ("num", Pipeline([("imp", SimpleImputer(strategy="median")), ("sc", StandardScaler())]), NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT_FEATURES),
    ])
    pre_tree = ColumnTransformer([
        ("num", SimpleImputer(strategy="median"), NUM_FEATURES),
        ("cat", OneHotEncoder(handle_unknown="ignore", sparse_output=False), CAT_FEATURES),
    ])

    # ------------------------------------------------------------------
    # 1. 7-Day Modal Price Regression (predicting log return around price_t0 or direct price)
    # Note: Predicting log_ratio = log(target_price_7d / modal_price_t0) makes gradient-boosted trees
    # invariant to absolute commodity price scale changes across Rice/Wheat/Black Gram!
    # ------------------------------------------------------------------
    y_tr_ratio = np.log(train["target_price_7d"].to_numpy() / train["modal_price_t0"].to_numpy())
    y_va_price = val["target_price_7d"].to_numpy()
    y_te_price = test["target_price_7d"].to_numpy()

    pers_test = test["modal_price_t0"].to_numpy()
    roll_test = test["roll_mean_14obs"].to_numpy()
    baseline_pers = {"name": "NaivePersistence (modal_price_t0)", **evaluate_regression(y_te_price, pers_test)}
    baseline_roll = {"name": "Rolling14ObsMean", **evaluate_regression(y_te_price, roll_test)}

    reg_cands = {
        "ridge": Pipeline([("pre", pre_ohe), ("reg", Ridge(alpha=10.0))]),
        "random_forest": Pipeline([("pre", pre_tree), ("reg", RandomForestRegressor(n_estimators=160, max_depth=12, min_samples_leaf=10, random_state=RANDOM_SEED, n_jobs=-1))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("reg", LGBMRegressor(n_estimators=250, learning_rate=0.04, num_leaves=31, min_child_samples=30, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, verbose=-1))]),
        "xgboost": Pipeline([("pre", pre_tree), ("reg", XGBRegressor(n_estimators=250, max_depth=5, learning_rate=0.04, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, n_jobs=-1))]),
    }

    reg_val_results = {}
    best_reg_name = None
    best_reg_mae = 1e9
    best_reg = None
    for name, pipe in reg_cands.items():
        pipe.fit(train[ALL_FEATURES], y_tr_ratio)
        vp = val["modal_price_t0"].to_numpy() * np.exp(np.clip(pipe.predict(val[ALL_FEATURES]), -0.45, 0.45))
        vm = evaluate_regression(y_va_price, vp)
        reg_val_results[name] = vm
        if vm["mae"] < best_reg_mae:
            best_reg_mae = vm["mae"]
            best_reg_name = name
            best_reg = pipe

    val_pred_reg = val["modal_price_t0"].to_numpy() * np.exp(np.clip(best_reg.predict(val[ALL_FEATURES]), -0.45, 0.45))
    test_pred_reg = test["modal_price_t0"].to_numpy() * np.exp(np.clip(best_reg.predict(test[ALL_FEATURES]), -0.45, 0.45))
    # Relative percentage error halfwidth is much cleaner across crops
    val_rel_err = np.abs(y_va_price - val_pred_reg) / np.maximum(val["modal_price_t0"].to_numpy(), 1.0)
    n_v = len(val_rel_err)
    rel_q90 = round(float(np.quantile(val_rel_err, min(1.0, (0.90 * (n_v + 1)) / n_v))), 4)
    abs_halfwidths = test["modal_price_t0"].to_numpy() * rel_q90
    cov_90 = round(float(np.mean(np.abs(y_te_price - test_pred_reg) <= abs_halfwidths)), 4)

    reg_test_metrics = evaluate_regression(y_te_price, test_pred_reg)
    reg_test_metrics["conformal_90_rel_halfwidth"] = rel_q90
    reg_test_metrics["conformal_90_coverage"] = cov_90

    per_comm_reg = {}
    for c in sorted(df["commodity"].unique()):
        m = test["commodity"] == c
        if m.sum() > 0:
            per_comm_reg[c] = {
                "ml": evaluate_regression(y_te_price[m], test_pred_reg[m]),
                "persistence": evaluate_regression(y_te_price[m], pers_test[m]),
            }

    reg_beats_pers = reg_test_metrics["mae"] <= baseline_pers["mae"]
    feat_names = list(best_reg.named_steps["pre"].get_feature_names_out())
    reg_drivers = extract_top_feature_drivers(best_reg.named_steps["reg"], feat_names, top_k=6)

    reg_bounds = {c: {"min": round(float(train[c].quantile(0.005)), 4), "max": round(float(train[c].quantile(0.995)), 4)} for c in NUM_FEATURES}
    reg_bundle = {
        "estimator": best_reg,
        "predicts_log_ratio": True,
        "features": ALL_FEATURES,
        "num_features": NUM_FEATURES,
        "cat_features": CAT_FEATURES,
        "conformal_90_rel_halfwidth": rel_q90,
        "training_bounds": reg_bounds,
    }
    reg_card = {
        "engine": "market_intelligence",
        "algorithm": f"{best_reg_name}_log_return_over_spot",
        "promotion_status": "HISTORICAL_BASELINE_2017_ONLY",
        "training_dataset": "AGMARKNET Wholesale Daily Arrivals & Prices (2012-2017, Directorate of Marketing & Inspection via iancovert/Agmarknet)",
        "dataset_license": "Public Government Agricultural Market Data (Open Research Archive)",
        "split_strategy": "Chronological strict holdout (2012-2015 train, 2016 val, 2017 test)",
        "sample_counts": {"train": len(train), "val": len(val), "test": len(test)},
        "target_variable": "target_price_7d (INR/quintal 5-9 days forward observed trading day)",
        "features": ALL_FEATURES,
        "baselines": {"persistence": baseline_pers, "rolling_14obs_mean": baseline_roll},
        "candidate_validation_metrics": reg_val_results,
        "test_metrics": reg_test_metrics,
        "per_commodity_test": per_comm_reg,
        "top_feature_drivers": reg_drivers,
        "geographic_applicability": "Historical 2012-2017 Indian APMC markets ONLY (stale for 2026 live operations)",
        "crop_applicability": sorted(df["commodity"].unique().tolist()),
        "intended_use": "Historical research baseline; NOT approved for current 2026 price intelligence while api.data.gov.in access is blocked",
        "prohibited_use": "MUST NOT present 2012-2017 AGMARKNET model as live 2026 market prediction",
        "known_limitations": [
            "Dataset ends in 2017 (9 years stale relative to 2026) and Rice/Soyabean 2017 MAE trails naive persistence.",
            "Live api.data.gov.in AGMARKNET API timed out / returned HTTP 403; use WFP 2010-2026 or Zenodo Cotton 2010-2025 models for current trends.",
        ],
    }
    save_model_artifact("mandi_price_7d_regressor", "1.0.0", reg_bundle, reg_card)

    # ------------------------------------------------------------------
    # 2. 7-Day Price Direction Classifier (-1 DOWN, 0 STABLE, +1 UP) mapped to 0, 1, 2
    # ------------------------------------------------------------------
    y_tr_cls = (train["target_direction_7d"].to_numpy() + 1).astype(int)
    y_va_cls = (val["target_direction_7d"].to_numpy() + 1).astype(int)
    y_te_cls = (test["target_direction_7d"].to_numpy() + 1).astype(int)
    # Majority class baseline ("STABLE" = 1)
    maj_cls = int(np.bincount(y_tr_cls).argmax())
    cls_baseline = evaluate_multiclass(y_te_cls, np.full_like(y_te_cls, maj_cls), labels=[0, 1, 2])

    cls_cands = {
        "logistic_regression": Pipeline([("pre", pre_ohe), ("clf", LogisticRegression(max_iter=1000, class_weight="balanced", random_state=RANDOM_SEED))]),
        "lightgbm": Pipeline([("pre", pre_tree), ("clf", LGBMClassifier(n_estimators=220, learning_rate=0.04, num_leaves=31, class_weight="balanced", random_state=RANDOM_SEED, verbose=-1))]),
        "xgboost": Pipeline([("pre", pre_tree), ("clf", XGBClassifier(n_estimators=220, max_depth=5, learning_rate=0.04, subsample=0.85, colsample_bytree=0.85, random_state=RANDOM_SEED, eval_metric="mlogloss", n_jobs=-1))]),
    }

    cls_val_results = {}
    best_cls_name = None
    best_cls_f1 = -1.0
    best_cls = None
    for name, pipe in cls_cands.items():
        pipe.fit(train[ALL_FEATURES], y_tr_cls)
        vp = pipe.predict(val[ALL_FEATURES])
        vprob = pipe.predict_proba(val[ALL_FEATURES])
        vm = evaluate_multiclass(y_va_cls, vp, vprob, labels=[0, 1, 2])
        cls_val_results[name] = vm
        if vm["macro_f1"] > best_cls_f1:
            best_cls_f1 = vm["macro_f1"]
            best_cls_name = name
            best_cls = pipe

    tp = best_cls.predict(test[ALL_FEATURES])
    tprob = best_cls.predict_proba(test[ALL_FEATURES])
    cls_test = evaluate_multiclass(y_te_cls, tp, tprob, labels=[0, 1, 2])
    cls_bundle = {
        "estimator": best_cls,
        "class_labels": ["DOWN_GT_2PCT", "STABLE", "UP_GT_2PCT"],
        "features": ALL_FEATURES,
        "training_bounds": reg_bounds,
    }
    cls_card = {
        "engine": "market_intelligence_direction",
        "algorithm": best_cls_name,
        "promotion_status": "HISTORICAL_BASELINE_2017_ONLY",
        "training_dataset": reg_card["training_dataset"],
        "dataset_license": reg_card["dataset_license"],
        "split_strategy": reg_card["split_strategy"],
        "sample_counts": reg_card["sample_counts"],
        "target_variable": "target_direction_7d (DOWN <= -2%, STABLE, UP >= +2%)",
        "features": ALL_FEATURES,
        "baseline_majority": cls_baseline,
        "candidate_validation_metrics": cls_val_results,
        "test_metrics": cls_test,
        "top_feature_drivers": extract_top_feature_drivers(best_cls.named_steps["clf"], list(best_cls.named_steps["pre"].get_feature_names_out()), top_k=6),
        "geographic_applicability": reg_card["geographic_applicability"],
        "crop_applicability": reg_card["crop_applicability"],
        "intended_use": "Directional selling-window guidance alongside price bands",
        "prohibited_use": "Do not treat as financial advice or certainty",
        "known_limitations": reg_card["known_limitations"],
    }
    save_model_artifact("mandi_direction_7d_classifier", "1.0.0", cls_bundle, cls_card)
    return {"regression": reg_card, "direction": cls_card}


if __name__ == "__main__":
    out = train_agmarknet_market_models()
    print("=== MANDI REG ===", json.dumps({k: out["regression"][k] for k in ("algorithm", "promotion_status", "sample_counts", "baselines", "test_metrics")}, indent=2))
    print("=== MANDI CLS ===", json.dumps({k: out["direction"][k] for k in ("algorithm", "promotion_status", "baseline_majority", "test_metrics")}, indent=2))
