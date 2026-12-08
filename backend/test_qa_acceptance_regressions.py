import os
import sys
import unittest
from unittest.mock import patch

os.environ.setdefault("SECRET_KEY", "geopulse-ci-test-only-random-signing-secret-2026")
os.environ.setdefault("DATABASE_URL", "sqlite:///./test_qa_acceptance.db")

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from fastapi.testclient import TestClient  # noqa: E402
from main import app  # noqa: E402
from database import Base, engine  # noqa: E402
from services.geospatial_engine import GeospatialEngine  # noqa: E402
from services.seed_sowing_engine import SeedSowingEngine  # noqa: E402
from services.agricultural_decision_engine import AgriculturalDecisionEngine  # noqa: E402
from services.fertilizer_calculator import calculate_fertilizer_dosage  # noqa: E402
from services.weather_engine import evaluate_spray_safety  # noqa: E402


class TestQAAcceptanceRegressions(unittest.TestCase):
    """Regression suite covering P1/P2 defects discovered during independent QA acceptance audit."""

    @classmethod
    def setUpClass(cls):
        Base.metadata.create_all(bind=engine)
        cls.client = TestClient(app)
        res = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": "qa_reg_user@geopulse.test",
                "password": "QaTestPassword!2026",
                "full_name": "QA Regression Farmer",
                "farm_name": "Cauvery Regression Farm",
            },
        )
        if res.status_code == 400:
            res = cls.client.post(
                "/api/v1/auth/login",
                json={"email": "qa_reg_user@geopulse.test", "password": "QaTestPassword!2026"},
            )
        cls.headers = {"Authorization": f"Bearer {res.json()['access_token']}"}

    def test_01_def001_rejects_self_intersecting_bowtie_polygon(self):
        bowtie = "POLYGON((79.16 10.81, 79.17 10.82, 79.16 10.82, 79.17 10.81, 79.16 10.81))"
        with self.assertRaises(ValueError):
            GeospatialEngine.parse_polygon(bowtie)

        res = self.client.post(
            "/api/v1/fields/validate-land",
            json={"boundary_wkt": bowtie},
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 400)

    def test_02_def002_subpixel_parcel_returns_uncertain_not_high_agri(self):
        tiny_wkt = "POLYGON((79.1600 10.8100, 79.16004 10.8100, 79.16004 10.81004, 79.1600 10.81004, 79.1600 10.8100))"
        osm = {"available": False, "source": "OpenStreetMap Overpass", "error": "timeout"}
        wc = {"available": True, "source": "ESA WorldCover 10m", "cropland_pct": 100.0, "built_up_pct": 0.0, "tree_pct": 0.0, "grass_shrub_pct": 0.0, "bare_pct": 0.0, "water_pct": 0.0}
        s2 = {"available": True, "source": "Sentinel-2 L2A", "mean_ndvi": 0.72, "mean_ndbi": -0.25, "vegetated_pixel_pct": 100.0, "impervious_spectral_pct": 0.0, "cloud_cover_pct": 0.0}
        with patch("services.land_validation_service.LandValidationService._fetch_osm_evidence", return_value=osm), \
             patch("services.land_validation_service.LandValidationService._fetch_worldcover_evidence", return_value=wc), \
             patch("services.land_validation_service.LandValidationService._fetch_sentinel_surface_evidence", return_value=s2):
            res = self.client.post("/api/v1/fields/validate-land", json={"boundary_wkt": tiny_wkt}, headers=self.headers)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "UNCERTAIN")
        self.assertFalse(body["can_register"])

    def test_03_def007_banana_sowing_and_fertilizer_and_unknown_crop_guard(self):
        banana = SeedSowingEngine.get_recommendation("Banana", 0.5, soil_type="Loam")
        self.assertIn("Banana", banana["crop_name"])
        self.assertNotIn("Corn", banana["crop_name"])
        self.assertIn("suckers", banana["approx_bags_needed"].lower())

        unknown = SeedSowingEngine.get_recommendation("Dragonfruit Exotic", 1.0)
        self.assertNotIn("Corn", unknown["crop_name"])
        self.assertEqual(unknown["total_seed_required_kg"], 0.0)

        fert_banana = calculate_fertilizer_dosage("Banana", 1.0, soil_texture="loam")
        self.assertGreater(fert_banana["mop_per_acre_kg"], 100.0)

    def test_04_def005_notification_never_claims_measured_without_sensor(self):
        class MockF:
            id = 999
            name = "QA Groundnut Plot"
            crop_type = "Groundnut"
            soil_type = "Sandy Loam"
            area_acres = 1.5
            sowing_date = "2026-10-01"
        class MockSM:
            moisture_percentage = 35.0
            is_sensor_measured = False
            recorded_date = "2026-12-05"
        alerts = AgriculturalDecisionEngine.evaluate_field(
            field=MockF(),
            weather={"temperature_c": 30.0, "humidity_percent": 60.0, "wind_speed_kmh": 8.0, "precipitation_mm": 0.0},
            soil_moisture=MockSM(),
            satellite_record=None,
        )
        irr = [a for a in alerts if a["category"] == "Irrigation"]
        self.assertEqual(len(irr), 1)
        self.assertNotIn("Measured root-zone moisture", irr[0]["message_en"])
        self.assertNotIn("High (92%)", irr[0]["confidence"])
        self.assertNotIn("Litres", irr[0]["message_ta"])

    def test_05_def013_fcm_short_token_rejected_and_spray_tamil_translated(self):
        res = self.client.post(
            "/api/v1/notifications/devices/register",
            json={"fcm_token": "short", "device_type": "android"},
            headers=self.headers,
        )
        self.assertEqual(res.status_code, 422)

        spray = evaluate_spray_safety(wind_kmh=22.0, rain_prob_pct=10.0, temp_c=29.0, humidity_pct=65.0, crop_type="Paddy")
        self.assertNotIn("Foliar Nutrient", spray["verdict_ta"])


if __name__ == "__main__":
    unittest.main()
