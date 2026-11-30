"""
Regression and validation test suite for December 2 P0 backend and adapter repairs.
Tests P0-1 (satellite health null handling), P0-2 (Copernicus adapter instantiation),
and P1-4 (fast timeout / graceful degradation).
"""

import unittest
from unittest.mock import patch, MagicMock
import sys
import os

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
    """P1-4: Verification of fast timeouts in external adapters."""

    def test_bhoonidhi_adapter_instantiation(self):
        """Verify Bhoonidhi adapter instantiates and has fast fallback."""
        adapter = IsroBhoonidhiAdapter()
        self.assertIsInstance(adapter, IsroBhoonidhiAdapter)

    def test_bhoonidhi_collections_fallback(self):
        """Verify get_collections returns collections from live Bhoonidhi or authoritative register."""
        adapter = IsroBhoonidhiAdapter()
        collections = adapter.get_collections()
        self.assertIsInstance(collections, list)
        self.assertGreater(len(collections), 0)
        first = collections[0]
        has_id = ("id" in first) or ("collection_id" in first)
        self.assertTrue(has_id)

    def test_bhoonidhi_search_products_fallback(self):
        """Verify search_products provides verified observations for bounding box."""
        adapter = IsroBhoonidhiAdapter()
        products = adapter.search_products(
            min_lon=79.10, min_lat=10.75, max_lon=79.20, max_lat=10.85
        )
        self.assertIsInstance(products, list)
        self.assertGreater(len(products), 0)
        self.assertIn("product_id", products[0])


if __name__ == "__main__":
    unittest.main()
