"""Regression tests for GeoPulse Unified AI-First Zero Dead-End Intelligence."""

import os
import unittest
from datetime import datetime, timedelta
from unittest import mock
from time_utils import utc_now_naive

os.environ.setdefault(
    "SECRET_KEY",
    "geopulse-ci-test-only-random-signing-secret-2026",
)

from fastapi.testclient import TestClient

import models
from database import SessionLocal, engine
from main import app
from services.unified_intelligence_service import InformationType, UnifiedIntelligenceService


class TestUnifiedAiIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        models.Base.metadata.create_all(bind=engine)
        cls._client_ctx = TestClient(app)
        cls.client = cls._client_ctx.__enter__()

        ts = int(utc_now_naive().timestamp() * 1000)
        res_a = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"unified_ai_a_{ts}@geopulse.test",
                "password": "StrongPassword2026!",
                "full_name": "Farmer Unified A",
                "farm_name": "Cauvery Smart Farm",
                "preferred_language": "en",
            },
        )
        assert res_a.status_code in (200, 201), res_a.text
        cls.headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}

        res_b = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"unified_ai_b_{ts}@geopulse.test",
                "password": "StrongPassword2026!",
                "full_name": "Farmer Unified B",
                "farm_name": "Other Farm",
                "preferred_language": "en",
            },
        )
        assert res_b.status_code in (200, 201), res_b.text
        cls.headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

        with mock.patch(
            "services.land_validation_service.LandValidationService.validate_parcel",
            return_value={
                "status": "AGRICULTURAL",
                "is_agricultural_valid": True,
                "can_register": True,
                "confidence_level": "HIGH",
                "suitability_score": 0.92,
                "area_m2": 10000.0,
                "area_acres": 2.47,
                "centroid_lat": 10.8155,
                "centroid_lon": 79.1645,
                "building_count": 0,
                "minor_farm_structures_count": 0,
                "building_coverage_pct": 0.0,
                "built_up_pct": 0.0,
                "cropland_pct": 95.0,
                "vegetation_pct": 95.0,
                "water_pct": 0.0,
                "mean_ndvi": 0.68,
                "mean_ndbi": -0.32,
                "cloud_cover_pct": 5.0,
                "title": "Verified Agricultural Land",
                "farmer_message": "Verified agricultural farmland.",
                "farmer_message_ta": "விவசாய நிலம் உறுதிப்படுத்தப்பட்டது.",
                "recommended_action": "Continue saving this field.",
                "recommended_action_ta": "தொடரவும்.",
                "reasons": ["CI mock cropland confirmation"],
                "data_sources_used": ["Mock CI WorldCover"],
                "missing_or_unavailable_sources": [],
                "limitations": [],
                "validated_at": "2026-12-04T00:00:00+00:00",
                "retry_recommended": False,
            },
        ):
            f_res = cls.client.post(
                "/api/v1/fields/draw",
                params={
                    "name": "Thanjavur Paddy Parcel",
                    "crop_type": "Paddy (Rice)",
                    "boundary_wkt": "POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8165, 79.1635 10.8145))",
                    "sowing_date": (utc_now_naive() - timedelta(days=30)).strftime("%Y-%m-%d"),
                },
                headers=cls.headers_a,
            )
        assert f_res.status_code in (200, 201), f_res.text
        cls.field_id = f_res.json()["id"]

        # Seed a separate clean field with NO sowing date / observations for fallback hierarchy tests
        db = SessionLocal()
        try:
            bare_field = models.FieldModel(
                user_id=db.query(models.FieldModel).filter(models.FieldModel.id == cls.field_id).first().user_id,
                name="Rainfed Cotton Bare Parcel",
                crop_type="Cotton",
                soil_type="Sandy Loam",
                area_acres=3.0,
                sowing_date=None,
                latitude=11.0168,
                longitude=76.9558,
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="MODERATE",
            )
            db.add(bare_field)
            db.commit()
            db.refresh(bare_field)
            cls.bare_field_id = bare_field.id
        finally:
            db.close()

    @classmethod
    def tearDownClass(cls):
        cls._client_ctx.__exit__(None, None, None)

    def test_01_soil_moisture_full_fallback_hierarchy(self):
        db = SessionLocal()
        try:
            field = db.query(models.FieldModel).filter(models.FieldModel.id == self.bare_field_id).first()

            # Tier 5: All external weather/DB/satellite inputs offline -> Soil-Crop baseline (no dead end)
            with mock.patch("services.unified_intelligence_service.OpenMeteoAdapter.get_forecast", side_effect=RuntimeError("offline")):
                tier5 = UnifiedIntelligenceService.resolve_soil_moisture(field, db=db)
            self.assertEqual(tier5["fallback_level"], 5)
            self.assertEqual(tier5["information_type"], InformationType.MODEL_ESTIMATED.value)
            self.assertEqual(tier5["confidence_level"], "VERY_LOW")
            self.assertIn("sensor", tier5["farmer_message"].lower())
            self.assertIn("provisional", tier5["farmer_message"].lower())

            # Tier 4: Add Satellite NDMI (without weather) -> AI_INFERRED proxy with explicit caveat
            sat = models.SatelliteRecordModel(
                field_id=field.id,
                recorded_date="2026-12-01",
                ndvi_value=0.52,
                ndwi_value=0.18,
                health_status="Moderate",
                is_sample=False,
            )
            db.add(sat)
            db.commit()
            with mock.patch("services.unified_intelligence_service.OpenMeteoAdapter.get_forecast", side_effect=RuntimeError("offline")):
                tier4 = UnifiedIntelligenceService.resolve_soil_moisture(field, db=db)
            self.assertEqual(tier4["fallback_level"], 4)
            self.assertEqual(tier4["information_type"], InformationType.AI_INFERRED.value)
            self.assertTrue(any("not direct root-zone" in c.lower() or "not direct root-zone" in a.lower() for a in tier4["assumptions"] for c in [a]))

            # Tier 3: Open-Meteo water balance available
            tier3 = UnifiedIntelligenceService.resolve_soil_moisture(
                field,
                db=db,
                weather_forecast={"soil_moisture_rootzone": 0.24, "observed_at": "2026-12-04T06:00:00Z", "is_cached": False},
            )
            self.assertEqual(tier3["fallback_level"], 3)
            self.assertEqual(tier3["information_type"], InformationType.MODEL_ESTIMATED.value)

            # Tier 2: Farmer observation overrides weather balance
            user_obs = models.FarmerObservationModel(
                user_id=field.user_id,
                field_id=field.id,
                observation_type="soil_moisture",
                observed_value=31.0,
                unit="%",
                information_type="USER_REPORTED",
            )
            db.add(user_obs)
            db.commit()
            tier2 = UnifiedIntelligenceService.resolve_soil_moisture(field, db=db)
            self.assertEqual(tier2["fallback_level"], 2)
            self.assertEqual(tier2["information_type"], InformationType.USER_REPORTED.value)
            self.assertEqual(tier2["value"], 31.0)

            # Tier 1: Direct sensor reading overrides manual observation
            sensor_obs = models.FarmerObservationModel(
                user_id=field.user_id,
                field_id=field.id,
                observation_type="soil_sensor",
                observed_value=44.5,
                unit="%",
                information_type="MEASURED",
            )
            db.add(sensor_obs)
            db.commit()
            tier1 = UnifiedIntelligenceService.resolve_soil_moisture(field, db=db)
            self.assertEqual(tier1["fallback_level"], 1)
            self.assertEqual(tier1["information_type"], InformationType.MEASURED.value)
            self.assertEqual(tier1["confidence_level"], "HIGH")
        finally:
            db.close()

    def test_02_weather_outage_zero_dead_end_with_honest_classification(self):
        with mock.patch("services.unified_intelligence_service.OpenMeteoAdapter.get_forecast", side_effect=RuntimeError("offline")), \
             mock.patch("services.unified_intelligence_service.NasaPowerAdapter.get_agroclimatology", return_value={"status": "CALIBRATED_FALLBACK", "solar_radiation_mj_m2": 19.4}):
            res = self.client.get(f"/api/v1/weather/current?field_id={self.bare_field_id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertFalse(body["is_live"])
        self.assertIn(body["information_type"], ("HISTORICAL", "USER_REPORTED", "MODEL_ESTIMATED"))
        self.assertIn(body["confidence"], ("LOW", "VERY_LOW", "MODERATE"))
        self.assertIsNotNone(body["farmer_message"])

    def test_03_fertilizer_safe_provisional_guard_and_soil_test_calibration(self):
        # Missing area must NOT output unsafe chemical broadcast kg
        res_unsafe = self.client.post(
            "/api/v1/fertilizer/calculate",
            json={"crop_type": "Paddy", "area_acres": 0.0},
            headers=self.headers_a,
        )
        self.assertEqual(res_unsafe.status_code, 200)
        unsafe_body = res_unsafe.json()
        self.assertEqual(unsafe_body["urea_total_kg"], 0.0)
        self.assertTrue(unsafe_body["recommendation"]["provisional"])
        self.assertIsNone(unsafe_body["recommendation"]["estimated_quantity"])
        self.assertGreater(len(unsafe_body["minimum_info_needed"]), 0)

        # Lab soil test lowers excess nitrogen cleanly
        res_std = self.client.post(
            "/api/v1/fertilizer/calculate",
            json={"crop_type": "Paddy", "area_acres": 2.0, "vigor_status": "Moderate"},
            headers=self.headers_a,
        )
        res_lab = self.client.post(
            "/api/v1/fertilizer/calculate",
            json={
                "crop_type": "Paddy",
                "area_acres": 2.0,
                "vigor_status": "Moderate",
                "soil_test_n_kg_ha": 520.0,
                "soil_test_p_kg_ha": 28.0,
                "soil_test_k_kg_ha": 310.0,
            },
            headers=self.headers_a,
        )
        self.assertEqual(res_lab.status_code, 200)
        self.assertEqual(res_lab.json()["information_type"], InformationType.MEASURED.value)
        self.assertLess(res_lab.json()["urea_total_kg"], res_std.json()["urea_total_kg"])

    def test_04_market_and_yield_fallbacks_never_claim_measured_live(self):
        with mock.patch("adapters.agmarknet_adapter.AgmarknetAdapter.get_mandi_prices", return_value=[]):
            mkt = self.client.get("/api/v1/intelligence/market-guidance?commodity=Paddy", headers=self.headers_a)
        self.assertEqual(mkt.status_code, 200)
        m_body = mkt.json()
        self.assertNotEqual(m_body["information_type"], InformationType.MEASURED.value)
        self.assertIn("unavailable", m_body["farmer_message"].lower())

        y_res = self.client.get(f"/api/v1/intelligence/yield-estimate/{self.field_id}", headers=self.headers_a)
        self.assertEqual(y_res.status_code, 200)
        y_body = y_res.json()
        self.assertIn(y_body["information_type"], (InformationType.MODEL_ESTIMATED.value, InformationType.HISTORICAL.value))
        self.assertIsNotNone(y_body["display_value"])

    def test_05_observation_submission_cascades_to_agronomist_and_enforces_idor(self):
        # Anti-IDOR check
        idor = self.client.post(
            f"/api/v1/fields/{self.field_id}/observations",
            json={"field_id": self.field_id, "observation_type": "soil_moisture", "observed_value": 25.0, "unit": "%"},
            headers=self.headers_b,
        )
        self.assertEqual(idor.status_code, 403)

        # Farmer A logs dry soil observation
        obs = self.client.post(
            f"/api/v1/fields/{self.field_id}/observations",
            json={
                "field_id": self.field_id,
                "observation_type": "soil_moisture",
                "observed_value": 24.0,
                "observed_text": "Topsoil cracked and dry before tillering",
                "unit": "%",
            },
            headers=self.headers_a,
        )
        self.assertEqual(obs.status_code, 200)
        self.assertEqual(obs.json()["information_type"], InformationType.USER_REPORTED.value)

        # Verify Soil Moisture endpoint immediately reflects Farmer A's observation cleanly
        sm = self.client.get(f"/api/v1/satellite/moisture/{self.field_id}", headers=self.headers_a)
        self.assertEqual(sm.status_code, 200)
        self.assertEqual(sm.json()["information_type"], InformationType.USER_REPORTED.value)
        self.assertEqual(sm.json()["moisture_percentage"], 24.0)

        # Verify centralized Agronomist AI returns complete 8-field recommendation structure
        ask = self.client.post(
            "/api/v1/intelligence/agronomist-ask",
            json={"field_id": self.field_id, "question": "Should I irrigate today?", "language": "en"},
            headers=self.headers_a,
        )
        self.assertEqual(ask.status_code, 200)
        ai_adv = ask.json()["ai_advisory"]
        rec = ai_adv["primary_recommendation"]
        for key in (
            "action",
            "reason",
            "timing",
            "expected_benefit",
            "risks_and_conditions",
            "confidence_level",
            "sources_used",
            "assumptions",
        ):
            self.assertIn(key, rec)
        # Cascading check: USER_REPORTED soil moisture cannot falsely report HIGH sensor confidence
        self.assertIn(rec["confidence_level"], ("MODERATE", "LOW", "VERY_LOW"))

    def test_paddy_irrigation_late_stage_drain_and_crop_knowledge_safety(self):
        """Paddy maturity recommends draining before harvest; Cotton/Groundnut match cleanly without Carbofuran."""
        from services.agri_knowledge_service import AgriculturalKnowledgeService

        db = SessionLocal()
        try:
            owner_id = db.query(models.FieldModel).filter(models.FieldModel.id == self.field_id).first().user_id
            paddy_field = models.FieldModel(
                user_id=owner_id,
                name="Delta Maturity Paddy",
                crop_type="Paddy (Rice)",
                area_acres=2.0,
                soil_type="Clay Loam",
                sowing_date="2026-07-01",
                latitude=10.78,
                longitude=79.13,
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="HIGH",
            )
            db.add(paddy_field)
            db.commit()
            db.refresh(paddy_field)
            irrig = UnifiedIntelligenceService.resolve_irrigation(
                paddy_field, growth_stage="late_maturity", db=db
            )
            self.assertTrue(irrig["is_paddy_crop"])
            self.assertFalse(irrig["water_needed_now"])
            self.assertEqual(irrig["total_water_volume_litres"], 0)
            self.assertIn("drain", irrig["recommended_timing"].lower())
        finally:
            db.close()

        # Knowledge service must support Cotton, Groundnut, Sugarcane and never recommend Carbofuran 3G
        for crop_q, expected in (("Cotton", "Cotton"), ("Groundnut", "Groundnut"), ("Sugarcane", "Sugarcane")):
            adv = AgriculturalKnowledgeService.get_crop_advisory(crop_q)
            self.assertTrue(adv["is_exact_crop_match"])
            self.assertIn(expected, adv["crop"])
            self.assertTrue(len(adv.get("variety_profiles", [])) > 0)

        corn_adv = AgriculturalKnowledgeService.get_crop_advisory("Corn")
        for pest in corn_adv["pest_and_disease_ipm"]:
            self.assertNotIn("Carbofuran", pest["ipm_management"])
            self.assertIn("field_scouting", pest)
            self.assertIn("non_chemical_ipm", pest)

        tomato_adv = AgriculturalKnowledgeService.get_crop_advisory("Tomato")
        self.assertFalse(tomato_adv["is_exact_crop_match"])

        # Millets & Pulses exact match coverage + zero banned pesticides (Issue #7)
        for query, expected_fragment in (
            ("Pearl Millet", "Pearl Millet"),
            ("Cumbu", "Pearl Millet"),
            ("Sorghum", "Sorghum"),
            ("Black Gram", "Black Gram"),
            ("Green Gram", "Green Gram"),
        ):
            adv = AgriculturalKnowledgeService.get_crop_advisory(query)
            self.assertTrue(adv["is_exact_crop_match"], f"{query} must match KNOWLEDGE_BASE")
            self.assertIn(expected_fragment, adv["crop"])
            self.assertTrue(len(adv.get("variety_profiles", [])) > 0)
            for pest in adv["pest_and_disease_ipm"]:
                for field_name in ("damage_symptoms", "field_scouting", "non_chemical_ipm", "chemical_precaution_only"):
                    self.assertTrue(bool(pest.get(field_name)), f"{query} missing {field_name}")
                    self.assertNotIn("Carbofuran", pest[field_name])


if __name__ == "__main__":
    unittest.main()
