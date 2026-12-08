"""
Comprehensive isolated unit & integration tests for GeoPulse's Real-Data ML Subsystem:
- Validation & leakage prevention
- Model Card registry & .joblib loading
- Inference, OOD flagging, missing/unsupported input fallback
- Scientific & agronomic safety constraints (FAO-56, Stull/wind spray block, yield caps)
- FastAPI endpoint contracts, strict JWT auth, and anti-IDOR isolation
"""
from __future__ import annotations

import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BACKEND_DIR))

_TMP_DB = os.path.join(tempfile.gettempdir(), "geopulse_ml_suite_test.db").replace("\\", "/")
os.environ["DATABASE_URL"] = f"sqlite:///{_TMP_DB}"
os.environ.setdefault("SECRET_KEY", "test_secret_key_for_geopulse_ml_unit_suite_2026_verified")

import numpy as np
import pandas as pd
from fastapi.testclient import TestClient

import main as api_main
import models
import database
from ml.config import PHYSICAL_BOUNDS
from ml.inference.service import MLInferenceService, ml_inference_service
from ml.preprocessing.validators import (
    assert_chronological_no_leakage,
    assert_group_no_leakage,
    clean_era5_daily,
)
from ml.registry.manager import list_all_model_cards
from services.auth_service import create_access_token, hash_password


class TestMLValidationAndInference(unittest.TestCase):
    def test_01_data_validator_rejects_impossible_and_duplicate_rows(self):
        df = pd.DataFrame([
            {
                "time": "2025-05-01", "hub_id": "tn_thanjavur", "latitude": 10.785, "longitude": 79.1345,
                "temperature_2m_mean": 30.0, "temperature_2m_max": 35.0, "temperature_2m_min": 25.0,
                "relative_humidity_2m_mean": 68.0, "precipitation_sum": 4.0, "et0_fao_evapotranspiration": 5.0,
                "soil_moisture_0_to_7cm_mean": 0.25, "soil_moisture_7_to_28cm_mean": 0.28,
                "vapour_pressure_deficit_max": 1.6, "wind_speed_10m_max": 12.0, "wind_gusts_10m_max": 18.0,
                "shortwave_radiation_sum": 20.0,
            },
            # Duplicate of valid row
            {
                "time": "2025-05-01", "hub_id": "tn_thanjavur", "latitude": 10.785, "longitude": 79.1345,
                "temperature_2m_mean": 30.0, "temperature_2m_max": 35.0, "temperature_2m_min": 25.0,
                "relative_humidity_2m_mean": 68.0, "precipitation_sum": 4.0, "et0_fao_evapotranspiration": 5.0,
                "soil_moisture_0_to_7cm_mean": 0.25, "soil_moisture_7_to_28cm_mean": 0.28,
                "vapour_pressure_deficit_max": 1.6, "wind_speed_10m_max": 12.0, "wind_gusts_10m_max": 18.0,
                "shortwave_radiation_sum": 20.0,
            },
            # Physically impossible negative rain & extreme humidity
            {
                "time": "2025-05-02", "hub_id": "tn_thanjavur", "latitude": 10.785, "longitude": 79.1345,
                "temperature_2m_mean": 30.0, "temperature_2m_max": 35.0, "temperature_2m_min": 25.0,
                "relative_humidity_2m_mean": 135.0, "precipitation_sum": -5.0, "et0_fao_evapotranspiration": 5.0,
                "soil_moisture_0_to_7cm_mean": 0.25, "soil_moisture_7_to_28cm_mean": 0.28,
                "vapour_pressure_deficit_max": 1.6, "wind_speed_10m_max": 12.0, "wind_gusts_10m_max": 18.0,
                "shortwave_radiation_sum": 20.0,
            },
        ])
        cleaned, rep = clean_era5_daily(df)
        self.assertEqual(len(cleaned), 1)
        self.assertEqual(rep.rejected_duplicates, 1)
        self.assertEqual(rep.rejected_physical_bounds, 1)

    def test_02_leakage_guards_raise_on_overlap(self):
        with self.assertRaises(AssertionError):
            assert_chronological_no_leakage(
                pd.Series(["2024-01-01", "2025-02-01"]),
                pd.Series(["2025-01-15"]),
                pd.Series(["2026-01-01"]),
                "test_temporal",
            )
        with self.assertRaises(AssertionError):
            assert_group_no_leakage(
                pd.Series(["DistA", "DistB"]),
                pd.Series(["DistB", "DistC"]),
                "test_group",
            )

    def test_03_registry_cards_and_prototype_gating(self):
        cards = {c["model_name"]: c for c in list_all_model_cards()}
        self.assertIn("crop_suitability_classifier", cards)
        self.assertIn("crop_yield_regressor", cards)
        self.assertIn("mandi_price_7d_regressor", cards)
        self.assertIn("soil_moisture_root_t1_regressor", cards)
        self.assertIn("wfp_india_monthly_price_regressor", cards)
        self.assertIn("tn_cotton_weekly_price_regressor", cards)
        self.assertIn("disease_pest_intelligence", cards)
        self.assertEqual(cards["disease_pest_intelligence"]["promotion_status"], "DATA_PIPELINE_VALIDATED_DIAGNOSIS_DISABLED")
        self.assertEqual(cards["fertilizer_response_model"]["promotion_status"], "SCIENTIFIC_ENGINE_PRESERVED")
        self.assertEqual(cards["sentinel2_next_ndvi_regressor"]["promotion_status"], "RESEARCH_PROTOTYPE")
        self.assertEqual(cards["sentinel2_vegetation_anomaly_detector"]["promotion_status"], "RESEARCH_PROTOTYPE_UNSUPERVISED")
        self.assertEqual(cards["mandi_price_7d_regressor"]["promotion_status"], "HISTORICAL_BASELINE_2017_ONLY")
        self.assertEqual(cards["crop_suitability_classifier"]["promotion_status"], "APPROVED_PRODUCTION_REGIONAL_ENVELOPE")
        self.assertEqual(cards["crop_yield_regressor"]["promotion_status"], "APPROVED_PRODUCTION_DISTRICT_BENCHMARK")
        self.assertEqual(cards["soil_moisture_root_t1_regressor"]["promotion_status"], "APPROVED_PRODUCTION_REANALYSIS")
        self.assertEqual(cards["soil_moisture_root_t3_regressor"]["promotion_status"], "REJECTED_BASELINE_NOT_BEATEN")

    def test_04_crop_suitability_and_ood_guard(self):
        svc = MLInferenceService()
        tn_res = svc.predict_crop_suitability(10.785, 79.1345, soil_type="Clay Loam")
        self.assertTrue(tn_res["ml_used"])
        self.assertFalse(tn_res["fallback_used"])
        self.assertGreater(len(tn_res["ranked_crops"]), 0)
        self.assertGreater(len(tn_res["top_feature_drivers"]), 0)

        # Outside India coordinates must trigger OOD warning & fallback_used=True
        paris_res = svc.predict_crop_suitability(48.8566, 2.3522)
        self.assertTrue(paris_res["fallback_used"])
        self.assertTrue(any("outside" in f.lower() for f in paris_res["ood_flags"]))

    def test_05_yield_prediction_physical_bounds_and_unsupported_crop_fallback(self):
        svc = MLInferenceService()
        y_rice = svc.predict_yield("Paddy (Rice)", 10.785, 79.1345, area_ha=2.0, ndvi_value=0.72)
        self.assertTrue(y_rice["ml_used"])
        self.assertFalse(y_rice["fallback_used"])
        self.assertFalse(y_rice["is_parcel_measured"])
        self.assertEqual(y_rice["prediction_scope"], "DISTRICT_SCALE_BENCHMARK")
        self.assertLessEqual(y_rice["per_ha_high"], PHYSICAL_BOUNDS["yield_t_ha_max"]["rice"])
        self.assertGreater(y_rice["per_ha_expected"], 0.1)
        self.assertLessEqual(y_rice["per_ha_low"], y_rice["per_ha_expected"])

        y_unsup = svc.predict_yield("Cardamom", 10.785, 79.1345, area_ha=1.0)
        self.assertFalse(y_unsup["ml_used"])
        self.assertTrue(y_unsup["fallback_used"])

    def test_06_soil_moisture_weather_risk_market_and_anomaly_inference(self):
        svc = MLInferenceService()
        wx = {"temperature_c": 31.5, "humidity_percent": 65.0, "precipitation_mm": 0.0, "wind_speed_kmh": 9.0, "et0_mm": 4.8}
        sm = svc.predict_soil_moisture_horizon(10.785, 79.1345, 0.28, wx, soil_type="Loam")
        self.assertTrue(sm["ml_used"])
        self.assertFalse(sm["is_in_situ_sensor"])
        self.assertEqual(sm["information_type"], "REANALYSIS_MODEL_ESTIMATED")
        self.assertIsNone(sm["predicted_t3d_awc_pct"])
        self.assertGreaterEqual(sm["predicted_t1d_rootzone_m3_m3"], 0.04)
        self.assertLessEqual(sm["predicted_t1d_rootzone_m3_m3"], 0.55)

        risks = svc.predict_agro_weather_risks(10.785, 79.1345, wx)
        self.assertTrue(risks["ml_used"])
        self.assertIn("heat_stress_48h_risk", risks["predictions"])
        self.assertIn("dry_spell_7d_risk", risks["predictions"])
        self.assertIn("sowing_14d_moisture_adequacy", risks["predictions"])
        self.assertGreaterEqual(len(risks["downgraded_to_deterministic_nwp"]), 2)

        # Downgraded 2012-2017 market model and unsupervised anomaly detector must cleanly report fallback_used=True
        mkt = svc.predict_market_7d("Paddy", "Tamil Nadu", modal_price_t0=2400.0, trend_pct=2.0)
        self.assertFalse(mkt["ml_used"])
        self.assertTrue(mkt["fallback_used"])
        self.assertEqual(mkt["model_status"], "HISTORICAL_BASELINE_2017_ONLY")

        anom = svc.score_satellite_anomaly(0.72, 0.35, wx)
        self.assertFalse(anom["ml_used"])
        self.assertTrue(anom["fallback_used"])
        self.assertEqual(anom["model_status"], "RESEARCH_PROTOTYPE_UNSUPERVISED")


class TestMLAPIIntegrationAndSafetyConstraints(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        models.Base.metadata.create_all(bind=database.engine)
        cls.client = TestClient(api_main.app)
        db = database.SessionLocal()
        try:
            cls.user_a = models.UserModel(
                email="ml_farmer_a@geopulse.test",
                full_name="ML Farmer A",
                hashed_password=hash_password("SecurePass123!"),
                token_version=1,
            )
            cls.user_b = models.UserModel(
                email="ml_farmer_b@geopulse.test",
                full_name="ML Farmer B",
                hashed_password=hash_password("SecurePass123!"),
                token_version=1,
            )
            db.add_all([cls.user_a, cls.user_b])
            db.commit()
            db.refresh(cls.user_a)
            db.refresh(cls.user_b)

            cls.field_a = models.FieldModel(
                user_id=cls.user_a.id,
                name="Cauvery Test Paddy",
                crop_type="Paddy (Rice)",
                area_acres=4.0,
                soil_type="Clay Loam",
                latitude=10.785,
                longitude=79.1345,
                sowing_date="2026-10-01",
                boundary="POLYGON ((79.1310 10.7820, 79.1380 10.7820, 79.1380 10.7880, 79.1310 10.7880, 79.1310 10.7820))",
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="HIGH",
                land_validation_score=0.9,
            )
            db.add(cls.field_a)
            db.commit()
            db.refresh(cls.field_a)

            cls.token_a = create_access_token({"sub": cls.user_a.email, "id": cls.user_a.id, "tv": 1})
            cls.token_b = create_access_token({"sub": cls.user_b.email, "id": cls.user_b.id, "tv": 1})
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        database.engine.dispose()
        if os.path.exists(_TMP_DB):
            try:
                os.remove(_TMP_DB)
            except OSError:
                pass

    def test_01_ml_registry_endpoint(self):
        resp = self.client.get("/api/v1/ml/registry")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["approved_production_count"], 6)
        self.assertGreaterEqual(data["total_registered_entries"], 17)

    def test_02_crop_recommendation_and_weather_risks_auth_and_anti_idor(self):
        # Unauthenticated blocked
        r_unauth = self.client.get("/api/v1/intelligence/crop-recommendation", params={"field_id": self.field_a.id})
        self.assertEqual(r_unauth.status_code, 401)

        # Farmer B blocked from accessing Farmer A field (anti-IDOR)
        r_idor = self.client.get(
            "/api/v1/intelligence/crop-recommendation",
            params={"field_id": self.field_a.id},
            headers={"Authorization": f"Bearer {self.token_b}"},
        )
        self.assertEqual(r_idor.status_code, 403)

        # Farmer A authorized
        r_ok = self.client.get(
            "/api/v1/intelligence/crop-recommendation",
            params={"field_id": self.field_a.id},
            headers={"Authorization": f"Bearer {self.token_a}"},
        )
        self.assertEqual(r_ok.status_code, 200)
        body = r_ok.json()
        self.assertTrue(body["ml_used"])
        self.assertIn("ranked_crops", body)

        r_wx = self.client.get(
            "/api/v1/intelligence/weather-risks",
            params={"field_id": self.field_a.id},
            headers={"Authorization": f"Bearer {self.token_a}"},
        )
        self.assertEqual(r_wx.status_code, 200)
        self.assertTrue(r_wx.json()["ml_used"])

    def test_03_scientific_spray_safety_never_overridden_by_ml(self):
        # Force high wind (28 km/h) in weather resolution -> deterministic spray safety must block spraying
        high_wind_wx = {
            "variable": "weather",
            "value": 30.0,
            "display_value": "30 C",
            "unit": "C",
            "information_type": "MODEL_ESTIMATED",
            "source": "Test Weather",
            "timestamp": "2026-12-08T00:00:00Z",
            "confidence_level": "MODERATE",
            "confidence_score": 0.7,
            "fallback_level": 1,
            "assumptions": [],
            "farmer_message": "High wind",
            "minimum_info_needed": [],
            "temperature_c": 30.0,
            "humidity_percent": 60.0,
            "wind_speed_kmh": 28.0,
            "wind_gusts_kmh": 34.0,
            "precipitation_mm": 0.0,
            "precipitation_probability_pct": 10.0,
            "soil_moisture_rootzone": 0.28,
            "et0_mm": 5.0,
        }
        with patch("services.unified_intelligence_service.UnifiedIntelligenceService.resolve_weather", return_value=high_wind_wx):
            resp = self.client.get(
                f"/api/v1/intelligence/unified/{self.field_a.id}",
                headers={"Authorization": f"Bearer {self.token_a}"},
            )
            self.assertEqual(resp.status_code, 200)
            data = resp.json()
            self.assertFalse(data["spraying_detail"]["is_safe_now"])
            self.assertIn("Postpone", data["recommendations"]["spraying"]["action"])
            self.assertIn("ml_intelligence", data)
            self.assertTrue(data["variables"]["yield_outlook"]["ml_prediction"]["ml_used"])


if __name__ == "__main__":
    unittest.main()
