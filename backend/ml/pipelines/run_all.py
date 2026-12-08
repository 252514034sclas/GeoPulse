"""
End-to-end reproducible GeoPulse ML pipeline runner.
Executes dataset validation, feature building, training, evaluation, and Model Card registration.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone

from ml.config import REGISTRY_DIR
from ml.feature_store.builders import (
    build_agmarknet_timeseries,
    build_hydrology_weather_spray_sowing_datasets,
    build_recent_market_datasets,
    build_sentinel2_vegetation_dataset,
    build_yield_and_crop_datasets,
)
from ml.pipelines.observation_pipelines import get_pipeline_only_engine_cards
from ml.registry.manager import APPROVED_PROMOTION_STATUSES
from ml.training.train_agmarknet_market import train_agmarknet_market_models
from ml.training.train_crop_and_yield import train_crop_suitability_engine, train_crop_yield_engine
from ml.training.train_hydrology_weather_spray_sowing import train_all_era5_engines
from ml.training.train_recent_market import train_tn_cotton_weekly_model, train_wfp_india_monthly_model
from ml.training.train_sentinel_vegetation import train_sentinel2_models


def run_all() -> dict:
    _, _, rep_icr = build_yield_and_crop_datasets()
    _, rep_era5 = build_hydrology_weather_spray_sowing_datasets()
    _, rep_agm = build_agmarknet_timeseries()
    _, reps_recent = build_recent_market_datasets()
    _, rep_s2 = build_sentinel2_vegetation_dataset()

    cards = {
        "crop_suitability": train_crop_suitability_engine(),
        "crop_yield": train_crop_yield_engine(),
        **train_agmarknet_market_models(),
        "wfp_india_monthly": train_wfp_india_monthly_model(),
        "tn_cotton_weekly": train_tn_cotton_weekly_model(),
        **train_all_era5_engines(),
        **train_sentinel2_models(),
        **get_pipeline_only_engine_cards(),
    }

    summary = {
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
        "quality_reports": [r.to_dict() for r in (rep_icr + rep_era5 + [rep_agm] + reps_recent + [rep_s2])],
        "models_count": len(cards),
        "approved_production": [k for k, v in cards.items() if v.get("promotion_status") in APPROVED_PROMOTION_STATUSES],
        "research_or_pipeline_only": [k for k, v in cards.items() if v.get("promotion_status") not in APPROVED_PROMOTION_STATUSES],
    }
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    (REGISTRY_DIR / "training_summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


if __name__ == "__main__":
    print(json.dumps(run_all(), indent=2))
