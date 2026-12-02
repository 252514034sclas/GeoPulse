import os
import sys
import math
import zlib
import io
import time
import json
import logging
from datetime import datetime, timedelta, timezone
from typing import Dict, Any, List, Optional, Tuple
import httpx
import numpy as np
from shapely.geometry import Polygon, Point
from shapely import contains_xy, wkt
import tifffile

logger = logging.getLogger("geopulse.raster")

PLANETARY_COMPUTER_STAC_URL = "https://planetarycomputer.microsoft.com/api/stac/v1"
SENTINEL_CLOUD_SCL_CLASSES = (0, 1, 3, 8, 9, 10)  # Nodata, defective, shadow, cloud, cirrus


def utm_zone_for_lon(lon: float) -> int:
    """Return WGS84 UTM zone number (1..60) for a given longitude."""
    return max(1, min(60, int((float(lon) + 180.0) // 6.0) + 1))


def latlon_to_utm(lat: float, lon: float, zone: Optional[int] = None) -> Tuple[float, float, int]:
    """
    Standard WGS84 to UTM forward projection (northern hemisphere default).
    Ellipsoid parameters: WGS84 (a = 6378137.0 m, 1/f = 298.257223563).
    Returns (easting, northing, utm_zone).
    """
    resolved_zone = int(zone) if zone is not None else utm_zone_for_lon(lon)
    a = 6378137.0
    f = 1.0 / 298.257223563
    e2 = 2 * f - f ** 2
    e_prime2 = e2 / (1 - e2)
    lat_rad = math.radians(lat)
    lon_rad = math.radians(lon)
    lon0_rad = math.radians(resolved_zone * 6 - 183)

    k0 = 0.9996
    n_val = a / math.sqrt(1 - e2 * math.sin(lat_rad) ** 2)
    t_val = math.tan(lat_rad) ** 2
    c_val = e_prime2 * math.cos(lat_rad) ** 2
    a_term = (lon_rad - lon0_rad) * math.cos(lat_rad)

    m_val = a * (
        (1 - e2 / 4 - 3 * e2 ** 2 / 64 - 5 * e2 ** 3 / 256) * lat_rad
        - (3 * e2 / 8 + 3 * e2 ** 2 / 32 + 45 * e2 ** 3 / 1024) * math.sin(2 * lat_rad)
        + (15 * e2 ** 2 / 256 + 45 * e2 ** 3 / 1024) * math.sin(4 * lat_rad)
        - (35 * e2 ** 3 / 3072) * math.sin(6 * lat_rad)
    )

    easting = (
        k0 * n_val * (
            a_term
            + (1 - t_val + c_val) * a_term ** 3 / 6
            + (5 - 18 * t_val + t_val ** 2 + 72 * c_val - 58 * e_prime2) * a_term ** 5 / 120
        )
        + 500000.0
    )
    northing = k0 * (
        m_val
        + n_val * math.tan(lat_rad) * (
            a_term ** 2 / 2
            + (5 - t_val + 9 * c_val + 4 * c_val ** 2) * a_term ** 4 / 24
            + (61 - 58 * t_val + t_val ** 2 + 600 * c_val - 330 * e_prime2) * a_term ** 6 / 720
        )
    )
    if lat < 0:
        northing += 10000000.0
    return easting, northing, resolved_zone


def latlon_to_utm44n(lat: float, lon: float) -> Tuple[float, float]:
    """
    Standard WGS84 to UTM Zone 44N (Central Meridian 81°E) forward projection.
    Preserved as backwards-compatible wrapper around latlon_to_utm.
    """
    easting, northing, _ = latlon_to_utm(lat, lon, zone=44)
    return easting, northing

def unpack_15bit(data_bytes: bytes, target_shape=(512, 512)) -> np.ndarray:
    """
    Unpacks 15-bit packed integers from Sentinel-2 COG tile deflated bytes.
    491,520 bytes = 32,768 chunks of 15 bytes -> 262,144 uint16 elements (512x512).
    """
    b = np.frombuffer(data_bytes, dtype=np.uint8).reshape(-1, 15)
    out = np.zeros((b.shape[0], 8), dtype=np.uint16)
    out[:, 0] = (b[:, 0].astype(np.uint16) << 7) | (b[:, 1].astype(np.uint16) >> 1)
    out[:, 1] = ((b[:, 1].astype(np.uint16) & 0x01) << 14) | (b[:, 2].astype(np.uint16) << 6) | (b[:, 3].astype(np.uint16) >> 2)
    out[:, 2] = ((b[:, 3].astype(np.uint16) & 0x03) << 13) | (b[:, 4].astype(np.uint16) << 5) | (b[:, 5].astype(np.uint16) >> 3)
    out[:, 3] = ((b[:, 5].astype(np.uint16) & 0x07) << 12) | (b[:, 6].astype(np.uint16) << 4) | (b[:, 7].astype(np.uint16) >> 4)
    out[:, 4] = ((b[:, 7].astype(np.uint16) & 0x0F) << 11) | (b[:, 8].astype(np.uint16) << 3) | (b[:, 9].astype(np.uint16) >> 5)
    out[:, 5] = ((b[:, 9].astype(np.uint16) & 0x1F) << 10) | (b[:, 10].astype(np.uint16) << 2) | (b[:, 11].astype(np.uint16) >> 6)
    out[:, 6] = ((b[:, 11].astype(np.uint16) & 0x3F) << 9) | (b[:, 12].astype(np.uint16) << 1) | (b[:, 13].astype(np.uint16) >> 7)
    out[:, 7] = ((b[:, 13].astype(np.uint16) & 0x7F) << 8) | b[:, 14].astype(np.uint16)
    return out.reshape(target_shape)

class RasterProcessingService:
    """
    End-to-end scientific raster processing engine for GeoPulse:
    - Dynamically queries Copernicus Sentinel-2 L2A STAC scenes over any field polygon/coordinates
    - Supports dynamic WGS84 / UTM projection zones (e.g. EPSG:32643 / EPSG:32644) and multi-tile COG windows
    - Applies Sentinel-2 SCL cloud/shadow/nodata masking and rejects scenes with >30% cloud over the parcel
    - Computes surface-reflectance NDVI & NDMI pixel statistics (honoring Processing Baseline BOA offset)
    """

    CACHE_FILE = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "real_raster_results.json")
    CACHE_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "raster_cache")
    DEFAULT_CACHE_MAX_AGE_DAYS = 30
    DEFAULT_MAX_FIELD_CLOUD_PCT = 30.0

    @classmethod
    def cache_path(cls, field_id: int) -> str:
        return os.path.join(cls.CACHE_DIR, f"real_raster_results_field_{int(field_id)}.json")

    @classmethod
    def _validate_cache_payload(
        cls,
        payload: Dict[str, Any],
        field_id: int,
        scene_id: Optional[str],
        max_age_days: int,
        expected_lat: Optional[float] = None,
        expected_lon: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """Reject a cache entry that belongs to another field, another location/scene, or is stale."""
        if not isinstance(payload, dict):
            return None
        stats = payload.get("field_statistics") or {}
        meta = payload.get("scene_metadata") or {}

        cached_field = stats.get("field_id", meta.get("field_id"))
        if cached_field is None or int(cached_field) != int(field_id):
            logger.warning(
                "Raster cache field mismatch (cache field=%s, requested field=%s); refusing to reuse it.",
                cached_field,
                field_id,
            )
            return None

        if scene_id is not None and meta.get("scene_id") != scene_id:
            logger.warning("Raster cache scene mismatch; refusing to reuse it.")
            return None

        if expected_lat is not None and expected_lon is not None:
            cached_lat = meta.get("centroid_lat")
            cached_lon = meta.get("centroid_lon")
            if cached_lat is not None and cached_lon is not None:
                if abs(float(cached_lat) - float(expected_lat)) > 0.05 or abs(float(cached_lon) - float(expected_lon)) > 0.05:
                    logger.warning(
                        "Raster cache coordinates mismatch for field %s; refusing stale/relocated cache.",
                        field_id,
                    )
                    return None
            elif meta.get("tile_id") == "T44PMV" and (abs(float(expected_lat) - 13.0645) > 0.1 or abs(float(expected_lon) - 80.2055) > 0.1):
                logger.warning(
                    "Legacy Chennai T44PMV cache does not match field %s location (%.4f, %.4f); ignoring it.",
                    field_id,
                    expected_lat,
                    expected_lon,
                )
                return None

        acquisition = meta.get("acquisition_date") or meta.get("acquisition_time")
        age_days: Optional[float] = None
        if acquisition:
            try:
                acq = datetime.fromisoformat(str(acquisition).replace("Z", "+00:00"))
                if acq.tzinfo is None:
                    acq = acq.replace(tzinfo=timezone.utc)
                age_days = (datetime.now(timezone.utc) - acq).total_seconds() / 86400.0
            except Exception:
                age_days = None

        if age_days is not None and age_days > max_age_days:
            logger.info(
                "Raster cache for field %s is %.1f days old (limit %s); treating it as stale.",
                field_id,
                age_days,
                max_age_days,
            )
            return None

        result = dict(payload)
        result["is_cached"] = True
        result["cache_age_days"] = round(age_days, 2) if age_days is not None else None
        result["data_freshness_label"] = (
            f"CACHED observation ({round(age_days, 1)} days old)" if age_days is not None else "CACHED observation (age unknown)"
        )
        return result

    @classmethod
    def get_verified_raster_results(
        cls,
        field_id: int = 1,
        scene_id: Optional[str] = None,
        max_age_days: int = DEFAULT_CACHE_MAX_AGE_DAYS,
        allow_live_fetch: bool = False,
        boundary_wkt: Optional[str] = None,
        crop_type: str = "Crop",
        field_name: Optional[str] = None,
        expected_lat: Optional[float] = None,
        expected_lon: Optional[float] = None,
    ) -> Optional[Dict[str, Any]]:
        """
        Load a field-specific verified raster cache entry.

        A cache entry is only returned when its ``field_id`` matches, its location/scene
        matches (when provided), and its acquisition date is within ``max_age_days``.
        """
        candidates = [cls.cache_path(field_id)]
        if os.path.exists(cls.CACHE_FILE):
            candidates.append(cls.CACHE_FILE)

        for path in candidates:
            if not os.path.exists(path):
                continue
            try:
                with open(path, "r", encoding="utf-8") as handle:
                    payload = json.load(handle)
            except Exception as exc:
                logger.warning("Failed to read cached raster results from %s: %s", path, exc)
                continue

            validated = cls._validate_cache_payload(
                payload,
                field_id,
                scene_id,
                max_age_days,
                expected_lat=expected_lat,
                expected_lon=expected_lon,
            )
            if validated is not None:
                return validated

        if allow_live_fetch:
            processed = cls.process_field_raster(
                field_id=field_id,
                boundary_wkt=boundary_wkt,
                crop_type=crop_type,
                field_name=field_name,
                latitude=expected_lat,
                longitude=expected_lon,
            )
            if isinstance(processed, dict) and processed.get("status") == "VERIFIED_REAL_RASTER":
                return processed
        return None

    @staticmethod
    def _build_field_polygon(
        boundary_wkt: Optional[str],
        latitude: Optional[float],
        longitude: Optional[float],
    ) -> Polygon:
        if boundary_wkt:
            poly = wkt.loads(boundary_wkt)
            if not poly.is_valid:
                poly = poly.buffer(0)
            if not poly.is_empty:
                return poly
        if latitude is not None and longitude is not None:
            d_lat = 0.0020  # ~220m half-height around GPS centroid
            d_lon = 0.0020
            return Polygon([
                (longitude - d_lon, latitude - d_lat),
                (longitude + d_lon, latitude - d_lat),
                (longitude + d_lon, latitude + d_lat),
                (longitude - d_lon, latitude + d_lat),
                (longitude - d_lon, latitude - d_lat),
            ])
        return wkt.loads(
            "POLYGON((80.2020 13.0610, 80.2100 13.0615, 80.2090 13.0680, 80.2020 13.0675, 80.2020 13.0610))"
        )

    @staticmethod
    def _search_stac_candidates(
        client: httpx.Client,
        bbox: List[float],
        days_back: int = 60,
    ) -> List[Dict[str, Any]]:
        now = datetime.now(timezone.utc)
        start_date = (now - timedelta(days=days_back)).strftime("%Y-%m-%d")
        end_date = now.strftime("%Y-%m-%d")

        seen_ids = set()
        candidates: List[Dict[str, Any]] = []
        for cloud_limit, limit in ((45.0, 10), (75.0, 10)):
            payload = {
                "collections": ["sentinel-2-l2a"],
                "bbox": bbox,
                "datetime": f"{start_date}/{end_date}",
                "query": {"eo:cloud_cover": {"lt": cloud_limit}},
                "sortby": [{"field": "datetime", "direction": "desc"}],
                "limit": limit,
            }
            resp = client.post(f"{PLANETARY_COMPUTER_STAC_URL}/search", json=payload)
            if resp.status_code != 200:
                continue
            for feat in resp.json().get("features", []):
                fid = feat.get("id")
                if fid and fid not in seen_ids:
                    seen_ids.add(fid)
                    candidates.append(feat)
            if len(candidates) >= 8:
                break
        candidates.sort(key=lambda f: f.get("properties", {}).get("datetime", ""), reverse=True)
        return candidates

    @staticmethod
    def _band_to_reflectance(raw_dn: np.ndarray, baseline_val: float) -> np.ndarray:
        """Convert Sentinel-2 L2A uint16 DN to BOA surface reflectance respecting PB >= 04.00 offset."""
        dn_f = raw_dn.astype(np.float64)
        if baseline_val >= 4.0:
            return np.maximum(0.0, (dn_f - 1000.0) / 10000.0)
        return np.maximum(0.0, dn_f / 10000.0)

    @classmethod
    def process_field_raster(
        cls,
        field_id: int = 1,
        boundary_wkt: Optional[str] = None,
        crop_type: str = "Crop",
        field_name: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        days_back: int = 60,
        max_field_cloud_pct: float = DEFAULT_MAX_FIELD_CLOUD_PCT,
    ) -> Dict[str, Any]:
        """
        Dynamically discovers recent Sentinel-2 L2A STAC scenes for the field polygon/location,
        validates SCL cloud cover over the exact parcel geometry, downloads overlapping COG tiles,
        and computes verified pixel-level NDVI & NDMI statistics without fabricating unavailable data.
        """
        t0 = time.time()
        poly_geo = cls._build_field_polygon(boundary_wkt, latitude, longitude)
        centroid_lat, centroid_lon = float(poly_geo.centroid.y), float(poly_geo.centroid.x)
        bbox = list(poly_geo.bounds)

        rejected_scenes: List[Dict[str, Any]] = []
        try:
            with httpx.Client(timeout=30.0) as client:
                sas_token = cls._get_sas_token(client)
                features = cls._search_stac_candidates(client, bbox=bbox, days_back=days_back)
                if not features:
                    return {
                        "status": "UNAVAILABLE",
                        "data_type": "UNAVAILABLE",
                        "field_id": field_id,
                        "reason": f"No Sentinel-2 L2A scenes found in Planetary Computer STAC for the last {days_back} days.",
                        "rejected_scenes": [],
                    }

                for feature in features:
                    props = feature.get("properties", {})
                    assets = feature.get("assets", {})
                    scene_id = feature.get("id") or "unknown"
                    acq_date = props.get("datetime")
                    cloud_cover_pct = props.get("eo:cloud_cover")

                    b04_href = (assets.get("B04") or {}).get("href")
                    b08_href = (assets.get("B08") or {}).get("href")
                    b11_href = (assets.get("B11") or {}).get("href")
                    scl_href = (assets.get("SCL") or {}).get("href")
                    if not (b04_href and b08_href and b11_href and scl_href):
                        rejected_scenes.append({"scene_id": scene_id, "reason": "Missing required Sentinel-2 band assets."})
                        continue

                    epsg = int(props.get("proj:epsg") or (32600 + utm_zone_for_lon(centroid_lon)))
                    utm_zone = epsg % 100
                    utm_coords = [latlon_to_utm(lat, lon, zone=utm_zone)[:2] for lon, lat in poly_geo.exterior.coords]
                    poly_utm = Polygon(utm_coords)
                    if not poly_utm.is_valid:
                        poly_utm = poly_utm.buffer(0)
                    min_utm_x, min_utm_y, max_utm_x, max_utm_y = poly_utm.bounds

                    # Step 1: Pre-screen cloud cover over the exact field polygon using 20m SCL window
                    try:
                        scl_raw, scl_meta = cls._fetch_band_window(
                            client, scl_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
                        )
                    except Exception as exc:
                        rejected_scenes.append({"scene_id": scene_id, "reason": f"SCL read failed: {exc}"})
                        continue

                    scl_h, scl_w = scl_raw.shape
                    sx_20, sy_20 = scl_meta["scale_x"], scl_meta["scale_y"]
                    xs_20 = scl_meta["origin_x"] + (np.arange(scl_w) + 0.5) * sx_20
                    ys_20 = scl_meta["origin_y"] - (np.arange(scl_h) + 0.5) * sy_20
                    xx_20, yy_20 = np.meshgrid(xs_20, ys_20)
                    mask_20 = contains_xy(poly_utm, xx_20, yy_20)
                    total_20 = int(np.sum(mask_20))
                    if total_20 == 0:
                        rejected_scenes.append({"scene_id": scene_id, "reason": "Field polygon outside scene footprint."})
                        continue

                    cloud_20 = mask_20 & np.isin(scl_raw, SENTINEL_CLOUD_SCL_CLASSES)
                    cloud_field_20_pct = float(np.sum(cloud_20)) / float(total_20) * 100.0
                    clear_20 = total_20 - int(np.sum(cloud_20))
                    if cloud_field_20_pct > max_field_cloud_pct or clear_20 < 3:
                        reason = f"Cloud/nodata occluded over parcel ({cloud_field_20_pct:.1f}% > {max_field_cloud_pct:.0f}%)"
                        logger.info("Skipping Sentinel-2 scene %s for field %s: %s", scene_id, field_id, reason)
                        rejected_scenes.append({"scene_id": scene_id, "acquisition_date": acq_date, "reason": reason})
                        continue

                    # Step 2: Fetch aligned 10m B04, B08 and 20m B11 windows for the clear scene
                    try:
                        b04_raw, meta_10m = cls._fetch_band_window(
                            client, b04_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
                        )
                        b08_raw, _ = cls._fetch_band_window(
                            client, b08_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
                        )
                        b11_raw, _ = cls._fetch_band_window(
                            client, b11_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
                        )
                    except Exception as exc:
                        rejected_scenes.append({"scene_id": scene_id, "reason": f"Spectral band fetch failed: {exc}"})
                        continue

                    # Align 20m pixels (B11, SCL) exactly to each 10m pixel center by UTM coordinate mapping
                    h10, w10 = b04_raw.shape
                    sx_10, sy_10 = meta_10m["scale_x"], meta_10m["scale_y"]
                    xs_10 = meta_10m["origin_x"] + (np.arange(w10) + 0.5) * sx_10
                    ys_10 = meta_10m["origin_y"] - (np.arange(h10) + 0.5) * sy_10
                    xx_10, yy_10 = np.meshgrid(xs_10, ys_10)

                    cols_20 = np.clip(((xs_10 - scl_meta["origin_x"]) / sx_20).astype(int), 0, scl_w - 1)
                    rows_20 = np.clip(((scl_meta["origin_y"] - ys_10) / sy_20).astype(int), 0, scl_h - 1)
                    b11_10m = b11_raw[np.ix_(rows_20, cols_20)]
                    scl_10m = scl_raw[np.ix_(rows_20, cols_20)]

                    mask_in_field = contains_xy(poly_utm, xx_10, yy_10)
                    field_pixel_points = int(np.sum(mask_in_field))
                    cloud_mask = np.isin(scl_10m, SENTINEL_CLOUD_SCL_CLASSES)
                    valid_pixels_mask = mask_in_field & (~cloud_mask) & (b04_raw > 0) & (b08_raw > 0)

                    valid_count = int(np.sum(valid_pixels_mask))
                    cloud_count = int(np.sum(mask_in_field & cloud_mask))
                    cloud_cover_field_pct = round(cloud_count / (field_pixel_points or 1) * 100.0, 2)

                    if valid_count < 10 or cloud_cover_field_pct > max_field_cloud_pct:
                        rejected_scenes.append({
                            "scene_id": scene_id,
                            "acquisition_date": acq_date,
                            "reason": f"Insufficient clear 10m pixels ({valid_count} valid, {cloud_cover_field_pct}% cloud)",
                        })
                        continue

                    try:
                        baseline_val = float(props.get("s2:processing_baseline") or 0.0)
                    except (TypeError, ValueError):
                        baseline_val = 0.0

                    red_refl = cls._band_to_reflectance(b04_raw[valid_pixels_mask], baseline_val)
                    nir_refl = cls._band_to_reflectance(b08_raw[valid_pixels_mask], baseline_val)
                    swir_refl = cls._band_to_reflectance(b11_10m[valid_pixels_mask], baseline_val)

                    ndvi_denom = nir_refl + red_refl
                    ndvi_valid = ndvi_denom > 1e-6
                    ndvi_arr = (nir_refl[ndvi_valid] - red_refl[ndvi_valid]) / ndvi_denom[ndvi_valid]

                    ndmi_denom = nir_refl + swir_refl
                    ndmi_valid = ndmi_denom > 1e-6
                    ndmi_arr = (nir_refl[ndmi_valid] - swir_refl[ndmi_valid]) / ndmi_denom[ndmi_valid]

                    if ndvi_arr.size < 10:
                        rejected_scenes.append({"scene_id": scene_id, "reason": "Insufficient non-zero reflectance denominator pixels."})
                        continue

                    mean_ndvi = float(np.clip(np.mean(ndvi_arr), -1.0, 1.0))
                    min_ndvi = float(np.clip(np.min(ndvi_arr), -1.0, 1.0))
                    max_ndvi = float(np.clip(np.max(ndvi_arr), -1.0, 1.0))
                    std_ndvi = float(np.std(ndvi_arr))

                    mean_ndmi = float(np.clip(np.mean(ndmi_arr), -1.0, 1.0)) if ndmi_arr.size else 0.0
                    min_ndmi = float(np.clip(np.min(ndmi_arr), -1.0, 1.0)) if ndmi_arr.size else 0.0
                    max_ndmi = float(np.clip(np.max(ndmi_arr), -1.0, 1.0)) if ndmi_arr.size else 0.0
                    std_ndmi = float(np.std(ndmi_arr)) if ndmi_arr.size else 0.0

                    crop_health_pct = int(round(max(0.0, min(100.0, mean_ndvi * 100.0))))
                    mgrs_tile = props.get("s2:mgrs_tile") or (scene_id.split("_")[4] if len(scene_id.split("_")) > 4 else "")
                    satellite_name = (props.get("platform") or "Sentinel-2").upper().replace("SENTINEL-", "Sentinel-")

                    age_days = 0.0
                    if acq_date:
                        try:
                            acq_dt = datetime.fromisoformat(str(acq_date).replace("Z", "+00:00"))
                            if acq_dt.tzinfo is None:
                                acq_dt = acq_dt.replace(tzinfo=timezone.utc)
                            age_days = round((datetime.now(timezone.utc) - acq_dt).total_seconds() / 86400.0, 2)
                        except Exception:
                            pass

                    result = {
                        "status": "VERIFIED_REAL_RASTER",
                        "data_type": "MEASURED_FROM_DOWNLOADED_PIXELS",
                        "scene_metadata": {
                            "scene_id": scene_id,
                            "field_id": field_id,
                            "centroid_lat": round(centroid_lat, 6),
                            "centroid_lon": round(centroid_lon, 6),
                            "provider": "European Space Agency (ESA) Copernicus Data Space / Planetary Computer",
                            "satellite": satellite_name,
                            "sensor": "MSI (MultiSpectral Instrument)",
                            "acquisition_date": acq_date,
                            "tile_id": mgrs_tile,
                            "cloud_cover_scene_pct": round(float(cloud_cover_pct), 2) if cloud_cover_pct is not None else None,
                            "cloud_cover_field_pct": cloud_cover_field_pct,
                            "spatial_resolution_m": 10.0,
                            "bands_downloaded": ["B04 (Red 10m)", "B08 (NIR 10m)", "B11 (SWIR 20m)", "SCL (Scene Classification 20m)"],
                            "crs": f"WGS 84 / UTM zone {utm_zone}N (EPSG:{epsg})",
                            "epsg": epsg,
                            "utm_zone": utm_zone,
                            "s2_processing_baseline": props.get("s2:processing_baseline"),
                            "radiometric_offset_dn": -1000.0 if baseline_val >= 4.0 else 0.0,
                        },
                        "field_statistics": {
                            "field_id": field_id,
                            "field_name": field_name or f"Field {field_id}",
                            "crop_type": crop_type,
                            "total_pixels_in_boundary": field_pixel_points,
                            "valid_clear_pixels": valid_count,
                            "cloud_pixels": cloud_count,
                            "ndvi": {
                                "mean": round(mean_ndvi, 4),
                                "min": round(min_ndvi, 4),
                                "max": round(max_ndvi, 4),
                                "std": round(std_ndvi, 4),
                                "crop_health_percentage": crop_health_pct,
                                "vigor_classification": "Optimal Vigor" if mean_ndvi >= 0.7 else ("Moderate" if mean_ndvi >= 0.4 else "Stressed"),
                            },
                            "ndmi": {
                                "mean": round(mean_ndmi, 4),
                                "min": round(min_ndmi, 4),
                                "max": round(max_ndmi, 4),
                                "std": round(std_ndmi, 4),
                                "soil_moisture_percentage": None,
                                "soil_moisture_basis": "NDMI reflects canopy water content; root-zone/SAR soil moisture is tracked separately.",
                                "water_stress_status": "Adequate Moisture" if mean_ndmi >= 0.2 else ("Mild Water Deficit" if mean_ndmi >= 0.0 else "Severe Water Stress"),
                            },
                        },
                        "processing_metrics": {
                            "execution_duration_sec": round(time.time() - t0, 3),
                            "pixel_sampling_method": "Exact Polygon Boundary Clipping + Dynamic UTM COG Tile Windowing + SCL Cloud Masking",
                            "synthetic_data_used": False,
                            "rejected_cloudy_scenes_count": len(rejected_scenes),
                            "provenance": f"ESA Copernicus {satellite_name} L2A ({scene_id}) pixel-level BOA reflectance",
                        },
                        "is_cached": False,
                        "cache_age_days": age_days,
                        "data_freshness_label": f"VERIFIED raster observation ({round(age_days, 1)} days old)",
                        "cache_metadata": {
                            "field_id": int(field_id),
                            "cached_at": datetime.now(timezone.utc).isoformat(),
                        },
                    }

                    os.makedirs(cls.CACHE_DIR, exist_ok=True)
                    with open(cls.cache_path(field_id), "w", encoding="utf-8") as f:
                        json.dump(result, f, indent=2)
                    return result

                return {
                    "status": "UNAVAILABLE",
                    "data_type": "UNAVAILABLE",
                    "field_id": field_id,
                    "reason": (
                        f"All {len(features)} Sentinel-2 L2A scenes in the past {days_back} days exceeded "
                        f"{max_field_cloud_pct:.0f}% cloud/nodata threshold over the parcel."
                    ),
                    "rejected_scenes": rejected_scenes,
                }
        except Exception as exc:
            logger.warning("Dynamic Copernicus raster processing failed for field %s: %s", field_id, exc)
            return {
                "status": "UNAVAILABLE",
                "data_type": "UNAVAILABLE",
                "field_id": field_id,
                "reason": f"Copernicus raster processing failed: {exc}",
                "rejected_scenes": rejected_scenes,
            }

    @staticmethod
    def _get_sas_token(client: httpx.Client) -> str:
        try:
            resp = client.get(
                "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel2l2a01/sentinel2-l2",
                timeout=6.0,
            )
            if resp.status_code == 200:
                return resp.json().get("token", "") or ""
        except Exception:
            pass
        return ""

    @staticmethod
    def _sign_asset_url(client: httpx.Client, asset_url: str, sas_token: str = "") -> str:
        if sas_token and "sentinel2l2a01.blob.core.windows.net" in asset_url and "?" not in asset_url:
            return f"{asset_url}?{sas_token}"
        sign_resp = client.get(f"https://planetarycomputer.microsoft.com/api/sas/v1/sign?href={asset_url}", timeout=8.0)
        if sign_resp.status_code != 200:
            raise RuntimeError(f"SAS signing failed: {sign_resp.status_code}")
        return sign_resp.json()["href"]

    @staticmethod
    def _decode_tile_bytes(decompressed: bytes, tile_w: int, tile_h: int) -> np.ndarray:
        expected_16bit = tile_w * tile_h * 2
        expected_15bit = (tile_w * tile_h * 15) // 8
        if len(decompressed) == expected_15bit:
            return unpack_15bit(decompressed, (tile_h, tile_w))
        if len(decompressed) == expected_16bit:
            return np.frombuffer(decompressed, dtype=np.uint16).reshape((tile_h, tile_w))
        if len(decompressed) == tile_w * tile_h:
            return np.frombuffer(decompressed, dtype=np.uint8).reshape((tile_h, tile_w))
        return np.frombuffer(decompressed[:expected_16bit], dtype=np.uint16).reshape((tile_h, tile_w))

    @classmethod
    def _fetch_band_window(
        cls,
        client: httpx.Client,
        asset_url: str,
        min_utm_x: float,
        min_utm_y: float,
        max_utm_x: float,
        max_utm_y: float,
        sas_token: str = "",
    ) -> Tuple[np.ndarray, Dict[str, Any]]:
        signed_url = cls._sign_asset_url(client, asset_url, sas_token=sas_token)
        header_resp = client.get(signed_url, headers={"Range": "bytes=0-131071"})
        if header_resp.status_code not in (200, 206):
            raise RuntimeError(f"COG header read failed: {header_resp.status_code}")

        with tifffile.TiffFile(io.BytesIO(header_resp.content)) as tif:
            page = tif.pages[0]
            tiepoint = page.tags["ModelTiepointTag"].value
            pixel_scale = page.tags["ModelPixelScaleTag"].value
            offsets = page.tags["TileOffsets"].value
            counts = page.tags["TileByteCounts"].value
            tile_w = int(page.tilewidth)
            tile_h = int(page.tilelength)
            img_w = int(page.imagewidth)
            img_h = int(page.imagelength)

        ox, oy = float(tiepoint[3]), float(tiepoint[4])
        sx, sy = float(pixel_scale[0]), float(pixel_scale[1])
        tiles_per_row = math.ceil(img_w / tile_w)
        tiles_per_col = math.ceil(img_h / tile_h)

        c_min = max(0, int(math.floor((min_utm_x - ox) / sx)) // tile_w)
        c_max = min(tiles_per_row - 1, int(math.floor((max_utm_x - ox) / sx)) // tile_w)
        r_min = max(0, int(math.floor((oy - max_utm_y) / sy)) // tile_h)
        r_max = min(tiles_per_col - 1, int(math.floor((oy - min_utm_y) / sy)) // tile_h)

        if c_min > c_max or r_min > r_max:
            raise ValueError("Field UTM bounding box does not intersect raster tile grid.")

        win_h = (r_max - r_min + 1) * tile_h
        win_w = (c_max - c_min + 1) * tile_w
        stitched: Optional[np.ndarray] = None

        for tr in range(r_min, r_max + 1):
            for tc in range(c_min, c_max + 1):
                tile_idx = tr * tiles_per_row + tc
                off, cnt = int(offsets[tile_idx]), int(counts[tile_idx])
                tile_resp = client.get(signed_url, headers={"Range": f"bytes={off}-{off + cnt - 1}"})
                if tile_resp.status_code not in (200, 206):
                    raise RuntimeError(f"Tile fetch failed ({tile_idx}): {tile_resp.status_code}")
                tile_arr = cls._decode_tile_bytes(zlib.decompress(tile_resp.content), tile_w, tile_h)
                if stitched is None:
                    stitched = np.zeros((win_h, win_w), dtype=tile_arr.dtype)
                y0 = (tr - r_min) * tile_h
                x0 = (tc - c_min) * tile_w
                stitched[y0:y0 + tile_h, x0:x0 + tile_w] = tile_arr

        return stitched, {
            "origin_x": ox + c_min * tile_w * sx,
            "origin_y": oy - r_min * tile_h * sy,
            "scale_x": sx,
            "scale_y": sy,
            "tile_width": tile_w,
            "tile_height": tile_h,
        }

    @classmethod
    def _fetch_band_tile(cls, client: httpx.Client, asset_url: str, tile_index: int):
        signed_url = cls._sign_asset_url(client, asset_url)
        header_resp = client.get(signed_url, headers={"Range": "bytes=0-131071"})
        with tifffile.TiffFile(io.BytesIO(header_resp.content)) as tif:
            page = tif.pages[0]
            tiepoint = page.tags["ModelTiepointTag"].value
            pixel_scale = page.tags["ModelPixelScaleTag"].value
            offsets = page.tags["TileOffsets"].value
            counts = page.tags["TileByteCounts"].value
            tile_w = int(page.tilewidth)
            tile_h = int(page.tilelength)

        offset = int(offsets[tile_index])
        count = int(counts[tile_index])

        tile_resp = client.get(signed_url, headers={"Range": f"bytes={offset}-{offset + count - 1}"})
        if tile_resp.status_code not in (200, 206):
            raise RuntimeError(f"Tile fetch failed: {tile_resp.status_code}")

        raw_arr = cls._decode_tile_bytes(zlib.decompress(tile_resp.content), tile_w, tile_h)
        meta = {
            "origin_x": float(tiepoint[3]),
            "origin_y": float(tiepoint[4]),
            "scale_x": float(pixel_scale[0]),
            "scale_y": float(pixel_scale[1]),
            "tile_width": tile_w,
            "tile_height": tile_h,
            "byte_count": count,
        }
        return raw_arr, meta
