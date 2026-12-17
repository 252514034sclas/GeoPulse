"""Offline Sentinel-2 raster windowing & pixel-coverage edge-case regressions."""

import io
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import tifffile
from shapely.geometry import Polygon, box

os.environ.setdefault("SECRET_KEY", "geopulse-ci-test-only-random-signing-secret-2026")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from services.raster_processing_service import RasterProcessingService, latlon_to_utm


def _utm_bbox_to_wkt(min_x: float, min_y: float, max_x: float, max_y: float) -> str:
    """Invert simple UTM 44N offsets around Tamil Nadu into a clean WGS84 WKT box for tests."""
    # Exact inverse using known origin near 13.56 N, 80.08 E
    ref_lat, ref_lon = 13.56, 80.08
    ref_x, ref_y, _ = latlon_to_utm(ref_lat, ref_lon, zone=44)
    # Linear local meter-to-degree scale around 13.56 N (~110574 m/deg lat, ~108200 m/deg lon)
    m_per_deg_lat = 110640.0
    m_per_deg_lon = 108290.0
    w = ref_lon + (min_x - ref_x) / m_per_deg_lon
    e = ref_lon + (max_x - ref_x) / m_per_deg_lon
    s = ref_lat + (min_y - ref_y) / m_per_deg_lat
    n = ref_lat + (max_y - ref_y) / m_per_deg_lat
    return box(w, s, e, n).wkt


class TestSentinelRasterPixelCoverage(unittest.TestCase):
    """Verify sub-pixel, sliver, outside-tile, cloud, and nodata Sentinel-2 edge cases offline."""

    REF_X, REF_Y, _ = latlon_to_utm(13.56, 80.08, zone=44)
    # 512x512 10m raster window covering [REF_X-2560..REF_X+2560, REF_Y-2560..REF_Y+2560]
    ORIGIN_10M = {"origin_x": REF_X - 2560.0, "origin_y": REF_Y + 2560.0, "scale_x": 10.0, "scale_y": 10.0}
    ORIGIN_20M = {"origin_x": REF_X - 2560.0, "origin_y": REF_Y + 2560.0, "scale_x": 20.0, "scale_y": 20.0}

    # 50m x 50m valid farmland box centered inside tile (~25 10m pixels, >= 10 clear threshold)
    VALID_FIELD = _utm_bbox_to_wkt(REF_X - 25.0, REF_Y - 25.0, REF_X + 25.0, REF_Y + 25.0)
    # Tiny 2m x 2m sub-pixel sliver sitting between 10m pixel centers (REF_X+0.1..REF_X+2.1)
    SUBPIXEL_SLIVER = _utm_bbox_to_wkt(REF_X + 0.1, REF_Y + 0.1, REF_X + 2.1, REF_Y + 2.1)
    # Thin 1m wide sliver polygon spanning 3m in length
    SLIVER_POLYGON = _utm_bbox_to_wkt(REF_X + 0.2, REF_Y + 0.2, REF_X + 1.2, REF_Y + 3.2)
    # Polygon completely outside raster footprint
    OUTSIDE_TILE = _utm_bbox_to_wkt(REF_X - 9000.0, REF_Y - 9000.0, REF_X - 8900.0, REF_Y - 8900.0)
    # Small 25m x 25m plot (~4-6 pixels < 10 clear pixels threshold)
    INSUFFICIENT_PIXELS_FIELD = _utm_bbox_to_wkt(REF_X - 12.0, REF_Y - 12.0, REF_X + 12.0, REF_Y + 12.0)

    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.cache_dir = Path(tmp.name)
        patcher = patch.object(RasterProcessingService, "CACHE_DIR", str(self.cache_dir))
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def _fake_stac_features():
        return [{
            "id": "S2A_MSIL2A_20261201T050651_R019_T44PMV_20261201T081000",
            "properties": {
                "datetime": "2026-12-01T05:06:51Z",
                "eo:cloud_cover": 2.0,
                "proj:epsg": 32644,
                "s2:processing_baseline": "04.00",
                "platform": "Sentinel-2A",
            },
            "assets": {
                "B04": {"href": "https://fixture.invalid/B04"},
                "B08": {"href": "https://fixture.invalid/B08"},
                "B11": {"href": "https://fixture.invalid/B11"},
                "SCL": {"href": "https://fixture.invalid/SCL"},
            },
        }]

    @staticmethod
    def _bands(red: int = 2000, nir: int = 4000, swir: int = 3000, scl: int = 4) -> dict[str, np.ndarray]:
        # Processing baseline 04.00 adds +1000 DN offset:
        # red=2000 -> refl=0.1, nir=4000 -> refl=0.3, swir=3000 -> refl=0.2
        # => NDVI = (0.3-0.1)/(0.3+0.1) = 0.50, NDMI = (0.3-0.2)/(0.3+0.2) = 0.20
        return {
            "SCL": np.full((256, 256), scl, dtype=np.uint8),
            "B04": np.full((512, 512), red, dtype=np.uint16),
            "B08": np.full((512, 512), nir, dtype=np.uint16),
            "B11": np.full((256, 256), swir, dtype=np.uint16),
        }

    def test_empty_and_occluded_edge_cases_never_cache_or_fabricate(self) -> None:
        cases = (
            ("sub-pixel sliver misses pixel centers", self.SUBPIXEL_SLIVER, {}),
            ("thin sliver polygon", self.SLIVER_POLYGON, {}),
            ("polygon outside raster footprint", self.OUTSIDE_TILE, {}),
            ("below 10-pixel minimum threshold", self.INSUFFICIENT_PIXELS_FIELD, {}),
            ("all cloud SCL=8", self.VALID_FIELD, {"scl": 8}),
            ("nodata B04=0", self.VALID_FIELD, {"red": 0}),
            ("nodata B08=0", self.VALID_FIELD, {"nir": 0}),
        )
        for name, wkt_poly, opts in cases:
            with self.subTest(case=name):
                bands = self._bands(**opts)
                seq = [
                    (bands["SCL"], dict(self.ORIGIN_20M)),
                    (bands["B04"], dict(self.ORIGIN_10M)),
                    (bands["B08"], dict(self.ORIGIN_10M)),
                    (bands["B11"], dict(self.ORIGIN_20M)),
                ]
                with (
                    patch.object(RasterProcessingService, "_get_sas_token", return_value="sas"),
                    patch.object(RasterProcessingService, "_search_stac_candidates", return_value=self._fake_stac_features()),
                    patch.object(RasterProcessingService, "_fetch_band_window", side_effect=seq),
                ):
                    result = RasterProcessingService.process_field_raster(
                        field_id=42,
                        boundary_wkt=wkt_poly,
                    )
                self.assertEqual(result["status"], "UNAVAILABLE")
                self.assertEqual(result["data_type"], "UNAVAILABLE")
                self.assertFalse(Path(RasterProcessingService.cache_path(42)).exists())

    @staticmethod
    def _geotiff_bytes(arr: np.ndarray, scale: float, origin_x: float, origin_y: float) -> bytes:
        tags = [
            (33550, "d", 3, (scale, scale, 0.0), False),
            (33922, "d", 6, (0.0, 0.0, 0.0, origin_x, origin_y, 0.0), False),
        ]
        buf = io.BytesIO()
        tifffile.imwrite(buf, arr, tile=(256, 256), compression="deflate", metadata=None, extratags=tags)
        return buf.getvalue()

    def test_synthetic_deflate_geotiff_valid_control_roundtrip(self) -> None:
        bands = self._bands()
        files = {
            "SCL": self._geotiff_bytes(bands["SCL"], 20.0, self.ORIGIN_20M["origin_x"], self.ORIGIN_20M["origin_y"]),
            "B04": self._geotiff_bytes(bands["B04"], 10.0, self.ORIGIN_10M["origin_x"], self.ORIGIN_10M["origin_y"]),
            "B08": self._geotiff_bytes(bands["B08"], 10.0, self.ORIGIN_10M["origin_x"], self.ORIGIN_10M["origin_y"]),
            "B11": self._geotiff_bytes(bands["B11"], 20.0, self.ORIGIN_20M["origin_x"], self.ORIGIN_20M["origin_y"]),
        }

        def respond(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/sign"):
                return httpx.Response(200, json={"href": request.url.params["href"]})
            band_name = request.url.path.lstrip("/")
            if "Range" in request.headers:
                start_s, end_s = request.headers["Range"].removeprefix("bytes=").split("-")
                chunk = files[band_name][int(start_s):int(end_s) + 1]
                return httpx.Response(206, content=chunk)
            return httpx.Response(200, content=files[band_name])

        mock_client = httpx.Client(transport=httpx.MockTransport(respond))
        with (
            patch("services.raster_processing_service.httpx.Client", return_value=mock_client),
            patch.object(RasterProcessingService, "_get_sas_token", return_value=""),
            patch.object(RasterProcessingService, "_search_stac_candidates", return_value=self._fake_stac_features()),
        ):
            result = RasterProcessingService.process_field_raster(
                field_id=42,
                boundary_wkt=self.VALID_FIELD,
            )

        self.assertEqual(result["status"], "VERIFIED_REAL_RASTER")
        stats = result["field_statistics"]
        self.assertGreaterEqual(stats["valid_clear_pixels"], 10)
        self.assertAlmostEqual(stats["ndvi"]["mean"], 0.50, places=3)
        self.assertAlmostEqual(stats["ndmi"]["mean"], 0.20, places=3)
        self.assertTrue(Path(RasterProcessingService.cache_path(42)).is_file())


if __name__ == "__main__":
    unittest.main()
