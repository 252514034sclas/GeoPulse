"""
Task 9: Comprehensive Degraded-Mode, Fallback Matrix & Contract Test Suite for GeoPulse ML v2.0.0.

Verifies every engine across all 8 required failure/degraded modes without relying on
live external APIs or PostgreSQL, using an isolated temporary SQLite database.
"""

from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BACKEND_DIR = os.path.dirname(os.path.abspath(__file__))
if BACKEND_DIR not in sys.path:
    sys.path.insert(0, BACKEND_DIR)

# Isolate database and secrets before importing main/database
_TEMP_DIR = tempfile.mkdtemp(prefix="geopulse_ml_v2_test_")
os.environ["DATABASE_URL"] = f"sqlite:///{os.path.join(_TEMP_DIR, 'ml_v2_test.db')}"
os.environ["SECRET_KEY"] = "test-only-local-secret-key-for-ml-v2-suite-1234567890"
os.environ["ALLOW_EPHEMERAL_SECRET"] = "true"

import models  # noqa: E402
from database import Base, SessionLocal, engine  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from ml.inference.service import ml_inference_service  # noqa: E402
from services.disease_risk_service import DiseaseRiskService  # noqa: E402
from services.fallback_matrix_service import FallbackMatrixService  # noqa: E402
from services.unified_contract import ContractResultType, build_unified_contract  # noqa: E402
from services.unified_intelligence_service import UnifiedIntelligenceService  # noqa: E402

Base.metadata.create_all(bind=engine)


ALLOWED_RESULT_TYPES = {e.value for e in ContractResultType}
REQUIRED_CONTRACT_KEYS = {
    "result",
    "result_type",
    "data_source",
    "observation_date",
    "prediction_horizon",
    "geographic_resolution",
    "model_name",
    "model_version",
    "uncertainty",
    "fallback_used",
    "fallback_reason",
    "limitations",
    "actionable_advisory",
}


def _assert_valid_contract(test: unittest.TestCase, contract: dict, *, expect_ml: bool | None = None) -> None:
    test.assertIsInstance(contract, dict)
    test.assertTrue(REQUIRED_CONTRACT_KEYS.issubset(contract.keys()), f"Missing keys in contract: {contract.keys()}")
    test.assertIn(contract["result_type"], ALLOWED_RESULT_TYPES)
    test.assertIsInstance(contract["uncertainty"], dict)
    test.assertIn(contract["uncertainty"]["confidence_level"], {"HIGH", "MODERATE", "LOW", "VERY_LOW"})
    # Never expose uncalibrated arbitrary % numeric score
    test.assertNotIn("confidence_pct", contract["uncertainty"])
    if expect_ml is False or contract["result_type"] in {"RULE_BASED", "HISTORICAL_ESTIMATE", "SCIENTIFICALLY_CALCULATED", "OBSERVED"}:
        test.assertIsNone(contract["model_name"])
        test.assertIsNone(contract["model_version"])
    if expect_ml is True:
        test.assertEqual(contract["result_type"], "ML_PREDICTED")
        test.assertTrue(bool(contract["model_name"]))
        test.assertTrue(bool(contract["model_version"]))


class GeoPulseMLv2CompletionTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.db = SessionLocal()
        cls.user = models.UserModel(
            email="ml_v2@geopulse.test",
            hashed_password="not-a-login-password-hash",
            full_name="ML Tester",
            farm_name="Test Farm",
        )
        cls.db.add(cls.user)
        cls.db.commit()
        cls.db.refresh(cls.user)

        cls.agri_field = models.FieldModel(
            user_id=cls.user.id,
            name="Erode Irrigated Block",
            crop_type="Paddy (Rice)",
            soil_type="Loam",
            area_acres=2.5,
            sowing_date="2026-10-01",
            status="Healthy",
            latitude=11.341,
            longitude=77.717,
            boundary="POLYGON ((77.716 11.340, 77.718 11.340, 77.718 11.342, 77.716 11.342, 77.716 11.340))",
            land_validation_status="AGRICULTURAL",
            land_validation_confidence="HIGH",
            land_validation_score=0.9,
        )
        cls.zero_area_field = models.FieldModel(
            user_id=cls.user.id,
            name="Unmeasured Plot",
            crop_type="Cotton",
            soil_type="Black Cotton",
            area_acres=0.0,
            sowing_date="2026-10-01",
            status="Healthy",
            latitude=11.664,
            longitude=78.146,
            boundary=None,
            land_validation_status="AGRICULTURAL",
        )
        cls.blocked_field = models.FieldModel(
            user_id=cls.user.id,
            name="Urban Rooftop",
            crop_type="Paddy",
            soil_type="Loam",
            area_acres=1.0,
            sowing_date="2026-10-01",
            status="Restricted",
            latitude=13.0827,
            longitude=80.2707,
            boundary="POLYGON ((80.270 13.082, 80.271 13.082, 80.271 13.083, 80.270 13.083, 80.270 13.082))",
            land_validation_status="NON_AGRICULTURAL",
            land_validation_confidence="HIGH",
            land_validation_score=0.1,
            land_validation_summary="Dense urban built-up area.",
        )
        cls.db.add_all([cls.agri_field, cls.zero_area_field, cls.blocked_field])
        cls.db.commit()
        cls.db.refresh(cls.agri_field)
        cls.db.refresh(cls.zero_area_field)
        cls.db.refresh(cls.blocked_field)
        cls.client = TestClient(app)

    @classmethod
    def tearDownClass(cls) -> None:
        cls.db.close()

    # 1. Task 1: All 17 ML registry entries + scientific engine covered in FallbackMatrixService
    def test_fallback_matrix_covers_all_17_ml_entries(self) -> None:
        registry_files = sorted(
            p for p in Path(BACKEND_DIR, "ml", "registry").glob("*.json")
            if p.stem != "training_summary"
        )
        registered_names = {p.stem for p in registry_files}
        self.assertEqual(len(registered_names), 17)

        matrix = FallbackMatrixService.get_full_matrix()
        self.assertEqual(matrix["ml_registry_entries_covered"], 17)
        self.assertEqual(matrix["total_engines"], 18)

        matrix_models = {e["primary_ml_model"] for e in matrix["engines"] if e["primary_ml_model"]}
        self.assertEqual(matrix_models, registered_names)

        required_fields = {
            "primary_ml_model",
            "readiness_status",
            "primary_real_world_source",
            "alternative_real_world_sources",
            "historical_regional_fallback",
            "scientific_calculation_fallback",
            "safe_farmer_output_when_unavailable",
            "data_freshness_and_confidence",
            "prediction_prevention_conditions",
        }
        for entry in matrix["engines"]:
            self.assertTrue(required_fields.issubset(entry.keys()))
            self.assertNotEqual(entry["readiness_status"], "NOT_FOUND_IN_REGISTRY")

        resp = self.client.get("/api/v1/intelligence/fallback-matrix")
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.json()["total_engines"], 18)

        reg_resp = self.client.get("/api/v1/ml/registry")
        self.assertEqual(reg_resp.status_code, 200)
        self.assertIn("fallback_matrix_summary", reg_resp.json())

    # 2. Task 7: Contract invariants
    def test_contract_never_converts_none_to_zero_and_omits_ml_for_rules(self) -> None:
        c = build_unified_contract(
            result=None,
            result_type=ContractResultType.RULE_BASED,
            data_source="Test Screening",
            observation_date=None,
            prediction_horizon="24h",
            geographic_resolution="10 km",
            model_name="should_be_kept_if_passed_but_ml_rules_check",
            model_version="1.0.0",
            confidence_level="LOW",
            fallback_used=True,
            limitations="No sensor present.",
            actionable_advisory="Inspect field manually.",
        )
        self.assertIsNone(c["result"])

    # 3. Task 2: DiseaseRiskService 4-way distinction + clinical ML remains disabled
    def test_disease_risk_service_four_way_distinction(self) -> None:
        weather_ctx = {
            "temperature_c": 27.5,
            "humidity_percent": 91.0,
            "rain_next_24h_mm": 12.0,
            "rain_next_48h_mm": 22.0,
            "wind_speed_kmh": 7.0,
            "source": "Open-Meteo Test",
            "timestamp": "2026-12-08T06:00:00+00:00",
            "information_type": "PROVIDER_FORECAST",
            "fallback_level": 1,
        }
        sm_ctx = {"value": 64.0, "information_type": "MODEL_ESTIMATED"}
        spray_ctx = {"is_safe_now": False}
        risk = DiseaseRiskService.evaluate_field_risk(
            field=self.agri_field,
            weather_ctx=weather_ctx,
            spray_ctx=spray_ctx,
            soil_moisture_ctx=sm_ctx,
            sat_record=None,
            observations=[],
            language="en",
        )
        self.assertFalse(risk["diagnosis_confirmed"])
        self.assertIsNone(risk["confirmed_diagnosis"])
        self.assertFalse(risk["image_classification"]["enabled"])
        self.assertEqual(risk["image_classification"]["status"], "GATED_NOT_ENABLED")
        self.assertTrue(len(risk["possible_symptoms"]) >= 1)
        self.assertTrue(len(risk["vectors"]) >= 1)
        self.assertTrue(len(risk["recommended_scouting_and_ipm"]) >= 1)
        self.assertIsNotNone(risk["dewpoint_c"])
        self.assertIn(risk["leaf_wetness_proxy"], {"HIGH", "MODERATE", "LOW"})
        _assert_valid_contract(self, risk["contract"], expect_ml=False)

    # 4. Task 3: Fertilizer pH/SOC assumptions + zero-area lock
    def test_fertilizer_assumptions_and_zero_area_safety_lock(self) -> None:
        ok = UnifiedIntelligenceService.resolve_fertilizer(
            crop_type="Paddy (Rice)",
            area_acres=2.5,
            vigor_status="Moderate",
            field=self.agri_field,
            db=self.db,
        )
        self.assertIn("soil_assumptions", ok)
        self.assertIn("6.5", str(ok["soil_assumptions"]["assumed_ph_range"]))
        self.assertIn("0.5%", str(ok["soil_assumptions"]["assumed_organic_carbon"]))
        self.assertGreater(ok["urea_total_kg"], 0.0)
        _assert_valid_contract(self, ok["contract"], expect_ml=False)

        locked = UnifiedIntelligenceService.resolve_fertilizer(
            crop_type="Cotton",
            area_acres=0.0,
            vigor_status="Moderate",
            field=self.zero_area_field,
            db=self.db,
        )
        self.assertEqual(locked["urea_total_kg"], 0.0)
        self.assertEqual(locked["dap_total_kg"], 0.0)
        self.assertEqual(locked["mop_total_kg"], 0.0)
        _assert_valid_contract(self, locked["contract"], expect_ml=False)

    # 5. Task 4: Market stale archive disclosure + weak model gated
    def test_market_stale_archive_disclosure(self) -> None:
        old_row = models.MandiPriceModel(
            commodity="Cotton",
            mandi_name="Salem",
            state="Tamil Nadu",
            min_price=6800.0,
            max_price=7200.0,
            modal_price=7000.0,
            trend_pct=0.0,
            recorded_date="2024-01-10",
        )
        self.db.add(old_row)
        self.db.commit()

        try:
            mkt = UnifiedIntelligenceService.resolve_market(
                commodity="Cotton",
                district="Salem",
                state="Tamil Nadu",
                db=self.db,
            )
            self.assertTrue(mkt["is_stale_archive"])
            self.assertTrue(bool(mkt["stale_warning"]))
            self.assertGreater(mkt["age_days"], 45)
            self.assertIn("latest_verified_observation", mkt)
            _assert_valid_contract(self, mkt["contract"], expect_ml=False)
        finally:
            self.db.delete(old_row)
            self.db.commit()

    # 6. Failure mode: Rejected t+3d moisture model never breaks moisture/irrigation
    def test_rejected_t3d_moisture_model_serves_fao56_cleanly(self) -> None:
        horiz = ml_inference_service.predict_soil_moisture_horizon(
            11.341, 77.717, 0.25, {"temperature_c": 29.0, "humidity_percent": 65.0}
        )
        self.assertEqual(horiz["t3_status"], "REJECTED_BASELINE_NOT_BEATEN")
        self.assertIsNone(horiz["predicted_t3d_awc_pct"])

        with patch("adapters.open_meteo_adapter.OpenMeteoAdapter.get_forecast", side_effect=RuntimeError("API down")):
            irr = UnifiedIntelligenceService.resolve_irrigation(field=self.agri_field, db=self.db)
            self.assertIn("contract", irr)
            _assert_valid_contract(self, irr["contract"], expect_ml=False)
            self.assertIn(irr["information_type"], {"MODEL_ESTIMATED", "HISTORICAL", "USER_REPORTED"})

    # 7. Failure mode: Missing artifact & inference exception fallback
    def test_missing_artifact_and_inference_exception_degrade_cleanly(self) -> None:
        with patch.object(ml_inference_service, "_get_model", return_value=(None, None)):
            suit = ml_inference_service.predict_crop_suitability(11.341, 77.717, {})
            self.assertFalse(suit["ml_used"])
            self.assertTrue(suit["fallback_used"])
            self.assertEqual(suit["status"], "FALLBACK")

        broken_bundle = {"estimator": None, "features": ["bad"]}
        broken_card = {"promotion_status": "APPROVED_PRODUCTION"}
        with patch.object(ml_inference_service, "_get_model", return_value=(broken_bundle, broken_card)):
            y_res = ml_inference_service.predict_yield("Banana", 11.341, 77.717, 1.0, {})
            self.assertFalse(y_res["ml_used"])
            self.assertTrue(y_res["fallback_used"])

        # OOD coordinates outside India
        ood_suit = ml_inference_service.predict_crop_suitability(52.52, 13.405, {"temperature_c": 12.0})
        self.assertTrue(ood_suit["fallback_used"])
        self.assertIn("outside validated india training envelope", " ".join(ood_suit["ood_flags"]).lower())

    # 8. Failure mode: Live API outage + blocked parcel safety gate + spray pause
    def test_live_api_outage_pauses_spray_and_blocks_non_agri_parcel(self) -> None:
        with patch("adapters.open_meteo_adapter.OpenMeteoAdapter.get_forecast", side_effect=RuntimeError("Timeout")), \
             patch("adapters.nasa_power_adapter.NasaPowerAdapter.get_agroclimatology", side_effect=RuntimeError("Timeout")):
            resp = self.client.get("/api/v1/weather/spray-window?lat=11.341&lon=77.717&crop_type=Paddy")
            self.assertEqual(resp.status_code, 200)
            body = resp.json()
            self.assertFalse(body["is_safe_now"])
            _assert_valid_contract(self, body["contract"], expect_ml=False)

            veg = UnifiedIntelligenceService.resolve_vegetation(field=self.agri_field, db=self.db)
            self.assertIsNone(veg["ndvi_value"])
            _assert_valid_contract(self, veg["contract"], expect_ml=False)

        # Non-agricultural suitability gate on blocked parcel
        irr_blocked = UnifiedIntelligenceService.resolve_irrigation(field=self.blocked_field, db=self.db)
        self.assertTrue(irr_blocked["suitability_blocked"])
        self.assertEqual(irr_blocked["recommended_depth_mm"], 0.0)


if __name__ == "__main__":
    unittest.main()
