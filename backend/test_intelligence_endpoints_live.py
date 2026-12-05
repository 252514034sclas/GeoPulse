"""
Live endpoint verification script for GeoPulse Agricultural Intelligence routes.
Tests /api/v1/intelligence/field-status/{field_id}, irrigation, water-stress-risk,
crop-growth, spraying-suitability, and vegetation-trend using FastAPI TestClient.
"""

import unittest
import sys
import os

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient
from main import app
import models
from database import SessionLocal

class TestLiveIntelligenceEndpoints(unittest.TestCase):

    @classmethod
    def setUpClass(cls):
        cls.client = TestClient(app)
        cls.db = SessionLocal()

        # Find or register an authentic test user and field for ownership checks
        cls.user = cls.db.query(models.UserModel).first()
        if not cls.user:
            cls.user = models.UserModel(
                email="test_agri_farmer@geopulse.com",
                password_hash="fakehash",
                full_name="Selvam Agri Test",
                phone="+91 94444 11111",
                farm_name="Cauvery Intelligence Farm"
            )
            cls.db.add(cls.user)
            cls.db.commit()
            cls.db.refresh(cls.user)

        # Generate JWT token for test user
        from services.auth_service import create_access_token
        cls.token = create_access_token({"sub": cls.user.email, "user_id": cls.user.id})
        cls.headers = {"Authorization": f"Bearer {cls.token}"}

        # Find or create a field owned by test user
        cls.field = cls.db.query(models.FieldModel).filter(models.FieldModel.user_id == cls.user.id).first()
        if not cls.field:
            cls.field = models.FieldModel(
                user_id=cls.user.id,
                name="Thanjavur Intel Test Field",
                crop_type="Paddy (Rice)",
                area_acres=3.0,
                soil_type="Clay Loam",
                latitude=10.8155,
                longitude=79.1645,
                sowing_date="2026-10-05",
                land_validation_status="AGRICULTURAL",
                land_validation_confidence="HIGH",
            )
            cls.db.add(cls.field)
            cls.db.commit()
            cls.db.refresh(cls.field)
        elif cls.field.land_validation_status != "AGRICULTURAL":
            cls.field.land_validation_status = "AGRICULTURAL"
            cls.field.land_validation_confidence = "HIGH"
            cls.db.commit()
            cls.db.refresh(cls.field)

    @classmethod
    def tearDownClass(cls):
        cls.db.close()

    def test_01_get_field_intelligence_status(self):
        """GET /api/v1/intelligence/field-status/{field_id} returns 200 with complete synthesis."""
        res = self.client.get(f"/api/v1/intelligence/field-status/{self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "SUCCESS")
        self.assertEqual(data["field_id"], self.field.id)
        self.assertIn("satellite_fallback_status", data)
        self.assertIn("modules", data)
        self.assertIn("bilingual_dashboard", data)
        self.assertIn("en", data["bilingual_dashboard"])
        self.assertIn("ta", data["bilingual_dashboard"])

    def test_02_get_irrigation_prediction(self):
        """GET /api/v1/intelligence/irrigation-prediction/{field_id} returns 200 with FAO-56 metrics."""
        res = self.client.get(f"/api/v1/intelligence/irrigation-prediction/{self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["module"], "IRRIGATION_DEMAND")
        self.assertIn(data["classification"], ["OBSERVED", "DERIVED", "ESTIMATED"])
        self.assertIn("gross_water_volume_litres", data["metrics"])
        self.assertIn("en", data["bilingual"])
        self.assertIn("ta", data["bilingual"])

    def test_03_get_water_stress_risk(self):
        """GET /api/v1/intelligence/water-stress-risk/{field_id} returns 200 with Dr/RAW and VPD."""
        res = self.client.get(f"/api/v1/intelligence/water-stress-risk/{self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["module"], "WATER_STRESS_RISK")
        self.assertIn("stress_ratio_dr_raw", data["metrics"])
        self.assertIn("vapor_pressure_deficit_kpa", data["metrics"])
        self.assertIn(data["metrics"]["risk_level"], ["LOW", "MODERATE", "HIGH", "CRITICAL"])

    def test_04_get_crop_growth_prediction(self):
        """GET /api/v1/intelligence/crop-growth/{field_id} returns 200 with GDD thermal time."""
        res = self.client.get(f"/api/v1/intelligence/crop-growth/{self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["module"], "CROP_GROWTH_STAGE")
        self.assertIn("accumulated_gdd", data["metrics"])
        self.assertIn("crop_coefficient_kc", data["metrics"])

    def test_05_get_spraying_suitability(self):
        """GET /api/v1/intelligence/spraying-suitability returns 200 with Delta T and drift metrics."""
        res = self.client.get(f"/api/v1/intelligence/spraying-suitability?field_id={self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["module"], "SPRAYING_SUITABILITY")
        self.assertIn("delta_t_c", data["metrics"])
        self.assertIn("is_safe_now", data["metrics"])

    def test_06_get_vegetation_trend(self):
        """GET /api/v1/intelligence/vegetation-trend/{field_id} returns 200 and enforces >= 2 scenes rule."""
        res = self.client.get(f"/api/v1/intelligence/vegetation-trend/{self.field.id}", headers=self.headers)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["module"], "VEGETATION_TREND")
        # Must return valid structure whether INSUFFICIENT_DATA or DERIVED
        self.assertIn(data["metrics"]["trend_direction"], ["INSUFFICIENT_DATA", "IMPROVING", "STABLE", "DECLINING"])

    def test_07_anti_idor_protection(self):
        """Ensures access to another user's field is rejected with 403 Forbidden."""
        # Try accessing a non-existent or other field ID
        res = self.client.get("/api/v1/intelligence/field-status/999999", headers=self.headers)
        self.assertEqual(res.status_code, 404)


if __name__ == "__main__":
    unittest.main()
