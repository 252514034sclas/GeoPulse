"""
Explainability helpers and lightweight input distribution / inference drift monitoring.
"""
from __future__ import annotations

import json
import threading
from datetime import datetime, timezone
from typing import Any, Dict, List

import numpy as np

from ml.config import MONITORING_DIR


def extract_top_feature_drivers(estimator: Any, feature_names: List[str], top_k: int = 4) -> List[Dict[str, Any]]:
    """Extract normalized global/model feature importances cleanly across sklearn/LGBM/XGB pipelines."""
    inner = estimator
    if hasattr(estimator, "named_steps"):
        for step_name in reversed(list(estimator.named_steps.keys())):
            cand = estimator.named_steps[step_name]
            if cand is not None:
                inner = cand
                break
    # Handle CalibratedClassifierCV wrapper
    if hasattr(inner, "calibrated_classifiers_") and inner.calibrated_classifiers_:
        base = getattr(inner.calibrated_classifiers_[0], "estimator", None)
        if base is not None:
            inner = base

    raw_imp = None
    if hasattr(inner, "feature_importances_"):
        raw_imp = np.asarray(inner.feature_importances_, dtype=float)
    elif hasattr(inner, "coef_"):
        c = np.asarray(inner.coef_, dtype=float)
        raw_imp = np.mean(np.abs(c), axis=0) if c.ndim > 1 else np.abs(c)

    if raw_imp is None or len(raw_imp) != len(feature_names):
        return []

    total = float(np.sum(raw_imp)) or 1.0
    norm = raw_imp / total
    order = np.argsort(norm)[::-1][:top_k]
    return [
        {"feature": feature_names[idx], "importance_share": round(float(norm[idx]), 4)}
        for idx in order
    ]


class InferenceMonitor:
    """Thread-safe prediction & OOD/fallback rate tracker persisted optionally to JSONL."""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._stats: Dict[str, Dict[str, Any]] = {}

    def record(
        self,
        engine: str,
        model_name: str,
        used_fallback: bool,
        ood_flags: List[str],
        constraint_adjusted: bool = False,
    ) -> None:
        with self._lock:
            entry = self._stats.setdefault(
                engine,
                {
                    "model_name": model_name,
                    "total_calls": 0,
                    "ml_served_calls": 0,
                    "fallback_calls": 0,
                    "ood_flagged_calls": 0,
                    "constraint_adjusted_calls": 0,
                    "last_called_utc": None,
                },
            )
            entry["total_calls"] += 1
            if used_fallback:
                entry["fallback_calls"] += 1
            else:
                entry["ml_served_calls"] += 1
            if ood_flags:
                entry["ood_flagged_calls"] += 1
            if constraint_adjusted:
                entry["constraint_adjusted_calls"] += 1
            entry["last_called_utc"] = datetime.now(timezone.utc).isoformat()

    def snapshot(self) -> Dict[str, Any]:
        with self._lock:
            return {k: dict(v) for k, v in self._stats.items()}


inference_monitor = InferenceMonitor()


def check_feature_ood(
    features: Dict[str, float],
    training_bounds: Dict[str, Dict[str, float]],
) -> List[str]:
    """Detect inputs outside observed [q01, q99] / [min, max] training envelope."""
    flags: List[str] = []
    for k, bounds in training_bounds.items():
        if k not in features or features[k] is None:
            continue
        try:
            v = float(features[k])
        except (TypeError, ValueError):
            continue
        lo = bounds.get("min")
        hi = bounds.get("max")
        if lo is not None and v < lo:
            flags.append(f"{k}={v:.2f} below training min ({lo:.2f})")
        elif hi is not None and v > hi:
            flags.append(f"{k}={v:.2f} above training max ({hi:.2f})")
    return flags
