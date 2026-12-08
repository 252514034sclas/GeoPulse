"""Offline Sentinel-2 regressions for fields with no usable pixels."""

import io
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

import httpx
import numpy as np
import tifffile
from shapely.geometry import box

from services.raster_processing_service import RasterProcessingService


class TestSentinelRasterPixelCoverage(unittest.TestCase):
    # 10 m raster, first pixel center near (80.08 E, 13.56 N) in UTM 44N.
    ORIGIN = {"origin_x": 400453.5, "origin_y": 1499257.75}
    VALID_FIELD = box(80.07998, 13.55998, 80.08002, 13.56002).wkt
    MISSED_CENTER = box(80.080028, 13.559998, 80.080032, 13.560002).wkt
    OUTSIDE_TILE = box(80.07978, 13.55998, 80.07982, 13.56002).wkt

    def setUp(self) -> None:
        cache = tempfile.TemporaryDirectory()
        self.addCleanup(cache.cleanup)
        self.cache_file = Path(cache.name) / "real_raster_results_field_42.json"
        patcher = patch.object(RasterProcessingService, "CACHE_DIR", cache.name)
        patcher.start()
        self.addCleanup(patcher.stop)

    @staticmethod
    def bands(red: int = 1000, nir: int = 3000, scl: int = 4) -> dict[str, np.ndarray]:
        return {
            "B04": np.full((512, 512), red, dtype=np.uint16),
            "B08": np.full((512, 512), nir, dtype=np.uint16),
            "B11": np.full((512, 512), 2000, dtype=np.uint16),
            "SCL": np.full((512, 512), scl, dtype=np.uint8),
        }

    def assert_unavailable(
        self, result: dict, *, field_pixels: int, cloud_pixels: int = 0
    ) -> None:
        self.assertEqual(result["status"], "UNAVAILABLE")
        self.assertIn("Insufficient valid", result["reason"])
        self.assertFalse(result["is_cached"])
        stats = result["field_statistics"]
        self.assertEqual(stats["field_id"], 42)
        self.assertEqual(stats["total_pixels_in_boundary"], field_pixels)
        self.assertEqual(stats["valid_clear_pixels"], 0)
        self.assertEqual(stats["cloud_pixels"], cloud_pixels)
        self.assertIsNone(stats["ndvi"]["mean"])
        self.assertIsNone(stats["ndmi"]["mean"])
        self.assertFalse(self.cache_file.exists())

    def test_empty_masks_with_band_arrays(self) -> None:
        cases = (
            ("sub-pixel polygon misses the center", self.MISSED_CENTER, {}, 0, 0),
            ("polygon outside tile", self.OUTSIDE_TILE, {}, 0, 0),
            ("all cloud", self.VALID_FIELD, {"scl": 8}, 1, 1),
            ("red nodata", self.VALID_FIELD, {"red": 0}, 1, 0),
            ("nir nodata", self.VALID_FIELD, {"nir": 0}, 1, 0),
        )
        for name, boundary, options, field_pixels, cloud_pixels in cases:
            with self.subTest(name=name):
                data = self.bands(**options)
                with (
                    patch("services.raster_processing_service.httpx.Client"),
                    patch.object(
                        RasterProcessingService,
                        "_fetch_band_tile",
                        side_effect=[(array, self.ORIGIN) for array in data.values()],
                    ),
                ):
                    result = RasterProcessingService.process_field_raster(
                        field_id=42, boundary_wkt=boundary
                    )
                self.assert_unavailable(
                    result, field_pixels=field_pixels, cloud_pixels=cloud_pixels
                )

    def geotiff_bytes(self, band: np.ndarray, scale: int) -> bytes:
        tags = [
            (33550, "d", 3, (scale, scale, 0), False),  # ModelPixelScaleTag
            (
                33922, "d", 6,
                (0, 0, 0, self.ORIGIN["origin_x"], self.ORIGIN["origin_y"], 0),
                False,
            ),  # ModelTiepointTag
        ]
        data = io.BytesIO()
        tifffile.imwrite(
            data, band, tile=(512, 512), compression="deflate", metadata=None,
            extratags=tags,
        )
        return data.getvalue()

    def run_geotiff_path(self, **band_values: int) -> dict:
        files = {
            name: self.geotiff_bytes(band, 10 if name in {"B04", "B08"} else 20)
            for name, band in self.bands(**band_values).items()
        }
        requested_tiles = []

        def respond(request: httpx.Request) -> httpx.Response:
            if request.url.path.endswith("/sign"):
                name = next(name for name in files if f"_{name}_" in request.url.params["href"])
                return httpx.Response(200, json={"href": f"https://fixture.invalid/{name}"})
            self.assertEqual(request.url.host, "fixture.invalid")
            name = request.url.path.lstrip("/")
            start, end = map(int, request.headers["Range"].removeprefix("bytes=").split("-"))
            if start > 0:
                requested_tiles.append(name)
            return httpx.Response(206, content=files[name][start:end + 1])

        client = httpx.Client(transport=httpx.MockTransport(respond))
        with patch("services.raster_processing_service.httpx.Client", return_value=client):
            result = RasterProcessingService.process_field_raster(
                field_id=42, boundary_wkt=self.VALID_FIELD
            )
        self.assertEqual(requested_tiles, ["B04", "B08", "B11", "SCL"])
        return result

    def test_synthetic_geotiff_nodata(self) -> None:
        self.assert_unavailable(self.run_geotiff_path(red=0), field_pixels=1)

    def test_synthetic_geotiff_valid_control(self) -> None:
        result = self.run_geotiff_path()
        self.assertEqual(result["status"], "VERIFIED_REAL_RASTER")
        stats = result["field_statistics"]
        self.assertEqual(stats["valid_clear_pixels"], 1)
        self.assertAlmostEqual(stats["ndvi"]["mean"], 0.5, places=4)
        self.assertAlmostEqual(stats["ndmi"]["mean"], 0.2, places=4)
        self.assertTrue(self.cache_file.is_file())


if __name__ == "__main__":
    unittest.main()
