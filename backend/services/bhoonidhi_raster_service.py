"""
Real raster processing for ISRO Bhoonidhi Resourcesat LISS-III products.

The Bhoonidhi ``*_LISS3_L2`` archive contains four 10-bit GeoTIFF bands
(BAND2 Green, BAND3 Red, BAND4 NIR, BAND5 SWIR) in UTM projection. This module:

* reads only the window covering the field polygon (memory-mapped GeoTIFF),
* masks zero-valued fill pixels and pixels outside the polygon,
* computes NDVI/NDMI from the DN ratios,
* reports the radiometric basis honestly (the product metadata does not carry
  surface-reflectance gain/offset, and no cloud/SCL band is supplied).

It never invents a cloud mask or a soil-moisture value.
"""

import json
import logging
import math
import os
import tempfile
import zipfile
from datetime import datetime, timezone
from typing import Any, Dict, Optional, Tuple

import numpy as np
import tifffile
from shapely import contains_xy
from shapely.geometry import Polygon
from shapely import wkt as shapely_wkt

logger = logging.getLogger("geopulse.bhoonidhi.raster")

DATA_ROOT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "data", "bhoonidhi")
CACHE_DIR = os.path.join(DATA_ROOT, "cache")

LISS3_COLLECTIONS = {"ResourceSat-2_LISS3_L2", "ResourceSat-2A_LISS3_L2"}
SAR_COLLECTIONS = {"EOS-04_SAR-MRS_L2A", "EOS-04_SAR-MRS_L2B", "EOS-04_SAR-MRS_SM"}

# LISS-III L2 GEOREF products are 10-bit DN stored in uint16 containers.
LISS3_MAX_DN = 1023
DEFAULT_MIN_VALID_PIXELS = 10
DEFAULT_CACHE_MAX_AGE_DAYS = 30


def _latlon_to_utm(lat: float, lon: float, zone: int) -> Tuple[float, float]:
    """WGS84 -> UTM forward projection (general zone, northern hemisphere)."""
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = 2 * f - f ** 2
    e_prime2 = e2 / (1 - e2)
    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    lon0_rad = math.radians(zone * 6 - 183)

    k0 = 0.9996
    n = a / math.sqrt(1 - e2 * math.sin(lat_rad) ** 2)
    t = math.tan(lat_rad) ** 2
    c = e_prime2 * math.cos(lat_rad) ** 2
    a_term = (lon_rad - lon0_rad) * math.cos(lat_rad)

    m = a * (
        (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat_rad
        - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * lat_rad)
        + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * lat_rad)
        - (35 * e2 ** 3 / 3072) * math.sin(6 * lat_rad)
    )

    easting = k0 * n * (
        a_term
        + (1 - t + c) * a_term ** 3 / 6
        + (5 - 18 * t + t ** 2 + 72 * c - 58 * e_prime2) * a_term ** 5 / 120
    ) + 500000.0
    northing = k0 * (
        m
        + n * math.tan(lat_rad) * (
            a_term ** 2 / 2
            + (5 - t + 9 * c + 4 * c ** 2) * a_term ** 4 / 24
            + (61 - 58 * t + t ** 2 + 600 * c - 330 * e_prime2) * a_term ** 6 / 720
        )
    )
    return easting, northing


def _parse_meta(text: str) -> Dict[str, str]:
    out: Dict[str, str] = {}
    for line in text.splitlines():
        if "=" not in line:
            continue
        key, value = line.split("=", 1)
        key, value = key.strip(), value.strip()
        if key:
            out[key] = value
    return out


def _parse_meta_float(meta: Dict[str, str], key: str) -> Optional[float]:
    try:
        return float(str(meta[key]).strip())
    except (KeyError, TypeError, ValueError):
        return None


class BhoonidhiRasterService:
    """Process verified Online=Y Bhoonidhi archives into field-level statistics."""

    # ------------------------------------------------------------------
    # GeoTIFF helpers
    # ------------------------------------------------------------------
    @staticmethod
    def _geo_info(page: Any) -> Dict[str, Any]:
        scale_tag = page.tags.get("ModelPixelScaleTag")
        tie_tag = page.tags.get("ModelTiepointTag")
        if scale_tag is None or tie_tag is None:
            raise ValueError("GeoTIFF is missing ModelPixelScaleTag/ModelTiepointTag")

        scale = tuple(float(v) for v in scale_tag.value)
        tie = tuple(float(v) for v in tie_tag.value)

        epsg = None
        geokeys = page.tags.get("GeoKeyDirectoryTag")
        if geokeys is not None:
            values = list(geokeys.value)
            for i in range(4, len(values), 4):
                key_id, loc, count, value = values[i : i + 4]
                if key_id == 3072 and loc == 0 and count == 1:
                    epsg = int(value)
                    break

        zone = None
        if epsg and 32600 <= epsg <= 32699:
            zone = epsg - 32600
        elif epsg and 32700 <= epsg <= 32799:
            zone = epsg - 32700

        return {
            "origin_x": tie[3],
            "origin_y": tie[4],
            "scale_x": scale[0],
            "scale_y": scale[1],
            "epsg": epsg,
            "utm_zone": zone,
            "shape": tuple(int(v) for v in page.shape),
        }

    @staticmethod
    def _read_band_window(path: str, row_min: int, row_max: int, col_min: int, col_max: int) -> np.ndarray:
        try:
            arr = tifffile.memmap(path)
            return np.asarray(arr[row_min:row_max, col_min:col_max])
        except Exception:
            with tifffile.TiffFile(path) as tif:
                return np.asarray(tif.pages[0].asarray()[row_min:row_max, col_min:col_max])

    # ------------------------------------------------------------------
    # Public entry points
    # ------------------------------------------------------------------
    @classmethod
    def process_product_zip(
        cls,
        zip_path: str,
        field_boundary_wkt: str,
        field_id: int,
        collection_id: str,
        product_metadata: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        if collection_id in SAR_COLLECTIONS:
            return cls._unavailable(
                field_id=field_id,
                collection_id=collection_id,
                reason=(
                    "No validated SAR soil-moisture retrieval model is implemented. "
                    "The scene is catalogued, but GeoPulse does not fabricate a moisture value."
                ),
                status="NOT_IMPLEMENTED",
            )
        if collection_id not in LISS3_COLLECTIONS:
            return cls._unavailable(
                field_id=field_id,
                collection_id=collection_id,
                reason=f"Raster processing is not implemented for collection {collection_id}.",
                status="NOT_IMPLEMENTED",
            )

        try:
            poly_geo = shapely_wkt.loads(field_boundary_wkt)
        except Exception as exc:
            return cls._unavailable(field_id=field_id, collection_id=collection_id, reason=f"Invalid field boundary: {exc}")

        with tempfile.TemporaryDirectory(prefix="geopulse_bhoonidhi_") as tmp:
            extracted = cls._extract_bands(zip_path, tmp)
            meta = cls._read_meta(zip_path)
            if product_metadata:
                meta = {**product_metadata, **meta}

            result = cls._process_liss3(extracted, poly_geo, field_id, collection_id, meta)
            if result.get("status") == "VERIFIED_REAL_RASTER":
                cls.save_cached_result(field_id, result)
            return result

    @classmethod
    def _extract_bands(cls, zip_path: str, dest_dir: str) -> Dict[str, str]:
        wanted = {"BAND3.tif": "red", "BAND4.tif": "nir", "BAND5.tif": "swir"}
        found: Dict[str, str] = {}
        with zipfile.ZipFile(zip_path) as archive:
            for name in archive.namelist():
                base = os.path.basename(name)
                if base in wanted:
                    target = os.path.join(dest_dir, base)
                    with archive.open(name) as src, open(target, "wb") as dst:
                        while True:
                            chunk = src.read(1024 * 1024)
                            if not chunk:
                                break
                            dst.write(chunk)
                    found[wanted[base]] = target
        missing = [k for k in ("red", "nir", "swir") if k not in found]
        if missing:
            raise ValueError(f"Archive is missing required LISS-III bands: {missing}")
        return found

    @classmethod
    def _read_meta(cls, zip_path: str) -> Dict[str, Any]:
        with zipfile.ZipFile(zip_path) as archive:
            for name in archive.namelist():
                if name.endswith(".meta") or name.endswith("BAND_META.txt"):
                    try:
                        return _parse_meta(archive.read(name).decode("utf-8", "replace"))
                    except Exception:
                        continue
        return {}

    # ------------------------------------------------------------------
    # LISS-III processing
    # ------------------------------------------------------------------
    @classmethod
    def _process_liss3(
        cls,
        bands: Dict[str, str],
        poly_geo: Polygon,
        field_id: int,
        collection_id: str,
        meta: Dict[str, Any],
    ) -> Dict[str, Any]:
        with tifffile.TiffFile(bands["red"]) as tif:
            geo = cls._geo_info(tif.pages[0])

        zone = geo.get("utm_zone")
        if not zone:
            # Bhoonidhi LISS-III over India is UTM 44N; only use this when the
            # GeoTIFF does not advertise a projected CRS.
            zone = 44

        utm_coords = [_latlon_to_utm(lat, lon, zone) for lon, lat in poly_geo.exterior.coords]
        poly_utm = Polygon(utm_coords)
        if not poly_utm.is_valid:
            poly_utm = poly_utm.buffer(0)
        if poly_utm.is_empty:
            return cls._unavailable(field_id=field_id, collection_id=collection_id, reason="Field polygon is empty after projection.")

        min_x, min_y, max_x, max_y = poly_utm.bounds
        rows, cols = geo["shape"]
        sx, sy = geo["scale_x"], geo["scale_y"]
        origin_x, origin_y = geo["origin_x"], geo["origin_y"]

        col_min = max(0, int(math.floor((min_x - origin_x) / sx)))
        col_max = min(cols, int(math.ceil((max_x - origin_x) / sx)))
        row_min = max(0, int(math.floor((origin_y - max_y) / sy)))
        row_max = min(rows, int(math.ceil((origin_y - min_y) / sy)))

        if col_min >= col_max or row_min >= row_max:
            return cls._unavailable(
                field_id=field_id,
                collection_id=collection_id,
                reason="Field polygon does not overlap this product footprint.",
                extra={"product_footprint_epsg": geo.get("epsg")},
            )

        red = cls._read_band_window(bands["red"], row_min, row_max, col_min, col_max).astype(np.float64)
        nir = cls._read_band_window(bands["nir"], row_min, row_max, col_min, col_max).astype(np.float64)
        swir = cls._read_band_window(bands["swir"], row_min, row_max, col_min, col_max).astype(np.float64)

        height, width = red.shape
        xs = origin_x + (np.arange(col_min, col_max) + 0.5) * sx
        ys = origin_y - (np.arange(row_min, row_max) + 0.5) * sy
        xx, yy = np.meshgrid(xs, ys)

        field_mask = contains_xy(poly_utm, xx, yy)
        fill_mask = (red <= 0) | (nir <= 0) | (swir <= 0)
        saturated = (red >= LISS3_MAX_DN) | (nir >= LISS3_MAX_DN) | (swir >= LISS3_MAX_DN)
        valid = field_mask & ~fill_mask & ~saturated

        field_pixels = int(field_mask.sum())
        valid_pixels = int(valid.sum())
        if valid_pixels < DEFAULT_MIN_VALID_PIXELS:
            return cls._unavailable(
                field_id=field_id,
                collection_id=collection_id,
                reason=(
                    "Insufficient valid non-zero, non-saturated pixels inside the field polygon "
                    f"({valid_pixels} valid of {field_pixels} field pixels)."
                ),
                extra={"valid_pixels": valid_pixels, "field_pixels": field_pixels},
            )

        red_v = red[valid]
        nir_v = nir[valid]
        swir_v = swir[valid]

        # DN ratios. A common multiplicative gain cancels in NDVI/NDMI, but the
        # product metadata does not provide surface-reflectance calibration or
        # an atmospheric correction, so the result is explicitly labelled.
        ndvi = (nir_v - red_v) / np.maximum(nir_v + red_v, 1e-9)
        ndmi = (nir_v - swir_v) / np.maximum(nir_v + swir_v, 1e-9)

        mean_ndvi = float(np.mean(ndvi))
        mean_ndmi = float(np.mean(ndmi))
        crop_health_pct = int(round(max(0.0, min(100.0, mean_ndvi * 100.0))))

        return {
            "status": "VERIFIED_REAL_RASTER",
            "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
            "field_id": field_id,
            "collection_id": collection_id,
            "scene_metadata": {
                "product_id": meta.get("OTSProductID") or meta.get("product_id"),
                "satellite": meta.get("SatID"),
                "sensor": meta.get("Sensor"),
                "acquisition_date": meta.get("DateOfPass"),
                "processing_level": meta.get("ProcessingLevel"),
                "product_type": meta.get("ProdType"),
                "path": meta.get("Path"),
                "row": meta.get("Row"),
                "bits_per_pixel": meta.get("BitsPerPixel"),
                "bytes_per_pixel": meta.get("BytesPerPixel"),
                "output_resolution_m": _parse_meta_float(meta, "OutputResolutionAcross"),
                "projection": meta.get("MapProjection"),
                "datum": meta.get("Datum"),
                "epsg": geo.get("epsg"),
                "utm_zone": zone,
                "provider": "ISRO / NRSC Bhoonidhi",
            },
            "field_statistics": {
                "field_id": field_id,
                "field_pixels": field_pixels,
                "valid_pixels": valid_pixels,
                "fill_pixels": int((field_mask & fill_mask).sum()),
                "saturated_pixels": int((field_mask & saturated).sum()),
                "ndvi": {
                    "mean": round(mean_ndvi, 4),
                    "min": round(float(np.min(ndvi)), 4),
                    "max": round(float(np.max(ndvi)), 4),
                    "std": round(float(np.std(ndvi)), 4),
                    "crop_health_percentage": crop_health_pct,
                    "derived": True,
                },
                "ndmi": {
                    "mean": round(mean_ndmi, 4),
                    "min": round(float(np.min(ndmi)), 4),
                    "max": round(float(np.max(ndmi)), 4),
                    "std": round(float(np.std(ndmi)), 4),
                    "derived": True,
                },
            },
            "processing_metrics": {
                "pixel_sampling_method": "Exact polygon clip on memory-mapped GeoTIFF window",
                "radiometry": "DN_RATIO_UNCALIBRATED",
                "surface_reflectance": False,
                "dn_max": LISS3_MAX_DN,
                "cloud_mask_applied": False,
                "cloud_cover_pct": None,
                "cloud_cover_source": "NOT_PROVIDED_IN_PRODUCT",
                "atmospheric_correction": "NOT_AVAILABLE_IN_PRODUCT_METADATA",
                "caveats": [
                    "LISS-III L2 GEOREF DN values are not surface reflectance; NDVI/NDMI are DN-ratio indices.",
                    "The product does not include a cloud/SCL band, so no cloud mask was applied and cloud cover is unknown.",
                    "Zero-valued pixels are treated as product fill and excluded.",
                    "Saturated pixels at the 10-bit ceiling are excluded.",
                ],
            },
            "provenance": (
                "ISRO / NRSC Bhoonidhi Resourcesat LISS-III product "
                f"{meta.get('OTSProductID') or meta.get('product_id') or 'unknown'}; "
                "indices computed by GeoPulse from downloaded pixels."
            ),
            "is_cached": False,
        }

    # ------------------------------------------------------------------
    # Cache (field-specific + freshness validated)
    # ------------------------------------------------------------------
    @staticmethod
    def cache_path(field_id: int) -> str:
        return os.path.join(CACHE_DIR, f"bhoonidhi_raster_field_{int(field_id)}.json")

    @classmethod
    def save_cached_result(cls, field_id: int, result: Dict[str, Any]) -> None:
        os.makedirs(CACHE_DIR, exist_ok=True)
        payload = dict(result)
        payload["cache_metadata"] = {
            "field_id": int(field_id),
            "cached_at": datetime.now(timezone.utc).isoformat(),
        }
        with open(cls.cache_path(field_id), "w", encoding="utf-8") as handle:
            json.dump(payload, handle, indent=2)

    @classmethod
    def load_cached_result(
        cls,
        field_id: int,
        max_age_days: int = DEFAULT_CACHE_MAX_AGE_DAYS,
    ) -> Optional[Dict[str, Any]]:
        path = cls.cache_path(field_id)
        if not os.path.exists(path):
            return None
        try:
            with open(path, "r", encoding="utf-8") as handle:
                result = json.load(handle)
        except Exception as exc:
            logger.warning("Unable to read Bhoonidhi raster cache for field %s: %s", field_id, exc)
            return None

        if result.get("status") != "VERIFIED_REAL_RASTER":
            return None
        if int((result.get("field_statistics") or {}).get("field_id", -1)) != int(field_id):
            logger.warning("Bhoonidhi raster cache field mismatch; refusing to use it.")
            return None

        cached_at = (result.get("cache_metadata") or {}).get("cached_at")
        if not cached_at:
            return None
        try:
            cached_dt = datetime.fromisoformat(cached_at.replace("Z", "+00:00"))
            if cached_dt.tzinfo is None:
                cached_dt = cached_dt.replace(tzinfo=timezone.utc)
            age_days = (datetime.now(timezone.utc) - cached_dt).total_seconds() / 86400.0
        except Exception:
            return None
        if age_days > max_age_days:
            logger.info("Bhoonidhi raster cache for field %s is %.1f days old; treating as stale.", field_id, age_days)
            return None

        result = dict(result)
        result["is_cached"] = True
        result["cache_age_days"] = round(age_days, 2)
        return result

    # ------------------------------------------------------------------
    # Unavailable payload
    # ------------------------------------------------------------------
    @staticmethod
    def _unavailable(
        field_id: int,
        collection_id: str,
        reason: str,
        status: str = "UNAVAILABLE",
        extra: Optional[Dict[str, Any]] = None,
    ) -> Dict[str, Any]:
        payload: Dict[str, Any] = {
            "status": status,
            "data_type": "UNAVAILABLE",
            "field_id": field_id,
            "collection_id": collection_id,
            "reason": reason,
            "field_statistics": {
                "field_id": field_id,
                "ndvi": {"mean": None, "derived": False},
                "ndmi": {"mean": None, "derived": False},
            },
            "processing_metrics": {
                "cloud_mask_applied": False,
                "cloud_cover_pct": None,
                "cloud_cover_source": "NOT_PROVIDED_IN_PRODUCT",
            },
            "provenance": f"ISRO / NRSC Bhoonidhi collection {collection_id}; no pixel-level index produced.",
            "is_cached": False,
        }
        if extra:
            payload.update(extra)
        return payload
