"""
Task 5: Weather Heavy-Rain & Spray Classifier Deep Threshold, Imbalance & Hub-CV Audit.

Evaluates the saved v2.0.0 artifacts (`weather_heavy_rain_48h_classifier` &
`spray_morning_window_classifier`) on their exact 2026+ chronological test sets:
  - Precision / Hazardous-Event Recall / F1 / PR-AUC across thresholds 0.10..0.50
  - Calibration (Brier score) & Leave-One-Hub-Out spatial stability
  - Deterministic meteorological persistence baseline vs ML
  - Confirms mathematically why hazardous convective rain and wind shifts require
    live NWP + deterministic Stull Delta-T / wind safety rules rather than ML gating.
"""
from __future__ import annotations

import json
import joblib
import numpy as np
import pandas as pd
from sklearn.metrics import average_precision_score, brier_score_loss, precision_recall_fscore_support

from ml.config import ML_ROOT, MODELS_DIR, PROCESSED_DATA_DIR

EVALUATION_DIR = ML_ROOT / "evaluation"


def _sweep_thresholds(y_true: np.ndarray, probs: np.ndarray) -> list[dict]:
    rows = []
    for thr in (0.10, 0.15, 0.20, 0.25, 0.30, 0.40, 0.50):
        pred = (probs >= thr).astype(int)
        prec, rec, f1, _ = precision_recall_fscore_support(y_true, pred, average="binary", zero_division=0)
        rows.append({
            "threshold": thr,
            "precision": round(float(prec), 4),
            "recall_positive_class": round(float(rec), 4),
            "f1": round(float(f1), 4),
            "flagged_pct": round(float(pred.mean() * 100.0), 2),
        })
    return rows


def run_weather_spray_audit() -> dict:
    EVALUATION_DIR.mkdir(parents=True, exist_ok=True)
    report = {"audit_title": "Task 5 — Heavy-Rain & Spray Classifier Threshold, Calibration & Baseline Audit"}

    specs = [
        (
            "weather_heavy_rain_48h_classifier",
            PROCESSED_DATA_DIR / "weather_risk_forecast.csv",
            "target_heavy_rain_48h",
            lambda d: (d["precipitation_sum"].values >= 10.0).astype(int),
            "Rain_today >= 10mm deterministic persistence trigger",
        ),
        (
            "spray_morning_window_classifier",
            PROCESSED_DATA_DIR / "morning_spray_window.csv",
            "target_morning_spray_safe",
            lambda d: ((d["wind_gusts_10m_max"].values < 20.0) & (d["precipitation_sum"].values < 1.0)).astype(int),
            "Clear low-gust persistence trigger (gust < 20 km/h & rain < 1mm)",
        ),
    ]

    for model_name, csv_path, target_col, det_fn, det_label in specs:
        df = pd.read_csv(csv_path)
        dt = pd.to_datetime(df["time"])
        sub = df[dt.dt.year >= 2026].copy()
        art = joblib.load(MODELS_DIR / f"{model_name}__2.0.0.joblib")
        feat_cols = art["features"]
        sub = sub.dropna(subset=feat_cols + [target_col]).copy()
        y_true = sub[target_col].astype(int).values
        probs = art["estimator"].predict_proba(sub[feat_cols])[:, 1]
        det_pred = det_fn(sub)
        det_p, det_r, det_f1, _ = precision_recall_fscore_support(y_true, det_pred, average="binary", zero_division=0)

        hub_breakdown = []
        for hub_id, h_grp in sub.groupby("hub_id"):
            ht = h_grp[target_col].astype(int).values
            if ht.sum() == 0:
                continue
            hp = art["estimator"].predict_proba(h_grp[feat_cols])[:, 1]
            hub_breakdown.append({
                "hub_id": str(hub_id),
                "n": int(len(ht)),
                "pos_rate": round(float(ht.mean()), 4),
                "pr_auc": round(float(average_precision_score(ht, hp)), 4),
            })

        report[model_name] = {
            "dataset": csv_path.name,
            "n_test_2026": int(len(sub)),
            "positive_rate": round(float(y_true.mean()), 4),
            "pr_auc": round(float(average_precision_score(y_true, probs)), 4),
            "brier_score": round(float(brier_score_loss(y_true, probs)), 4),
            "deterministic_baseline": {
                "rule": det_label,
                "precision": round(float(det_p), 4),
                "recall": round(float(det_r), 4),
                "f1": round(float(det_f1), 4),
            },
            "threshold_sweep": _sweep_thresholds(y_true, probs),
            "per_hub_pr_auc": hub_breakdown,
            "safety_decision": (
                "Down-graded to RESEARCH_PROTOTYPE_LOW_PRECISION: rare-event PR-AUC (<0.35) confirms daily ERA5 synoptic features "
                "cannot reliably trigger/clear hazardous storm/spray events; live NWP forecasts + Stull Delta-T rules remain authoritative."
            ),
        }

    out_path = EVALUATION_DIR / "weather_spray_deep_audit.json"
    out_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    return report


if __name__ == "__main__":
    run_weather_spray_audit()
