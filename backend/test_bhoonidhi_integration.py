"""
GeoPulse — Complete ISRO Bhoonidhi Integration Test Suite
Validates authentication, collection discovery, field search, downloadable discovery,
archive integrity, duplicate download avoidance, scientific raster processing,
EOS-04 SAR non-fabrication, database persistence, and FastAPI endpoints.
"""

import hashlib
import io
import json
import os
import shutil
import sys
import tempfile
import time
import unittest
import zipfile
from unittest.mock import MagicMock, patch

import numpy as np

# Ensure backend root is on Python path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from adapters.isro_bhoonidhi_adapter import (
    COLLECTION_PROFILES,
    LISS3_COLLECTIONS,
    SAR_COLLECTIONS,
    SUPPORTED_COLLECTIONS,
    BhoonidhiAPIError,
    IsroBhoonidhiAdapter,
)
from services.bhoonidhi_raster_service import BhoonidhiRasterService
from services.multi_source_satellite_service import MultiSourceSatelliteService

# Thiruverkadu test polygon from mission specification
THIRUVERKADU_COORDS = [
    [80.2020, 13.0610],
    [80.2100, 13.0615],
    [80.2090, 13.0680],
    [80.2020, 13.0675],
    [80.2020, 13.0610],
]
THIRUVERKADU_GEOJSON = {
    "type": "Polygon",
    "coordinates": [THIRUVERKADU_COORDS],
}
THIRUVERKADU_WKT = (
    "POLYGON(("
    + ", ".join(f"{lon} {lat}" for lon, lat in THIRUVERKADU_COORDS)
    + "))"
)


class TestBhoonidhiAuthentication(unittest.TestCase):
    """Criterion A: Authentication & Token Lifecycle."""

    def test_adapter_configured_with_valid_credentials(self):
        adapter = IsroBhoonidhiAdapter()
        # Live credentials should be present in backend/.env
        self.assertTrue(adapter.is_configured)
        self.assertNotIn("your_", adapter.user_id)
        self.assertNotIn("your_", adapter.password)

    def test_adapter_unconfigured_behavior(self):
        with patch.dict(os.environ, {"BHOONIDHI_USER_ID": "", "BHOONIDHI_PASSWORD": ""}):
            adapter = IsroBhoonidhiAdapter()
            adapter.user_id = ""
            adapter.password = ""
            self.assertFalse(adapter.is_configured)
            token = adapter.authenticate()
            self.assertIsNone(token)

    def test_token_caching(self):
        adapter = IsroBhoonidhiAdapter()
        adapter._access_token = "mock_cached_token_12345"
        adapter._token_expires_at = time.time() + 3600

        # Should return cached token without making HTTP call
        token = adapter.authenticate(force=False)
        self.assertEqual(token, "mock_cached_token_12345")

    def test_token_force_refresh(self):
        adapter = IsroBhoonidhiAdapter()
        adapter._access_token = "old_token"
        adapter._token_expires_at = time.time() + 3600

        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {"access_token": "new_refreshed_token", "expires_in": 3600}

        with patch.object(adapter, "_client") as mock_client:
            mock_session = MagicMock()
            mock_session.post.return_value = mock_resp
            mock_client.return_value.__enter__.return_value = mock_session

            token = adapter.authenticate(force=True)
            self.assertEqual(token, "new_refreshed_token")
            self.assertEqual(adapter._access_token, "new_refreshed_token")

    def test_live_authentication_if_configured(self):
        adapter = IsroBhoonidhiAdapter()
        if adapter.is_configured:
            token = adapter.authenticate()
            self.assertIsNotNone(token, "Expected valid token with configured Bhoonidhi credentials")
            self.assertIsInstance(token, str)
            self.assertTrue(len(token) > 20)


class TestBhoonidhiCollections(unittest.TestCase):
    """Criterion B: Collection Discovery."""

    def test_supported_collections_defined(self):
        self.assertIn("ResourceSat-2_LISS3_L2", SUPPORTED_COLLECTIONS)
        self.assertIn("ResourceSat-2A_LISS3_L2", SUPPORTED_COLLECTIONS)
        self.assertIn("EOS-04_SAR-MRS_L2A", SUPPORTED_COLLECTIONS)
        self.assertIn("EOS-04_SAR-MRS_L2B", SUPPORTED_COLLECTIONS)
        self.assertIn("EOS-04_SAR-MRS_SM", SUPPORTED_COLLECTIONS)

    def test_collection_profiles_specifications(self):
        # Resourcesat-2A LISS-3
        p_liss3 = COLLECTION_PROFILES["ResourceSat-2A_LISS3_L2"]
        self.assertEqual(p_liss3["sensor"], "LISS-III")
        self.assertEqual(p_liss3["sensor_type"], "OPTICAL_MULTISPECTRAL")
        self.assertEqual(p_liss3["spatial_resolution_m"], 23.5)
        self.assertEqual(list(p_liss3["bands"].keys()), ["B2", "B3", "B4", "B5"])
        self.assertIn("NDVI", p_liss3["index_capability"])
        self.assertIn("NDMI", p_liss3["index_capability"])

        # EOS-04 SAR Soil Moisture
        p_sar_sm = COLLECTION_PROFILES["EOS-04_SAR-MRS_SM"]
        self.assertEqual(p_sar_sm["mission"], "EOS-04")
        self.assertEqual(p_sar_sm["sensor_type"], "SYNTHETIC_APERTURE_RADAR_C_BAND")
        self.assertEqual(p_sar_sm["spatial_resolution_m"], 500.0)
        self.assertEqual(p_sar_sm["polarization"], "DH")
        self.assertEqual(p_sar_sm["radar_frequency_ghz"], 5.405)

    def test_get_collections_normalized(self):
        adapter = IsroBhoonidhiAdapter()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.json.return_value = {
            "collections": [
                {"id": "ResourceSat-2A_LISS3_L2", "title": "Resourcesat-2A LISS-III Level-2"},
                {"id": "EOS-04_SAR-MRS_SM", "title": "EOS-04 SAR MRS Soil Moisture"},
                {"id": "OTHER_UNKNOWN_COLLECTION", "title": "Unknown satellite collection"},
            ]
        }
        with patch.object(adapter, "_request", return_value=mock_resp):
            cols = adapter.get_collections()
            self.assertEqual(len(cols), 3)
            col_map = {c["collection_id"]: c for c in cols}
            self.assertTrue(col_map["ResourceSat-2A_LISS3_L2"]["supported_by_geopulse"])
            self.assertEqual(col_map["ResourceSat-2A_LISS3_L2"]["spatial_resolution_m"], 23.5)
            self.assertTrue(col_map["EOS-04_SAR-MRS_SM"]["supported_by_geopulse"])
            self.assertEqual(col_map["EOS-04_SAR-MRS_SM"]["spatial_resolution_m"], 500.0)
            self.assertFalse(col_map["OTHER_UNKNOWN_COLLECTION"]["supported_by_geopulse"])


class TestBhoonidhiFieldSearch(unittest.TestCase):
    """Criterion C & D: Field Scene Search & Downloadable Discovery."""

    def test_search_products_bbox_construction(self):
        adapter = IsroBhoonidhiAdapter()
        mock_resp = MagicMock()
        mock_resp.status_code = 200
        mock_resp.text = json.dumps({"features": []})
        mock_resp.json.return_value = {"features": []}

        with patch.object(adapter, "_request", return_value=mock_resp) as mock_req:
            adapter.search_products(
                min_lon=80.20, min_lat=13.06, max_lon=80.21, max_lat=13.07,
                collection="ResourceSat-2A_LISS3_L2", limit=5
            )
            mock_req.assert_called_once()
            args, kwargs = mock_req.call_args
            self.assertEqual(args[0], "POST")
            self.assertEqual(args[1], "/data/search")
            body = kwargs["json_body"]
            self.assertEqual(body["bbox"], [80.20, 13.06, 80.21, 13.07])
            self.assertEqual(body["collections"], ["ResourceSat-2A_LISS3_L2"])
            # Ensure intersects is NOT sent to STAC gateway to avoid APISIX empty response
            self.assertNotIn("intersects", body)

    def test_search_field_polygon_filtering(self):
        adapter = IsroBhoonidhiAdapter()
        # Mock two features: one inside polygon, one outside
        inside_feat = {
            "id": "INSIDE_PRODUCT_001",
            "collection": "ResourceSat-2A_LISS3_L2",
            "properties": {"Online": "Y", "datetime": "2026-11-29T00:00:00Z"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[80.201, 13.060], [80.211, 13.060], [80.211, 13.069], [80.201, 13.069], [80.201, 13.060]]],
            },
        }
        outside_feat = {
            "id": "OUTSIDE_PRODUCT_002",
            "collection": "ResourceSat-2A_LISS3_L2",
            "properties": {"Online": "Y", "datetime": "2026-11-29T00:00:00Z"},
            "geometry": {
                "type": "Polygon",
                "coordinates": [[[80.500, 13.500], [80.510, 13.500], [80.510, 13.510], [80.500, 13.510], [80.500, 13.500]]],
            },
        }
        mock_resp = MagicMock()
        mock_resp.text = json.dumps({"features": [inside_feat, outside_feat]})
        mock_resp.json.return_value = {"features": [inside_feat, outside_feat]}

        with patch.object(adapter, "_request", return_value=mock_resp):
            results = adapter.search_field(THIRUVERKADU_GEOJSON, collection="ResourceSat-2A_LISS3_L2")
            self.assertEqual(len(results), 1)
            self.assertEqual(results[0]["product_id"], "INSIDE_PRODUCT_001")
            self.assertTrue(results[0]["download_available"])
            self.assertFalse(results[0]["order_required"])

    def test_online_vs_offline_classification(self):
        adapter = IsroBhoonidhiAdapter()
        feat_online = {
            "id": "ONLINE_SCENE",
            "collection": "ResourceSat-2A_LISS3_L2",
            "properties": {"Online": "Y", "ItemStatus": "Available"},
        }
        feat_offline = {
            "id": "OFFLINE_SCENE",
            "collection": "ResourceSat-2A_LISS3_L2",
            "properties": {"Online": "N", "ItemStatus": "Order Required"},
        }
        p_on = adapter._feature_to_product(feat_online)
        self.assertTrue(p_on["download_available"])
        self.assertFalse(p_on["order_required"])

        p_off = adapter._feature_to_product(feat_offline)
        self.assertFalse(p_off["download_available"])
        self.assertTrue(p_off["order_required"])

        order_info = adapter.request_order("OFFLINE_SCENE", "ResourceSat-2A_LISS3_L2")
        self.assertEqual(order_info["status"], "ORDER_REQUIRED")
        self.assertTrue(order_info["order_required"])
        self.assertIn("bhoonidhi.nrsc.gov.in", order_info["portal_url"])


class TestBhoonidhiDownloadIntegrity(unittest.TestCase):
    """Criterion E: Download & Archive Integrity Verification."""

    def setUp(self):
        self.temp_dir = tempfile.mkdtemp(prefix="geopulse_test_bhoonidhi_")

    def tearDown(self):
        shutil.rmtree(self.temp_dir, ignore_errors=True)

    def _create_mock_archive(self, filename: str, include_bands: bool = True, corrupt_crc: bool = False) -> str:
        path = os.path.join(self.temp_dir, filename)
        with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            if include_bands:
                # Add dummy band tif files
                zf.writestr("BAND3.tif", b"II*\x00" + b"\x00" * 200)
                zf.writestr("BAND4.tif", b"II*\x00" + b"\x00" * 200)
                zf.writestr("BAND5.tif", b"II*\x00" + b"\x00" * 200)
                zf.writestr("BAND_META.txt", "DateOfPass=2026-11-29\nSensor=LISS-III\nSatID=RESOURCESAT-2A\n")
            else:
                zf.writestr("OTHER.txt", "No bands here")
        return path

    def test_archive_validation_valid(self):
        adapter = IsroBhoonidhiAdapter()
        path = self._create_mock_archive("valid_product.zip", include_bands=True)
        result = adapter._validate_archive(path, "valid_product", "ResourceSat-2A_LISS3_L2")
        self.assertEqual(result["status"], "DOWNLOADED_VERIFIED")
        self.assertTrue(result["integrity"]["zip_magic"])
        self.assertTrue(result["integrity"]["crc_checked"])
        self.assertTrue(result["integrity"]["required_entries_present"])
        self.assertEqual(result["metadata"]["Sensor"], "LISS-III")

    def test_archive_validation_missing_bands(self):
        adapter = IsroBhoonidhiAdapter()
        path = self._create_mock_archive("missing_bands.zip", include_bands=False)
        with self.assertRaises(ValueError) as ctx:
            adapter._validate_archive(path, "missing_bands", "ResourceSat-2A_LISS3_L2")
        self.assertIn("missing required entries", str(ctx.exception))

    def test_archive_validation_non_zip_file(self):
        adapter = IsroBhoonidhiAdapter()
        path = os.path.join(self.temp_dir, "fake.zip")
        with open(path, "wb") as f:
            f.write(b"NOT_A_ZIP_FILE_AT_ALL")
        with self.assertRaises(ValueError) as ctx:
            adapter._validate_archive(path, "fake", "ResourceSat-2A_LISS3_L2")
        self.assertIn("not a ZIP archive", str(ctx.exception))

    def test_duplicate_download_avoidance(self):
        adapter = IsroBhoonidhiAdapter()
        # Create a valid archive simulating an already-downloaded file
        prod_id = "TEST_DUP_PROD"
        archive_path = self._create_mock_archive(f"{prod_id}.zip", include_bands=True)
        # Pad file to exceed min_bytes
        with open(archive_path, "ab") as f:
            f.write(b"\x00" * 1000)

        # Call download_product with min_bytes=500
        result = adapter.download_product(prod_id, "ResourceSat-2A_LISS3_L2", self.temp_dir, min_bytes=500)
        self.assertEqual(result["status"], "DOWNLOADED_VERIFIED")
        self.assertTrue(result.get("reused_existing"))


class TestBhoonidhiRasterProcessing(unittest.TestCase):
    """Criterion F: Scientific Raster Processing & Index Derivation."""

    def test_real_downloaded_archive_raster_processing_if_available(self):
        real_zip = os.path.join(
            os.path.dirname(os.path.abspath(__file__)),
            "data", "bhoonidhi", "RA329NOV2026051776010200064PSANSTUC00GTDF.zip"
        )
        if not os.path.exists(real_zip):
            self.skipTest("Real downloaded archive not present on disk")

        result = BhoonidhiRasterService.process_product_zip(
            zip_path=real_zip,
            field_boundary_wkt=THIRUVERKADU_WKT,
            field_id=999,
            collection_id="ResourceSat-2A_LISS3_L2",
        )
        self.assertEqual(result["status"], "VERIFIED_REAL_RASTER")
        self.assertEqual(result["data_type"], "MEASURED_FROM_DOWNLOADED_PIXELS")

        stats = result["field_statistics"]
        self.assertGreater(stats["valid_pixels"], 100)
        self.assertIsNotNone(stats["ndvi"]["mean"])
        self.assertIsNotNone(stats["ndmi"]["mean"])

        # Check radiometric disclosure
        metrics = result["processing_metrics"]
        self.assertEqual(metrics["radiometry"], "DN_RATIO_UNCALIBRATED")
        self.assertFalse(metrics["surface_reflectance"])
        self.assertFalse(metrics["cloud_mask_applied"])

    def test_sar_soil_moisture_not_fabricated_in_raster_service(self):
        result = BhoonidhiRasterService.process_product_zip(
            zip_path="dummy.zip",
            field_boundary_wkt=THIRUVERKADU_WKT,
            field_id=1,
            collection_id="EOS-04_SAR-MRS_SM",
        )
        self.assertEqual(result["status"], "NOT_IMPLEMENTED")
        self.assertEqual(result["data_type"], "UNAVAILABLE")
        self.assertIsNone(result["field_statistics"]["ndvi"]["mean"])
        self.assertIn("No validated SAR soil-moisture retrieval model is implemented", result["reason"])

    def test_cache_saving_and_loading(self):
        mock_result = {
            "status": "VERIFIED_REAL_RASTER",
            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
            "collection_id": "ResourceSat-2A_LISS3_L2",
            "provenance": "Mock test provenance",
            "scene_metadata": {
                "product_id": "MOCK_PROD_123",
                "satellite": "Resourcesat-2A",
                "sensor": "LISS-III",
                "acquisition_date": "2026-11-29",
                "output_resolution_m": 23.5,
            },
            "field_statistics": {
                "field_id": 888,
                "ndvi": {"mean": 0.35, "crop_health_percentage": 35},
                "ndmi": {"mean": 0.15},
            },
        }
        BhoonidhiRasterService.save_cached_result(888, mock_result)
        loaded = BhoonidhiRasterService.load_cached_result(888, max_age_days=30)
        self.assertIsNotNone(loaded)
        self.assertTrue(loaded["is_cached"])
        self.assertEqual(loaded["scene_metadata"]["product_id"], "MOCK_PROD_123")

        # Test non-existent field returns None
        loaded_other = BhoonidhiRasterService.load_cached_result(9999999, max_age_days=30)
        self.assertIsNone(loaded_other)

        # Cleanup cache file
        cache_file = BhoonidhiRasterService.cache_path(888)
        if os.path.exists(cache_file):
            os.remove(cache_file)


class TestEOS04SARNonFabrication(unittest.TestCase):
    """EOS-04 SAR C-band Soil Moisture Retrieval & Anti-Fabrication."""

    def test_query_eos04_soil_moisture_never_fabricates_value(self):
        adapter = IsroBhoonidhiAdapter()
        res = adapter.query_eos04_soil_moisture(13.0610, 80.2020)
        self.assertIsNone(res["measured_value"], "SAR soil moisture must never be fabricated!")
        self.assertEqual(res["data_type"], "UNAVAILABLE")
        self.assertEqual(res["frequency_ghz"], 5.405)
        self.assertEqual(res["satellite"], "EOS-04 (RISAT-1A)")

    def test_calculate_agricultural_indices_sar_returns_not_implemented(self):
        adapter = IsroBhoonidhiAdapter()
        meta = {"sensor_type": "SYNTHETIC_APERTURE_RADAR_C_BAND", "sensor": "SAR-MRS"}
        res = adapter.calculate_agricultural_indices(meta)
        self.assertEqual(res["status"], "NOT_IMPLEMENTED")
        self.assertIsNone(res["ndvi"])
        self.assertIsNone(res["ndmi"])
        self.assertIsNone(res["soil_moisture"])
        self.assertEqual(res["data_type"], "UNAVAILABLE")

    def test_calculate_agricultural_indices_without_bands_returns_not_computed(self):
        adapter = IsroBhoonidhiAdapter()
        meta = {"sensor_type": "OPTICAL_MULTISPECTRAL", "sensor": "LISS-III"}
        res = adapter.calculate_agricultural_indices(meta, bands=None)
        self.assertEqual(res["status"], "NOT_COMPUTED")
        self.assertIsNone(res["ndvi"])
        self.assertIsNone(res["ndmi"])
        self.assertEqual(res["data_type"], "UNAVAILABLE")


class TestMultiSourceSatelliteCoordination(unittest.TestCase):
    """Multi-source evaluation: Copernicus + Bhoonidhi."""

    def test_service_evaluates_bhoonidhi_and_copernicus(self):
        service = MultiSourceSatelliteService()
        self.assertIsNotNone(service.bhoonidhi_adapter)
        self.assertIsNotNone(service.copernicus_adapter)

    def test_provider_status_reporting(self):
        service = MultiSourceSatelliteService()
        res = service.evaluate_field_observations(
            min_lon=80.2020,
            min_lat=13.0610,
            max_lon=80.2100,
            max_lat=13.0680,
            field_id=1,
            field_boundary_wkt=THIRUVERKADU_WKT,
            field_boundary_geojson=THIRUVERKADU_GEOJSON,
        )
        self.assertIn("provider_statuses", res)
        self.assertIn("ISRO_BHOONIDHI", res["provider_statuses"])
        self.assertIn("COPERNICUS_ESA", res["provider_statuses"])
        self.assertIn("selected_observation", res)
        self.assertIn("multi_source_guarantee", res)


class TestBhoonidhiFastAPIEndpoints(unittest.TestCase):
    """FastAPI Endpoints Verification & Database Persistence."""

    @classmethod
    def setUpClass(cls):
        from fastapi.testclient import TestClient
        from main import app
        cls.client = TestClient(app)

    def test_get_isro_status_endpoint(self):
        resp = self.client.get("/api/v1/adapters/isro?lat=13.0610&lon=80.2020")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertIn("isro_provider_status", data)
        self.assertIn("eos04_sar_sample", data)
        self.assertIsNone(data["eos04_sar_sample"]["measured_value"])

    def test_list_bhoonidhi_collections_endpoint(self):
        resp = self.client.get("/api/v1/satellite/bhoonidhi/collections")
        self.assertEqual(resp.status_code, 200)
        data = resp.json()
        self.assertEqual(data["provider"], "ISRO / NRSC Bhoonidhi")
        self.assertIsInstance(data["collections"], list)

    def test_order_bhoonidhi_product_requires_auth(self):
        resp = self.client.post("/api/v1/satellite/bhoonidhi/order?product_id=TEST&collection=ResourceSat-2A_LISS3_L2")
        # Should require authentication (401)
        self.assertEqual(resp.status_code, 401)

    def test_search_bhoonidhi_requires_auth(self):
        resp = self.client.post("/api/v1/satellite/bhoonidhi/search?field_id=1")
        self.assertEqual(resp.status_code, 401)


if __name__ == "__main__":
    unittest.main()
