"""
Reusable MLOps data-collection & retraining readiness pipelines for GeoPulse field observations
stored in PostgreSQL/SQLite (FarmerObservationModel, SatelliteRecordModel, FieldModel).

Explicitly handles engines whose verified ground-truth labels do not yet exist in production:
- Plant Disease Diagnosis & Outbreak Classification (awaiting labeled field photos/diagnoses)
- NPK Fertilizer Crop-Response Modeling (awaiting paired soil_test_npk + harvest yield trials)
- Parcel-Scale Yield Fine-Tuning (awaiting verified farmer yield_record weights)
"""
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Dict

from ml.config import REGISTRY_DIR


def get_pipeline_only_engine_cards() -> Dict[str, Dict[str, Any]]:
    """
    Documented registry records for engines that intentionally remain scientific/rule-based
    with verified PostgreSQL data-ingestion pipelines rather than training on fabricated labels.
    """
    now = datetime.now(timezone.utc).isoformat()
    cards = {
        "disease_pest_intelligence": {
            "model_name": "disease_pest_intelligence",
            "engine": "disease_and_pest",
            "version": "1.0.0-pipeline",
            "algorithm": "DataPipelineValidated (PlantVillage CC0 112 verified images; Clinical Field Diagnosis DISABLED)",
            "promotion_status": "DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED",
            "training_dataset": "PlantVillage-Color CC0-1.0 (112 SHA-256 deduplicated images across 7 Corn/Tomato classes); 0 Indian field photos in GeoPulse DB",
            "dataset_license": "CC0 1.0 Universal (Public Domain)",
            "training_period": "Pending Indian paddy/cotton/groundnut smartphone field photo validation",
            "target_variable": "Confirmed crop disease/pest diagnosis class",
            "geographic_applicability": "N/A (clinical ML disabled)",
            "crop_applicability": "Pipeline verified on Corn & Tomato benchmarks; Indian staple field validation pending",
            "intended_use": "Harvest verified pest_sighting / pest_disease logs and image batches via ingest_disease.py",
            "prohibited_use": "NEVER fabricate disease labels or enable unvalidated clinical disease diagnosis in production",
            "known_limitations": [
                "PlantVillage images use controlled studio leaf backgrounds and exclude Indian paddy/cotton field lighting.",
                "Environmental risk warnings (temperature/RH/rain wetness) are explicitly separated from visual disease diagnosis."
            ],
            "saved_at_utc": now,
        },
        "fertilizer_response_model": {
            "model_name": "fertilizer_response_model",
            "engine": "fertilizer_and_nutrient",
            "version": "1.0.0-pipeline",
            "algorithm": "ICAR / TNAU STCR Scientific Dosage Engine + Zenodo 5026751 Trial Pipeline",
            "promotion_status": "SCIENTIFIC_ENGINE_PRESERVED",
            "training_dataset": "Zenodo 5026751 Rice N-Rate Trial Pipeline (224 validated plots, 10 site-years, CC0-1.0); 0 Indian ICAR STCR DB rows",
            "dataset_license": "CC0 1.0 / ICAR / TNAU Public Extension Guidelines",
            "training_period": "Pending paired Indian Soil Health Card + harvest yield trials",
            "target_variable": "Incremental kg yield per kg N/P/K applied",
            "geographic_applicability": "Tamil Nadu & India ICAR/TNAU extension norms",
            "crop_applicability": ["Corn", "Paddy", "Wheat", "Soybean", "Groundnut", "Cotton", "Sugarcane", "Banana"],
            "intended_use": "Retain deterministic ICAR/TNAU N-P-K and STCR multiplier formulas + ingest_fertilizer_trials.py trial schema",
            "prohibited_use": "NEVER train ML on FertilizerCalculator formula outputs or override basal/split agronomic safety caps",
            "known_limitations": [
                "Validated open trial dataset originates from US rice N-rate trials (10 site-years); 0 paired Tamil Nadu STCR field rows exist yet.",
                "ISRIC SoilGrids REST API timed out at 20s during ingestion; requires live farmer Soil Health Card NPK inputs."
            ],
            "saved_at_utc": now,
        },
    }
    REGISTRY_DIR.mkdir(parents=True, exist_ok=True)
    import json
    for name, card in cards.items():
        (REGISTRY_DIR / f"{name}.json").write_text(json.dumps(card, indent=2), encoding="utf-8")
    return cards


def inspect_db_ml_retraining_readiness(db_session: Any) -> Dict[str, Any]:
    """Inspect real GeoPulse DB rows to report whether parcel-level fine-tuning thresholds are met."""
    import models

    yield_cnt = db_session.query(models.FarmerObservationModel).filter(
        models.FarmerObservationModel.observation_type == "yield_record"
    ).count()
    soil_cnt = db_session.query(models.FarmerObservationModel).filter(
        models.FarmerObservationModel.observation_type.in_(["soil_sensor", "soil_moisture", "soil_test_npk"])
    ).count()
    pest_cnt = db_session.query(models.FarmerObservationModel).filter(
        models.FarmerObservationModel.observation_type.in_(["pest_disease", "pest_sighting"])
    ).count()
    sat_cnt = db_session.query(models.SatelliteRecordModel).filter(
        models.SatelliteRecordModel.is_sample == False
    ).count()
    return {
        "field_harvest_yield_records": yield_cnt,
        "soil_sensor_and_npk_records": soil_cnt,
        "pest_and_disease_observations": pest_cnt,
        "verified_satellite_records": sat_cnt,
        "ready_for_parcel_yield_finetuning": yield_cnt >= 100,
        "ready_for_pest_classifier": pest_cnt >= 200,
        "ready_for_fertilizer_response_ml": (soil_cnt >= 100 and yield_cnt >= 100),
    }
