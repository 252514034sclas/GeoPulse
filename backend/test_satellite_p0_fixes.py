"""
Regression and validation test suite for December 2 P0 backend and adapter repairs.
Tests P0-1 (satellite health null handling), P0-2 (Copernicus adapter instantiation),
and P1-4 (fast timeout / graceful degradation).
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
import os
from time_utils import utc_now_naive

# Ensure backend root is on Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.satellite_engine import (
    calculate_ndvi,
    calculate_ndwi,
    calculate_ndre,
    calculate_evi,
    interpret_ndvi,
    interpret_ndwi,
    interpret_ndre
)
from adapters.copernicus_adapter import CopernicusSentinelAdapter
from adapters.isro_bhoonidhi_adapter import IsroBhoonidhiAdapter


class TestSatelliteP0NullHandling(unittest.TestCase):
    """P0-1: Verification of null, zero, valid, and invalid NDVI/NDMI/NDRE handling."""

    def test_interpret_ndvi_none(self):
        """Missing NDVI (None) must return a clear unavailable state without crashing."""
        result = interpret_ndvi(None)
        self.assertIsInstance(result, dict)
        self.assertEqual(result["status"], "No Satellite Observation")
        self.assertEqual(result["health_tier"], "Unavailable")
        self.assertIsNone(result["canopy_cover_pct"])
        self.assertIsNone(result["chlorophyll_spad"])
        self.assertFalse(result["action_required"])
        self.assertIn("No recent cloud-free satellite observation", result["advice"])

    def test_interpret_ndvi_numerical_zero(self):
        """Genuine zero NDVI must be distinguished from None (bare soil/water/barren)."""
        result = interpret_ndvi(0.0)
        self.assertIsInstance(result, dict)
        self.assertIn("Bare Soil", result["status"])
        self.assertEqual(result["health_tier"], "Barren")
        self.assertEqual(result["canopy_cover_pct"], 0.0)
        self.assertEqual(result["chlorophyll_spad"], 0.0)
        self.assertFalse(result["action_required"])

    def test_interpret_ndvi_negative(self):
        """Negative NDVI (water body or deep shadow) handled gracefully."""
        result = interpret_ndvi(-0.25)
        self.assertIsInstance(result, dict)
        self.assertIn("Bare Soil", result["status"])
        self.assertEqual(result["health_tier"], "Barren")
        self.assertEqual(result["canopy_cover_pct"], 0.0)

    def test_interpret_ndvi_valid_ranges(self):
        """Valid NDVI values across agronomic thresholds return proper health tiers."""
        # Low vigor
        res_low = interpret_ndvi(0.20)
        self.assertEqual(res_low["health_tier"], "Deficient")
        self.assertTrue(res_low["action_required"])

        # Moderate stress
        res_stress = interpret_ndvi(0.42)
        self.assertEqual(res_stress["health_tier"], "Low")
        self.assertTrue(res_stress["action_required"])

        # Healthy / good vigor
        res_good = interpret_ndvi(0.65)
        self.assertEqual(res_good["health_tier"], "Moderate")
        self.assertTrue(res_good["action_required"])

        # Optimal vigor
        res_opt = interpret_ndvi(0.82)
        self.assertEqual(res_opt["health_tier"], "High")
        self.assertFalse(res_opt["action_required"])

    def test_interpret_ndvi_invalid_input(self):
        """Non-numeric string input returns safe invalid observation status."""
        result = interpret_ndvi("NOT_A_FLOAT")
        self.assertEqual(result["status"], "Invalid Observation")
        self.assertEqual(result["health_tier"], "Unavailable")
        self.assertIsNone(result["canopy_cover_pct"])

    def test_interpret_ndvi_nan_and_inf(self):
        """NaN and Inf float inputs must return safe No Satellite Observation state."""
        res_nan = interpret_ndvi(float("nan"))
        self.assertEqual(res_nan["status"], "No Satellite Observation")
        self.assertEqual(res_nan["health_tier"], "Unavailable")
        self.assertIsNone(res_nan["canopy_cover_pct"])

        res_inf = interpret_ndvi(float("inf"))
        self.assertEqual(res_inf["status"], "No Satellite Observation")
        self.assertEqual(res_inf["health_tier"], "Unavailable")
        self.assertIsNone(res_inf["canopy_cover_pct"])

    def test_interpret_ndwi_nan_and_inf(self):
        """NaN and Inf NDWI inputs return safe unavailable status."""
        res_nan = interpret_ndwi(float("nan"))
        self.assertEqual(res_nan["rating"], "Unavailable")
        self.assertIsNone(res_nan["moisture_pct"])

        res_inf = interpret_ndwi(float("-inf"))
        self.assertEqual(res_inf["rating"], "Unavailable")
        self.assertIsNone(res_inf["moisture_pct"])

    def test_interpret_ndwi_none_and_zero(self):
        """Missing NDMI (None) returns safe unavailable status."""
        result_none = interpret_ndwi(None)
        self.assertEqual(result_none["rating"], "Unavailable")
        self.assertIsNone(result_none["moisture_pct"])
        self.assertIsNone(result_none["canopy_hydration_pct"])

        # Valid zero NDMI
        result_zero = interpret_ndwi(0.0)
        self.assertIsNotNone(result_zero["moisture_pct"])

    def test_interpret_ndre_none(self):
        """Missing NDRE (None) returns safe unavailable status."""
        result = interpret_ndre(None)
        self.assertEqual(result["status"], "Unavailable")
        self.assertEqual(result["nitrogen_status"], "Unknown")


class TestCopernicusAdapterInstantiation(unittest.TestCase):
    """P0-2: Verification of Copernicus adapter constructor and method signatures."""

    def test_adapter_instantiation_and_signature(self):
        """Verify CopernicusSentinelAdapter can be instantiated and called as an instance."""
        adapter = CopernicusSentinelAdapter()
        self.assertIsInstance(adapter, CopernicusSentinelAdapter)
        self.assertTrue(hasattr(adapter, "query_latest_scene"))
        self.assertTrue(callable(adapter.query_latest_scene))

    def test_query_latest_scene_instance_invocation(self):
        """Verify query_latest_scene executes on instance without TypeError."""
        adapter = CopernicusSentinelAdapter()
        # Query with coordinates in Tamil Nadu
        scene = adapter.query_latest_scene(
            min_lon=80.20,
            min_lat=13.00,
            max_lon=80.25,
            max_lat=13.05
        )
        self.assertIsInstance(scene, dict)
        self.assertIn("status", scene)
        self.assertIn("provider", scene)
        # Verify null handling when raster extraction is not performed
        if scene["status"] == "METADATA_ONLY":
            self.assertIsNone(scene["crop_health_index"])
            # Ensure interpret_ndvi doesn't crash on this output
            info = interpret_ndvi(scene["crop_health_index"])
            self.assertEqual(info["status"], "No Satellite Observation")

    def test_query_latest_scene_timeout_fallback(self):
        """Verify adapter handles remote connection errors gracefully."""
        adapter = CopernicusSentinelAdapter()
        with patch("httpx.Client.post", side_effect=Exception("Connection timeout")):
            scene = adapter.query_latest_scene(
                min_lon=80.20, min_lat=13.00, max_lon=80.25, max_lat=13.05
            )
            self.assertIsInstance(scene, dict)
            self.assertIn(scene["status"], ["CACHED_VERIFIED_RASTER", "UNAVAILABLE"])


class TestIsroBhoonidhiFastTimeout(unittest.TestCase):
    """P1-4: Verification of deterministic Bhoonidhi STAC transport & graceful unconfigured degradation."""

    @staticmethod
    def _build_mock_adapter():
        import httpx

        def _handler(request: httpx.Request) -> httpx.Response:
            if request.url.path == "/auth/token":
                return httpx.Response(200, json={"access_token": "mock-test-token", "expires_in": 3600})
            if request.url.path == "/data/collections":
                return httpx.Response(
                    200,
                    json={
                        "collections": [
                            {"id": "ResourceSat-2A_LISS3_L2", "title": "Resourcesat-2A LISS-III L2"}
                        ]
                    },
                )
            if request.url.path == "/data/search":
                return httpx.Response(
                    200,
                    json={
                        "features": [
                            {
                                "id": "R2A_LISS3_TEST_SCENE",
                                "collection": "ResourceSat-2A_LISS3_L2",
                                "properties": {
                                    "datetime": "2026-11-28T05:10:00Z",
                                    "Online": "Y",
                                    "eo:cloud_cover": 8.0,
                                },
                                "assets": {},
                            }
                        ]
                    },
                )
            return httpx.Response(404, json={"detail": "Not found"})

        with patch.dict(
            os.environ,
            {"BHOONIDHI_USER_ID": "test-bhoonidhi-user", "BHOONIDHI_PASSWORD": "test-bhoonidhi-password"},
            clear=False,
        ):
            return IsroBhoonidhiAdapter(transport=httpx.MockTransport(_handler))

    def test_bhoonidhi_adapter_instantiation(self):
        """Verify Bhoonidhi adapter instantiates and degrades honestly without credentials."""
        adapter = IsroBhoonidhiAdapter()
        self.assertIsInstance(adapter, IsroBhoonidhiAdapter)

    def test_bhoonidhi_collections_fallback(self):
        """Verify get_collections parses STAC collection payload deterministically offline."""
        adapter = self._build_mock_adapter()
        collections = adapter.get_collections()
        self.assertIsInstance(collections, list)
        self.assertEqual(len(collections), 1)
        first = collections[0]
        has_id = ("id" in first) or ("collection_id" in first)
        self.assertTrue(has_id)
        self.assertEqual(first["collection_id"], "ResourceSat-2A_LISS3_L2")

    def test_bhoonidhi_search_products_fallback(self):
        """Verify search_products parses STAC scene metadata deterministically offline."""
        adapter = self._build_mock_adapter()
        products = adapter.search_products(
            min_lon=79.10, min_lat=10.75, max_lon=79.20, max_lat=10.85
        )
        self.assertIsInstance(products, list)
        self.assertEqual(len(products), 1)
        self.assertEqual(products[0]["product_id"], "R2A_LISS3_TEST_SCENE")
        self.assertEqual(products[0]["data_type"], "METADATA_ONLY")


class TestDashboardNullAggregation(unittest.TestCase):
    """Regression coverage for null NDVI / moisture aggregation in /api/v1/dashboard."""

    def test_safe_mean_handles_empty_all_none_and_mixed_values(self):
        from main import _safe_mean

        self.assertEqual(_safe_mean([]), 0.0)
        self.assertEqual(_safe_mean([None, None]), 0.0)
        self.assertAlmostEqual(_safe_mean([None, 0.4, None, 0.8]), 0.6, places=6)

    def test_dashboard_endpoint_handles_null_and_empty_records(self):
        from fastapi.testclient import TestClient
        from types import SimpleNamespace
        from datetime import datetime
        import main

        mock_user = SimpleNamespace(id=999, full_name="Demo Farmer", farm_name="Demo Farm")
        mock_field = SimpleNamespace(
            id=222,
            user_id=999,
            name="Thanjavur Delta Paddy",
            crop_type="Paddy",
            soil_type="Clay Loam",
            area_acres=4.5,
            sowing_date="2026-04-15",
            status="Healthy",
            latitude=10.787,
            longitude=79.1378,
            boundary=None,
            updated_at=utc_now_naive(),
        )
        mock_weather = SimpleNamespace(
            id=1,
            location="Lat: 10.7870, Lon: 79.1378",
            temperature_c=26.0,
            apparent_temperature_c=28.0,
            humidity_percent=80.0,
            precipitation_mm=0.0,
            rain_next_24h_mm=0.0,
            rain_next_48h_mm=0.0,
            precipitation_probability_pct=10.0,
            wind_speed_kmh=10.0,
            wind_gusts_kmh=15.0,
            weather_code=2,
            condition="Cloudy",
            spray_safe=True,
            spray_advice="Safe",
            advisory="OK",
            timestamp="2026-12-03T08:00:00",
            data_source="Open-Meteo",
            is_stale=False,
            status_message="LIVE_WEATHER",
            updated_at="2026-12-03T08:00:00",
        )

        class _Query:
            def __init__(self, rows):
                self._rows = rows

            def filter(self, *args, **kwargs):
                return self

            def limit(self, *args, **kwargs):
                return self

            def all(self):
                return self._rows

        def run_case(moisture_rows, sat_rows):
            class _MockDB:
                def query(self, model):
                    name = getattr(model, "__name__", "")
                    if name == "FieldModel":
                        return _Query([mock_field])
                    if name == "SoilMoistureModel":
                        return _Query(moisture_rows)
                    if name == "SatelliteRecordModel":
                        return _Query(sat_rows)
                    return _Query([])

            main.app.dependency_overrides[main.get_db] = lambda: _MockDB()
            main.app.dependency_overrides[main.get_current_user_optional] = lambda: mock_user
            try:
                with patch.object(main, "get_current_weather", return_value=mock_weather):
                    with TestClient(main.app) as client:
                        return client.get("/api/v1/dashboard")
            finally:
                main.app.dependency_overrides.clear()

        # Case 1: Only None values (e.g. cloud-occluded METADATA_ONLY record)
        resp_null = run_case(
            [SimpleNamespace(moisture_percentage=None)],
            [SimpleNamespace(ndvi_value=None)],
        )
        self.assertEqual(resp_null.status_code, 200)
        self.assertEqual(resp_null.json()["average_soil_moisture"], 0.0)
        self.assertEqual(resp_null.json()["average_crop_vigor"], 0.0)

        # Case 2: Mixed None and valid measurements
        resp_mixed = run_case(
            [SimpleNamespace(moisture_percentage=None), SimpleNamespace(moisture_percentage=70.0)],
            [SimpleNamespace(ndvi_value=None), SimpleNamespace(ndvi_value=0.6)],
        )
        self.assertEqual(resp_mixed.status_code, 200)
        self.assertAlmostEqual(resp_mixed.json()["average_soil_moisture"], 70.0, places=2)
        self.assertAlmostEqual(resp_mixed.json()["average_crop_vigor"], 0.6, places=2)

        # Case 3: Empty valid-value lists
        resp_empty = run_case([], [])
        self.assertEqual(resp_empty.status_code, 200)
        self.assertEqual(resp_empty.json()["average_soil_moisture"], 0.0)
        self.assertEqual(resp_empty.json()["average_crop_vigor"], 0.0)


if __name__ == "__main__":
    unittest.main()
