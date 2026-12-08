"""
Model evaluation metrics, chronological/group split verifiers, baseline comparators,
and split-conformal prediction interval utilities.
"""
from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

import numpy as np
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    log_loss,
    mean_absolute_error,
    precision_score,
    r2_score,
    roc_auc_score,
    root_mean_squared_error,
)


def evaluate_regression(y_true: np.ndarray, y_pred: np.ndarray) -> Dict[str, float]:
    y_true = np.asarray(y_true, dtype=float)
    y_pred = np.asarray(y_pred, dtype=float)
    mae = float(mean_absolute_error(y_true, y_pred))
    rmse = float(root_mean_squared_error(y_true, y_pred))
    r2 = float(r2_score(y_true, y_pred))
    denom = np.where(np.abs(y_true) > 1e-6, np.abs(y_true), 1.0)
    mape = float(np.mean(np.abs(y_true - y_pred) / denom) * 100.0)
    smape = float(np.mean(2.0 * np.abs(y_true - y_pred) / (np.abs(y_true) + np.abs(y_pred) + 1e-9)) * 100.0)
    residuals = y_true - y_pred
    return {
        "mae": round(mae, 4),
        "rmse": round(rmse, 4),
        "r2": round(r2, 4),
        "mape_pct": round(mape, 3),
        "smape_pct": round(smape, 3),
        "residual_mean": round(float(np.mean(residuals)), 4),
        "residual_std": round(float(np.std(residuals)), 4),
        "n_samples": int(len(y_true)),
    }


def conformal_interval_quantile(y_val_true: np.ndarray, y_val_pred: np.ndarray, alpha: float = 0.10) -> float:
    """Compute split-conformal absolute residual quantile (90% interval when alpha=0.10)."""
    abs_res = np.abs(np.asarray(y_val_true, dtype=float) - np.asarray(y_val_pred, dtype=float))
    n = len(abs_res)
    if n == 0:
        return 0.0
    q_level = min(1.0, ((1.0 - alpha) * (n + 1)) / n)
    return round(float(np.quantile(abs_res, q_level)), 4)


def conformal_coverage(y_test_true: np.ndarray, y_test_pred: np.ndarray, q_halfwidth: float) -> float:
    hits = np.abs(np.asarray(y_test_true, dtype=float) - np.asarray(y_test_pred, dtype=float)) <= q_halfwidth
    return round(float(np.mean(hits)), 4)


def evaluate_binary_classification(y_true: np.ndarray, y_prob: np.ndarray, threshold: float = 0.5) -> Dict[str, Any]:
    y_true = np.asarray(y_true, dtype=int)
    y_prob = np.clip(np.asarray(y_prob, dtype=float), 1e-6, 1.0 - 1e-6)
    y_pred = (y_prob >= threshold).astype(int)
    pos_rate = float(np.mean(y_true))
    out: Dict[str, Any] = {
        "n_samples": int(len(y_true)),
        "positive_rate": round(pos_rate, 4),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "precision": round(float(precision_score(y_true, y_pred, zero_division=0)), 4),
        "recall": round(float(precision_score_recall := __import__("sklearn.metrics").metrics.recall_score(y_true, y_pred, zero_division=0)), 4),
        "f1": round(float(f1_score(y_true, y_pred, zero_division=0)), 4),
        "brier_score": round(float(brier_score_loss(y_true, y_prob)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=[0, 1]).tolist(),
    }
    if len(np.unique(y_true)) > 1:
        out["roc_auc"] = round(float(roc_auc_score(y_true, y_prob)), 4)
        out["pr_auc"] = round(float(average_precision_score(y_true, y_prob)), 4)
    return out


def evaluate_multiclass(y_true: np.ndarray, y_pred: np.ndarray, y_prob: Optional[np.ndarray] = None, labels: Optional[List] = None) -> Dict[str, Any]:
    out: Dict[str, Any] = {
        "n_samples": int(len(y_true)),
        "accuracy": round(float(accuracy_score(y_true, y_pred)), 4),
        "macro_f1": round(float(f1_score(y_true, y_pred, average="macro", zero_division=0)), 4),
        "weighted_f1": round(float(f1_score(y_true, y_pred, average="weighted", zero_division=0)), 4),
        "confusion_matrix": confusion_matrix(y_true, y_pred, labels=labels).tolist(),
    }
    if y_prob is not None:
        try:
            out["log_loss"] = round(float(log_loss(y_true, y_prob, labels=labels)), 4)
        except Exception:
            pass
    return out
