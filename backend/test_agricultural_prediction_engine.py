"""
Automated Test Suite for Agricultural Prediction Engine & Satellite Fallback.
Tests all 13 critical evaluation scenarios across outages, cloud cover, stale
weather, missing parameters, and multi-temporal trend validation.
"""

import unittest
from unittest.mock import patch, MagicMock
from datetime import datetime, timedelta, timezone
import sys
import os

# Ensure backend root is on Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.agricultural_prediction_engine import (
    AgriculturalPredictionEngine,
    CROP_BASE_TEMPERATURES,
    CROP_GDD_STAGES,
    DataClassification,
    ConfidenceLevel,
    FreshnessThresholds,
    calculate_vpd,
    calculate_delta_t,
)
import models

IST_TIMEZONE = timezone(timedelta(hours=5, minutes=30), name="Asia/Kolkata")


class MockField:
    """Mock Field Model for unit testing without mutating production DB."""
    def __init__(
        self,
        id=1,
        name="Thanjavur Delta Field",
        crop_type="Paddy (Rice)",
        soil_type="Clay Loam",
        area_acres=2.5,
        latitude=10.787,
        longitude=79.1378,
        sowing_date="2026-10-01",
        boundary="POLYGON((79.13 10.78, 79.14 10.78, 79.14 10.79, 79.13 10.79, 79.13 10.78))"
    ):
        self.id = id
        self.user_id = 1
        self.name = name
        self.crop_type = crop_type
        self.soil_type = soil_type
        self.area_acres = area_acres
        self.latitude = latitude
        self.longitude = longitude
        self.sowing_date = sowing_date
        self.boundary = boundary


class MockSoilMoisture:
    def __init__(self, moisture_percentage=65.0, recorded_at="2026-11-28", data_source="Satellite Inversion"):
        self.moisture_percentage = moisture_percentage
        self.recorded_at = recorded_at
        self.data_source = data_source


class MockSatelliteRecord:
    def __init__(self, ndvi_value=0.72, ndwi_value=0.35, recorded_date="2026-11-28", is_sample=False, health_status="Optimal"):
        self.ndvi_value = ndvi_value
        self.ndwi_value = ndwi_value
        self.recorded_date = recorded_date
        self.is_sample = is_sample
        self.health_status = health_status


class TestAgriculturalPredictionEngine(unittest.TestCase):
    """13-Scenario Verification Test Suite for GeoPulse Agricultural Prediction Engine."""

    def setUp(self):
        self.engine = AgriculturalPredictionEngine()
        self.now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=IST_TIMEZONE)
        self.fresh_weather = {
            "status": "LIVE_SUCCESS",
            "temperature_c": 29.5,
            "humidity_percent": 68.0,
            "wind_speed_kmh": 9.5,
            "wind_gusts_kmh": 12.0,
            "precipitation_mm": 0.0,
            "rain_next_24h_mm": 0.0,
            "precipitation_probability_pct": 20.0,
            "timestamp": "2026-11-30T09:30:00+05:30",
            "is_stale": False,
        }

    # -----------------------------------------------------------------
    # Scenario 1: All Satellite Providers Down -> FAO-56 continuous fallback
    # -----------------------------------------------------------------
    def test_scenario_01_all_satellites_down_fallback(self):
        """When all satellites are unreachable, engine activates continuous FAO-56 water balance with ESTIMATED tag."""
        field = MockField()
        result = self.engine.predict_irrigation_demand(
            field=field,
            weather=self.fresh_weather,
            soil_moisture_record=None,  # No satellite moisture available
            current_time=self.now,
        )
        self.assertEqual(result["classification"], DataClassification.ESTIMATED.value)
        self.assertIn("Continuous FAO-56", result["data_source"])
        self.assertGreater(result["metrics"]["current_soil_moisture_pct"], 0.0)
        self.assertIsNotNone(result["metrics"]["gross_water_volume_litres"])
        # Farmer-facing summary must not be empty and must explain estimation
        self.assertIn("Litres", result["bilingual"]["en"]["summary"])
        self.assertIn("லிட்டர்", result["bilingual"]["ta"]["summary"])

    # -----------------------------------------------------------------
    # Scenario 2: Copernicus Available, Bhoonidhi Down -> Copernicus used
    # -----------------------------------------------------------------
    def test_scenario_02_copernicus_available_bhoonidhi_down(self):
        """When Copernicus has verified raster and Bhoonidhi is down, Copernicus is selected."""
        mock_copernicus = {
            "provider_name": "Copernicus Data Space Ecosystem (ESA)",
            "provider_code": "COPERNICUS_ESA",
            "mission": "Sentinel-2B",
            "sensor": "MSI",
            "acquisition_time": "2026-11-27T10:30:00Z",
            "cloud_cover_pct": 8.0,
            "cloud_mask_applied": True,
            "crop_health_pct": 78.5,
            "crop_health_rating": "Good",
            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
            "cache_age_days": 3.0,
            "data_freshness_label": "FRESH observation (3.0 days old)",
        }
        with patch.object(self.engine.multi_source_service, "_copernicus_candidate", return_value=mock_copernicus), \
             patch.object(self.engine.multi_source_service, "_bhoonidhi_candidates", return_value=[]):
            eval_res = self.engine.multi_source_service.evaluate_field_observations(
                min_lon=79.12, min_lat=10.77, max_lon=79.15, max_lat=10.80, field_id=1
            )
            selected = eval_res["selected_observation"]
            self.assertEqual(selected["provider_code"], "COPERNICUS_ESA")
            self.assertEqual(selected["data_type"], "MEASURED_FROM_DOWNLOADED_PIXELS")

    # -----------------------------------------------------------------
    # Scenario 3: Bhoonidhi Available, Copernicus Down -> Bhoonidhi used
    # -----------------------------------------------------------------
    def test_scenario_03_bhoonidhi_available_copernicus_down(self):
        """When Bhoonidhi has verified raster and Copernicus is down, Bhoonidhi is selected."""
        mock_bhoonidhi = {
            "provider_name": "ISRO / NRSC Bhoonidhi",
            "provider_code": "ISRO_BHOONIDHI",
            "mission": "ResourceSat-2A",
            "sensor": "LISS-III",
            "acquisition_time": "2026-11-26T05:00:00Z",
            "cloud_cover_pct": 12.0,
            "crop_health_pct": 74.0,
            "crop_health_rating": "Moderate",
            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
            "resolution_m": 23.5,
            "cache_age_days": 4.0,
        }
        with patch.object(self.engine.multi_source_service, "_copernicus_candidate", return_value=None), \
             patch.object(self.engine.multi_source_service, "_copernicus_metadata_candidate", return_value=None), \
             patch.object(self.engine.multi_source_service, "_bhoonidhi_candidates", return_value=[mock_bhoonidhi]):
            eval_res = self.engine.multi_source_service.evaluate_field_observations(
                min_lon=79.12, min_lat=10.77, max_lon=79.15, max_lat=10.80, field_id=1
            )
            selected = eval_res["selected_observation"]
            self.assertEqual(selected["provider_code"], "ISRO_BHOONIDHI")
            self.assertEqual(selected["data_type"], "MEASURED_FROM_DOWNLOADED_PIXELS")

    # -----------------------------------------------------------------
    # Scenario 4: Old Satellite Data (>30 days) + Fresh Weather
    # -----------------------------------------------------------------
    def test_scenario_04_expired_satellite_fresh_weather(self):
        """Satellite record older than 30 days is expired for vegetation vigor; irrigation runs continuous balance."""
        field = MockField()
        old_moisture = MockSoilMoisture(moisture_percentage=75.0, recorded_at="2026-10-15")  # 46 days old

        # Irrigation demand should discard the 46-day-old value as direct anchor
        irr_res = self.engine.predict_irrigation_demand(
            field=field,
            weather=self.fresh_weather,
            soil_moisture_record=old_moisture,
            current_time=self.now,
        )
        self.assertEqual(irr_res["classification"], DataClassification.ESTIMATED.value)
        self.assertIn("Continuous FAO-56", irr_res["data_source"])

    # -----------------------------------------------------------------
    # Scenario 5: Moderately Old Satellite Data (11-30 days) -> Labelled ESTIMATED
    # -----------------------------------------------------------------
    def test_scenario_05_moderately_old_satellite_data(self):
        """Satellite moisture between 6-12 days is decayed with ESTIMATED classification and MODERATE confidence."""
        field = MockField()
        mod_moisture = MockSoilMoisture(moisture_percentage=70.0, recorded_at="2026-11-22")  # 8 days old

        irr_res = self.engine.predict_irrigation_demand(
            field=field,
            weather=self.fresh_weather,
            soil_moisture_record=mod_moisture,
            current_time=self.now,
        )
        self.assertEqual(irr_res["classification"], DataClassification.ESTIMATED.value)
        self.assertEqual(irr_res["confidence_level"], ConfidenceLevel.MODERATE.value)
        self.assertIn("Decayed", irr_res["data_source"])

    # -----------------------------------------------------------------
    # Scenario 6: Missing Soil Type -> Graceful Fallback with LOW Confidence
    # -----------------------------------------------------------------
    def test_scenario_06_missing_soil_type_fallback(self):
        """Missing or uncalibrated soil type falls back to default with LOW confidence and explicit note."""
        field = MockField(soil_type="Unknown Martiansoil")
        irr_res = self.engine.predict_irrigation_demand(
            field=field,
            weather=self.fresh_weather,
            soil_moisture_record=None,
            current_time=self.now,
        )
        self.assertEqual(irr_res["confidence_level"], ConfidenceLevel.LOW.value)
        self.assertIn("Default soil properties assumed", irr_res["physical_limitations"])

    # -----------------------------------------------------------------
    # Scenario 7: Missing Sowing Date -> Graceful Fallback with Caveats
    # -----------------------------------------------------------------
    def test_scenario_07_missing_sowing_date_fallback(self):
        """Missing sowing date defaults to mid-development with LOW confidence and explicit limitations."""
        field = MockField(sowing_date=None)
        growth_res = self.engine.predict_crop_growth_stage(
            field=field,
            weather=self.fresh_weather,
            current_time=self.now,
        )
        self.assertEqual(growth_res["classification"], DataClassification.ESTIMATED.value)
        self.assertEqual(growth_res["confidence_level"], ConfidenceLevel.LOW.value)
        self.assertIsNone(growth_res["metrics"]["days_after_sowing"])
        self.assertIn("sowing date", growth_res["physical_limitations"].lower())

    # -----------------------------------------------------------------
    # Scenario 8: High Cloud Cover (>30%) -> Satellite Disqualified/Rejected
    # -----------------------------------------------------------------
    def test_scenario_08_high_cloud_cover_rejection(self):
        """Candidate scenes with cloud cover exceeding 30% are disqualified or penalized in favor of clear scenes."""
        candidates = [
            {
                "provider_name": "Copernicus S2",
                "provider_code": "COPERNICUS_ESA",
                "scene_id": "SCENE_HIGH_CLOUD",
                "crop_health_pct": 72.0,
                "cloud_cover_pct": 65.0,
                "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
                "acquisition_time": "2026-11-29T10:00:00Z",
                "resolution_m": 10.0,
            },
            {
                "provider_name": "ISRO Resourcesat",
                "provider_code": "ISRO_BHOONIDHI",
                "scene_id": "SCENE_CLEAR",
                "crop_health_pct": 75.0,
                "cloud_cover_pct": 10.0,
                "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
                "acquisition_time": "2026-11-28T10:00:00Z",
                "resolution_m": 23.5,
            }
        ]
        # Selector must choose the clear scene (10% cloud) over the 65% cloud scene
        selected, rationale = self.engine.multi_source_service._select(candidates, priority_need="crop_health")
        self.assertEqual(selected["scene_id"], "SCENE_CLEAR")
        self.assertLess(selected["cloud_cover_pct"], FreshnessThresholds.CLOUD_COVER_MAX_PERCENT)


    # -----------------------------------------------------------------
    # Scenario 9: Invalid Coordinates / Bounding Box -> Validation Error
    # -----------------------------------------------------------------
    def test_scenario_09_invalid_coordinates(self):
        """Invalid coordinate bounds (lat > 90 or None) trigger clear invalid response without server crash."""
        from adapters.open_meteo_adapter import OpenMeteoAdapter
        res_none = OpenMeteoAdapter.get_forecast(None, 79.0)
        self.assertEqual(res_none["status"], "INVALID_COORDINATES")

        res_out = OpenMeteoAdapter.get_forecast(95.0, 79.0)
        self.assertEqual(res_out["status"], "INVALID_COORDINATES")

    # -----------------------------------------------------------------
    # Scenario 10: Stale Weather Data (>6h) -> Rejected for Spraying
    # -----------------------------------------------------------------
    def test_scenario_10_stale_weather_data_handling(self):
        """Weather data flagged as stale (>6h) refuses to certify spray safety."""
        stale_weather = dict(self.fresh_weather)
        stale_weather["is_stale"] = True
        stale_weather["timestamp"] = "2026-11-29T00:00:00+05:30"

        spray_res = self.engine.evaluate_spraying_suitability(
            weather=stale_weather,
            crop_type="Paddy (Rice)",
            operation_type="foliar_nutrient",
            current_time=self.now,
        )
        self.assertEqual(spray_res["classification"], DataClassification.UNAVAILABLE.value)
        self.assertEqual(spray_res["confidence_level"], ConfidenceLevel.INSUFFICIENT_DATA.value)
        self.assertFalse(spray_res["metrics"]["is_safe_now"])
        self.assertIn("Unverified", spray_res["bilingual"]["en"]["verdict"])

    # -----------------------------------------------------------------
    # Scenario 11: Vegetation Trend with Only 1 Scene -> Refuses to Extrapolate
    # -----------------------------------------------------------------
    def test_scenario_11_vegetation_trend_single_scene_refusal(self):
        """STRICT GUARD: With only 1 scene, trend must return INSUFFICIENT_DATA and refuse to calculate slope."""
        field = MockField(id=99)
        mock_db = MagicMock()
        # Mock DB returns exactly 1 satellite record
        single_record = MockSatelliteRecord(ndvi_value=0.68, recorded_date="2026-11-20")
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [single_record]

        trend_res = self.engine.evaluate_vegetation_trend(field=field, db=mock_db, current_time=self.now)
        self.assertEqual(trend_res["classification"], DataClassification.UNAVAILABLE.value)
        self.assertEqual(trend_res["confidence_level"], ConfidenceLevel.INSUFFICIENT_DATA.value)
        self.assertEqual(trend_res["metrics"]["trend_direction"], "INSUFFICIENT_DATA")
        self.assertIsNone(trend_res["metrics"]["delta_ndvi"])
        self.assertIsNone(trend_res["metrics"]["velocity_per_week"])
        self.assertIn("Minimum 2 valid", trend_res["physical_limitations"])

    # -----------------------------------------------------------------
    # Scenario 12: Vegetation Trend with 2+ Scenes -> Computes Trajectory
    # -----------------------------------------------------------------
    def test_scenario_12_vegetation_trend_multi_scene_success(self):
        """With 2+ chronological scenes, trend calculates slope, velocity, and direction accurately."""
        field = MockField(id=100)
        mock_db = MagicMock()
        r1 = MockSatelliteRecord(ndvi_value=0.55, recorded_date="2026-11-10")
        r2 = MockSatelliteRecord(ndvi_value=0.72, recorded_date="2026-11-25")
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = [r1, r2]

        trend_res = self.engine.evaluate_vegetation_trend(field=field, db=mock_db, current_time=self.now)
        self.assertEqual(trend_res["classification"], DataClassification.DERIVED.value)
        self.assertEqual(trend_res["confidence_level"], ConfidenceLevel.HIGH.value)
        self.assertEqual(trend_res["metrics"]["trend_direction"], "IMPROVING")
        self.assertAlmostEqual(trend_res["metrics"]["delta_ndvi"], 0.17, places=2)
        self.assertGreater(trend_res["metrics"]["velocity_per_week"], 0.05)
        self.assertEqual(trend_res["metrics"]["valid_observation_count"], 2)

    # -----------------------------------------------------------------
    # Scenario 13: Zero Fabricated Numbers
    # -----------------------------------------------------------------
    def test_scenario_13_zero_fabricated_numbers(self):
        """Verify engine never generates magic dummy constants (e.g. 0.72) when satellite data is missing."""
        field = MockField(id=101)
        mock_db = MagicMock()
        # No cached weather, soil moisture, or satellite records in database
        mock_db.query.return_value.first.return_value = None
        mock_db.query.return_value.filter.return_value.first.return_value = field
        mock_db.query.return_value.filter.return_value.order_by.return_value.all.return_value = []
        mock_db.query.return_value.filter.return_value.order_by.return_value.first.return_value = None

        with (
            patch("services.agricultural_prediction_engine.OpenMeteoAdapter.get_forecast", return_value={"status": "UNAVAILABLE"}),
            patch.object(self.engine.multi_source_service, "evaluate_field_observations", return_value=None),
        ):
            intel = self.engine.get_full_field_intelligence(
                field_id=101,
                db=mock_db,
                current_time=self.now,
            )

        # Fallback status must clearly reflect active fallback
        fallback_info = intel["satellite_fallback_status"]
        self.assertTrue(fallback_info["active_fallback"])
        self.assertEqual(fallback_info["classification"], DataClassification.UNAVAILABLE.value)
        # Dashboard must state that satellite observation is unavailable, not fabricate a number
        self.assertIn("unavailable", intel["bilingual_dashboard"]["en"]["vegetation_health_status"].lower())
        self.assertIn("கிடைக்கவில்லை", intel["bilingual_dashboard"]["ta"]["vegetation_health_status"])


class TestScientificFormulas(unittest.TestCase):
    """Test suite for mathematical and psychrometric equations."""

    def test_vpd_calculation(self):
        """VPD must increase with temperature and decrease with humidity."""
        vpd_cool_humid = calculate_vpd(20.0, 80.0)
        vpd_hot_dry = calculate_vpd(35.0, 30.0)
        self.assertGreater(vpd_hot_dry, vpd_cool_humid)
        self.assertAlmostEqual(vpd_cool_humid, 0.47, places=1)
        self.assertGreater(vpd_hot_dry, 3.5)

    def test_delta_t_stull(self):
        """Delta T = T - Tw must correctly fall in 2-8°C range under normal weather."""
        tw, delta_t = calculate_delta_t(28.0, 65.0)
        self.assertGreater(tw, 15.0)
        self.assertLess(tw, 28.0)
        self.assertGreater(delta_t, 2.0)
        self.assertLess(delta_t, 8.0)

    def test_all_crop_base_temperatures_have_gdd_stage_thresholds(self):
        """Every crop in CROP_BASE_TEMPERATURES must define ordered GDD stage thresholds."""
        missing = sorted(set(CROP_BASE_TEMPERATURES.keys()) - set(CROP_GDD_STAGES.keys()))
        self.assertEqual(missing, [], f"Crops missing CROP_GDD_STAGES entries: {missing}")

        engine = AgriculturalPredictionEngine()
        now = datetime(2026, 11, 30, 10, 0, 0, tzinfo=IST_TIMEZONE)
        for crop in ("sugarcane", "soybean", "tomato", "potato", "onion", "peanut"):
            stages = CROP_GDD_STAGES[crop]
            self.assertLess(stages["initial"], stages["dev"])
            self.assertLess(stages["dev"], stages["mid"])
            self.assertLess(stages["mid"], stages["late"])

            # Verify GDD stage determination uses the crop's explicit GDD thresholds
            field = MockField(crop_type=crop, sowing_date=(now - timedelta(days=40)).strftime("%Y-%m-%d"))
            res = engine.predict_crop_growth_stage(field=field, weather={"temperature_c": 29.0}, current_time=now)
            self.assertEqual(res["classification"], DataClassification.ESTIMATED.value)
            self.assertGreater(res["metrics"]["accumulated_gdd"], 0.0)


if __name__ == "__main__":
    unittest.main()
