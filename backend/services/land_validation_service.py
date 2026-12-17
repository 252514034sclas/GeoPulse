"""
GeoPulse — Authoritative Agricultural Land Suitability & Building Detection Service.

Evaluates whether a candidate polygon or registered field parcel represents genuine
cultivated / agricultural land rather than a residential, commercial, industrial, or
paved built-up property.

Evidence hierarchy (multi-source, transparent, never fabricates missing data):
1. OpenStreetMap Overpass API: Vector building footprints, parking/industrial/commercial
   impervious surfaces, and mapped farmland/orchard landuse polygons.
2. ESA WorldCover 10m COG (via Microsoft Planetary Computer STAC): Global 10m pixel
   classification distinguishing Built-up (class 50) from Cropland (40), Trees (10),
   Shrubs (20), Grassland (30), Bare Soil (60), and Permanent Water (80).
3. Copernicus Sentinel-2 L2A Multispectral (B04 Red, B08 NIR, B11 SWIR, SCL): Recent
   vegetation vigor (NDVI), built-up spectral response (NDBI), and SCL cloud masking.

Agricultural edge-case protections:
- Minor farm buildings (pumphouses, tool sheds, small farmhouses < 120 m2) with total
  parcel building coverage < 5% and dominant cropland/vegetation remain AGRICULTURAL.
- Hedgerow trees, farm tracks, and small farm ponds do not cause false built-up flags.
- Small 10m Sentinel-2 limitations and OSM rural mapping gaps are honestly reported.
"""

from __future__ import annotations

import concurrent.futures
import io
import json
import logging
import math
import os
import threading
import time
import zlib
from datetime import datetime, timedelta, timezone
from typing import Any, Dict, List, Optional, Tuple

import httpx
import numpy as np
import tifffile
from shapely import contains_xy, wkt
from shapely.geometry import Point, Polygon
from shapely.ops import unary_union
from sqlalchemy.orm import Session

import models
from time_utils import ensure_utc_aware, utc_now, utc_now_naive
from services.geospatial_engine import GeospatialEngine
from services.raster_processing_service import (
    PLANETARY_COMPUTER_STAC_URL,
    SENTINEL_CLOUD_SCL_CLASSES,
    RasterProcessingService,
    latlon_to_utm,
    utm_zone_for_lon,
)

logger = logging.getLogger("geopulse.land_validation")

OVERPASS_MIRRORS: Tuple[str, ...] = tuple(
    m
    for m in (
        os.getenv("OVERPASS_API_URL", "").strip(),
        "https://maps.mail.ru/osm/tools/overpass/api/interpreter",
        "https://overpass-api.de/api/interpreter",
        "https://overpass.kumi.systems/api/interpreter",
    )
    if m
)

MINOR_FARM_BUILDING_TAGS = {
    "shed",
    "barn",
    "farm_auxiliary",
    "greenhouse",
    "hut",
    "cowshed",
    "sty",
    "storage_tank",
    "stable",
}
NON_AGRI_LANDUSE_VALUES = {
    "residential",
    "commercial",
    "industrial",
    "retail",
    "construction",
    "railway",
    "garages",
    "institutional",
    "education",
    "military",
}
NON_AGRI_AMENITY_VALUES = {
    "parking",
    "fuel",
    "school",
    "hospital",
    "college",
    "university",
    "marketplace",
    "bus_station",
}
AGRI_LANDUSE_VALUES = {
    "farmland",
    "farmyard",
    "orchard",
    "vineyard",
    "meadow",
    "allotments",
    "plant_nursery",
    "aquaculture",
}

VALIDATION_RECHECK_DAYS = 30

_SAS_LOCK = threading.Lock()
_SAS_CACHE: Dict[str, Tuple[str, float]] = {}


def _now_utc_iso() -> str:
    return datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")


def _get_cached_sas_token(client: httpx.Client, cache_key: str, token_url: str) -> str:
    now = time.time()
    with _SAS_LOCK:
        entry = _SAS_CACHE.get(cache_key)
        if entry and entry[1] > now + 120:
            return entry[0]
    try:
        resp = client.get(token_url, timeout=6.0)
        if resp.status_code == 200:
            token = str(resp.json().get("token") or "")
            if token:
                with _SAS_LOCK:
                    _SAS_CACHE[cache_key] = (token, now + 1800)
                return token
    except Exception as exc:
        logger.debug("SAS token fetch failed (%s): %s", cache_key, exc)
    return ""


def _synthesize_polygon_around_point(
    lat: float,
    lon: float,
    area_acres: Optional[float] = None,
) -> Polygon:
    """Create a symmetric parcel footprint around (lat, lon) when no WKT was provided."""
    target_acres = float(area_acres) if area_acres and float(area_acres) > 0.0 else 1.5
    target_m2 = max(1600.0, min(target_acres * 4046.85642, 400_000.0))
    half_side_m = math.sqrt(target_m2) / 2.0
    d_lat = half_side_m / 111_320.0
    cos_lat = max(0.15, math.cos(math.radians(lat)))
    d_lon = half_side_m / (111_320.0 * cos_lat)
    return Polygon([
        (lon - d_lon, lat - d_lat),
        (lon + d_lon, lat - d_lat),
        (lon + d_lon, lat + d_lat),
        (lon - d_lon, lat + d_lat),
        (lon - d_lon, lat - d_lat),
    ])


def _element_to_utm_polygon(geom_pts: List[Dict[str, float]], utm_zone: int) -> Optional[Polygon]:
    if not geom_pts or len(geom_pts) < 3:
        return None
    coords = [(float(pt["lon"]), float(pt["lat"])) for pt in geom_pts]
    if coords[0] != coords[-1]:
        coords.append(coords[0])
    try:
        utm_coords = [latlon_to_utm(lat, lon, zone=utm_zone)[:2] for lon, lat in coords]
        poly = Polygon(utm_coords)
        if not poly.is_valid:
            poly = poly.buffer(0)
        return poly if (not poly.is_empty and poly.area > 0.0) else None
    except Exception:
        return None


class LandValidationService:
    """
    Shared agricultural vs built-up validation service used across creation,
    boundary editing, on-demand validation, and downstream recommendation gates.
    """

    @staticmethod
    def _fetch_osm_evidence(poly_geo: Polygon, poly_utm: Polygon, parcel_area_m2: float) -> Dict[str, Any]:
        south, west, north = poly_geo.bounds[1], poly_geo.bounds[0], poly_geo.bounds[3]
        east = poly_geo.bounds[2]
        # Slightly pad query box by ~10m so perimeter footprints aren't clipped
        pad = 0.0001
        query = (
            f"[out:json][timeout:5];("
            f"way[building]({south - pad},{west - pad},{north + pad},{east + pad});"
            f"way[landuse]({south - pad},{west - pad},{north + pad},{east + pad});"
            f"way[amenity]({south - pad},{west - pad},{north + pad},{east + pad});"
            f"way[man_made=works]({south - pad},{west - pad},{north + pad},{east + pad});"
            f"way[aeroway]({south - pad},{west - pad},{north + pad},{east + pad});"
            f");out geom 150;"
        )
        utm_zone = utm_zone_for_lon(poly_geo.centroid.x)

        elements: Optional[List[Dict[str, Any]]] = None
        osm_timestamp: Optional[str] = None
        used_mirror: str = "OpenStreetMap Overpass API"

        def _query_mirror(mirror_url: str) -> Optional[Tuple[List[Dict[str, Any]], Optional[str], str]]:
            try:
                with httpx.Client(
                    timeout=3.0,
                    headers={"User-Agent": "GeoPulse-AgriValidation/1.0"},
                ) as client:
                    resp = client.post(mirror_url, data={"data": query})
                    if resp.status_code == 200:
                        data = resp.json()
                        if "elements" in data:
                            ts = (data.get("osm3s") or {}).get("timestamp_osm_base")
                            return data.get("elements", []), ts, mirror_url
            except Exception as exc:
                logger.debug("Overpass mirror %s unavailable: %s", mirror_url, exc)
            return None

        # Race mirrors concurrently with a tight 3s cap so unreachable Overpass mirrors
        # never push total validation past mobile HTTP timeouts (DEF-008 / DEF-012).
        with concurrent.futures.ThreadPoolExecutor(max_workers=len(OVERPASS_MIRRORS)) as mirror_pool:
            futures = [mirror_pool.submit(_query_mirror, m) for m in OVERPASS_MIRRORS]
            for fut in concurrent.futures.as_completed(futures):
                res_tuple = fut.result()
                if res_tuple is not None:
                    elements, osm_timestamp, used_mirror = res_tuple
                    break

        if elements is None:
            return {
                "available": False,
                "source": "OpenStreetMap Overpass API",
                "error": "OSM footprint mirrors timed out or were unreachable.",
            }

        major_building_polys: List[Polygon] = []
        minor_farm_polys: List[Polygon] = []
        non_agri_surface_polys: List[Polygon] = []
        agri_surface_polys: List[Polygon] = []
        building_types: List[str] = []
        landuse_tags: List[str] = []

        for el in elements:
            tags = el.get("tags") or {}
            geom = el.get("geometry") or []
            p_utm = _element_to_utm_polygon(geom, utm_zone)
            if p_utm is None or not poly_utm.intersects(p_utm):
                continue

            overlap = poly_utm.intersection(p_utm)
            if overlap.is_empty or overlap.area <= 0.5:
                continue

            b_tag = str(tags.get("building") or "").strip().lower()
            lu_tag = str(tags.get("landuse") or "").strip().lower()
            am_tag = str(tags.get("amenity") or "").strip().lower()
            mm_tag = str(tags.get("man_made") or "").strip().lower()
            aw_tag = str(tags.get("aeroway") or "").strip().lower()

            if b_tag:
                building_types.append(b_tag)
                footprint_area = p_utm.area
                is_minor_farm_struct = (
                    (b_tag in MINOR_FARM_BUILDING_TAGS and footprint_area < 220.0)
                    or (footprint_area < 120.0 and parcel_area_m2 >= 1000.0)
                )
                if is_minor_farm_struct:
                    minor_farm_polys.append(overlap)
                else:
                    major_building_polys.append(overlap)
                continue

            if am_tag in NON_AGRI_AMENITY_VALUES or mm_tag == "works" or aw_tag:
                landuse_tags.append(am_tag or mm_tag or f"aeroway:{aw_tag}")
                non_agri_surface_polys.append(overlap)
            elif lu_tag in NON_AGRI_LANDUSE_VALUES:
                landuse_tags.append(lu_tag)
                non_agri_surface_polys.append(overlap)
            elif lu_tag in AGRI_LANDUSE_VALUES:
                landuse_tags.append(lu_tag)
                agri_surface_polys.append(overlap)

        major_union_area = unary_union(major_building_polys).area if major_building_polys else 0.0
        minor_union_area = unary_union(minor_farm_polys).area if minor_farm_polys else 0.0
        non_agri_union_area = unary_union(non_agri_surface_polys).area if non_agri_surface_polys else 0.0
        agri_union_area = unary_union(agri_surface_polys).area if agri_surface_polys else 0.0

        total_building_area = major_union_area + minor_union_area
        total_building_pct = round(min(100.0, (total_building_area / max(parcel_area_m2, 1.0)) * 100.0), 2)
        major_building_pct = round(min(100.0, (major_union_area / max(parcel_area_m2, 1.0)) * 100.0), 2)
        non_agri_landuse_pct = round(min(100.0, (non_agri_union_area / max(parcel_area_m2, 1.0)) * 100.0), 2)
        agri_landuse_pct = round(min(100.0, (agri_union_area / max(parcel_area_m2, 1.0)) * 100.0), 2)

        return {
            "available": True,
            "source": f"OpenStreetMap Overpass ({used_mirror})",
            "osm_timestamp": osm_timestamp or _now_utc_iso(),
            "building_count": len(major_building_polys) + len(minor_farm_polys),
            "major_building_count": len(major_building_polys),
            "minor_farm_structures_count": len(minor_farm_polys),
            "building_coverage_pct": total_building_pct,
            "major_building_coverage_pct": major_building_pct,
            "non_agri_landuse_pct": non_agri_landuse_pct,
            "agri_landuse_pct": agri_landuse_pct,
            "building_types": sorted(set(building_types)),
            "landuse_tags": sorted(set(landuse_tags)),
        }

    @staticmethod
    def _fetch_worldcover_evidence(poly_geo: Polygon, bbox: List[float]) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=12.0) as client:
                resp = client.post(
                    f"{PLANETARY_COMPUTER_STAC_URL}/search",
                    json={"collections": ["esa-worldcover"], "bbox": bbox, "limit": 1},
                )
                if resp.status_code != 200:
                    return {"available": False, "source": "ESA WorldCover 10m", "error": f"STAC HTTP {resp.status_code}"}
                features = resp.json().get("features") or []
                if not features:
                    return {"available": False, "source": "ESA WorldCover 10m", "error": "No intersecting WorldCover tile found."}

                feat = features[0]
                map_asset = (feat.get("assets") or {}).get("map") or {}
                href = map_asset.get("href")
                if not href:
                    return {"available": False, "source": "ESA WorldCover 10m", "error": "Missing WorldCover map COG asset."}

                sas_token = _get_cached_sas_token(
                    client,
                    "esa-worldcover",
                    "https://planetarycomputer.microsoft.com/api/sas/v1/token/esa-worldcover",
                )
                signed_url = f"{href}?{sas_token}" if sas_token and "?" not in href else RasterProcessingService._sign_asset_url(client, href)

                hdr_resp = client.get(signed_url, headers={"Range": "bytes=0-262143"})
                if hdr_resp.status_code not in (200, 206):
                    return {"available": False, "source": "ESA WorldCover 10m", "error": f"COG header HTTP {hdr_resp.status_code}"}

                with tifffile.TiffFile(io.BytesIO(hdr_resp.content)) as tif:
                    page = tif.pages[0]
                    ox, oy = [float(v) for v in page.tags["ModelTiepointTag"].value[3:5]]
                    sx, sy = [float(v) for v in page.tags["ModelPixelScaleTag"].value[:2]]
                    tw, th = int(page.tilewidth), int(page.tilelength)
                    iw, ih = int(page.imagewidth), int(page.imagelength)
                    offsets = page.tags["TileOffsets"].value
                    counts = page.tags["TileByteCounts"].value

                tpr = math.ceil(iw / tw)
                tpc = math.ceil(ih / th)
                c0 = max(0, min(tpr - 1, int(math.floor((bbox[0] - ox) / sx)) // tw))
                c1 = max(0, min(tpr - 1, int(math.floor((bbox[2] - ox) / sx)) // tw))
                r0 = max(0, min(tpc - 1, int(math.floor((oy - bbox[3]) / sy)) // th))
                r1 = max(0, min(tpc - 1, int(math.floor((oy - bbox[1]) / sy)) // th))

                # Cap huge multi-tile downloads on oversized polygons cleanly
                if (c1 - c0 + 1) * (r1 - r0 + 1) > 4:
                    c1 = min(c1, c0 + 1)
                    r1 = min(r1, r0 + 1)

                pixel_samples: List[int] = []
                for tr in range(r0, r1 + 1):
                    for tc in range(c0, c1 + 1):
                        idx = tr * tpr + tc
                        b0, b1 = int(offsets[idx]), int(offsets[idx]) + int(counts[idx]) - 1
                        tile_resp = client.get(signed_url, headers={"Range": f"bytes={b0}-{b1}"})
                        if tile_resp.status_code not in (200, 206):
                            continue
                        arr = np.frombuffer(zlib.decompress(tile_resp.content), dtype=np.uint8).reshape((th, tw))
                        xs = ox + tc * tw * sx + (np.arange(tw) + 0.5) * sx
                        ys = oy - tr * th * sy - (np.arange(th) + 0.5) * sy
                        xx, yy = np.meshgrid(xs, ys)
                        inside = contains_xy(poly_geo, xx, yy)
                        matched = arr[inside]
                        if matched.size > 0:
                            pixel_samples.extend(matched.tolist())
                        elif tr == r0 and tc == c0 and not pixel_samples:
                            # Small parcel fallback: sample nearest 10m pixel at parcel centroid
                            cx, cy = float(poly_geo.centroid.x), float(poly_geo.centroid.y)
                            col = max(0, min(tw - 1, int((cx - (ox + tc * tw * sx)) / sx)))
                            row = max(0, min(th - 1, int(((oy - tr * th * sy) - cy) / sy)))
                            pixel_samples.append(int(arr[row, col]))

                if not pixel_samples:
                    return {"available": False, "source": "ESA WorldCover 10m", "error": "No WorldCover pixels intersected polygon."}

                arr_vals = np.asarray(pixel_samples, dtype=np.uint8)
                total = float(arr_vals.size)
                built_pct = round(float(np.sum(arr_vals == 50)) / total * 100.0, 2)
                crop_pct = round(float(np.sum(arr_vals == 40)) / total * 100.0, 2)
                tree_pct = round(float(np.sum(arr_vals == 10)) / total * 100.0, 2)
                shrub_grass_pct = round(float(np.sum(np.isin(arr_vals, (20, 30, 90, 95, 100)))) / total * 100.0, 2)
                bare_pct = round(float(np.sum(arr_vals == 60)) / total * 100.0, 2)
                water_pct = round(float(np.sum(arr_vals == 80)) / total * 100.0, 2)

                props = feat.get("properties") or {}
                wc_year = str(props.get("esa_worldcover:product_version") or feat.get("id") or "WorldCover 10m v200")
                return {
                    "available": True,
                    "source": f"ESA WorldCover 10m ({wc_year})",
                    "pixel_count": int(total),
                    "built_up_pct": built_pct,
                    "cropland_pct": crop_pct,
                    "tree_pct": tree_pct,
                    "grass_shrub_pct": shrub_grass_pct,
                    "bare_pct": bare_pct,
                    "water_pct": water_pct,
                }
        except Exception as exc:
            logger.warning("ESA WorldCover fetch failed cleanly: %s", exc)
            return {"available": False, "source": "ESA WorldCover 10m", "error": str(exc)}

    @staticmethod
    def _fetch_sentinel_surface_evidence(poly_geo: Polygon, bbox: List[float], days_back: int = 45) -> Dict[str, Any]:
        try:
            with httpx.Client(timeout=14.0) as client:
                sas_token = _get_cached_sas_token(
                    client,
                    "sentinel2",
                    "https://planetarycomputer.microsoft.com/api/sas/v1/token/sentinel2l2a01/sentinel2-l2",
                )
                features = RasterProcessingService._search_stac_candidates(client, bbox=bbox, days_back=days_back)
                if not features:
                    return {
                        "available": False,
                        "source": "Copernicus Sentinel-2 L2A",
                        "cloud_only": False,
                        "error": f"No Sentinel-2 scenes found over parcel in the last {days_back} days.",
                    }

                centroid_lon = float(poly_geo.centroid.x)
                saw_cloudy_scene = False
                max_cloud_found: Optional[float] = None

                for feature in features[:4]:
                    props = feature.get("properties") or {}
                    assets = feature.get("assets") or {}
                    scene_id = feature.get("id") or "sentinel-2"
                    acq_date = props.get("datetime")
                    b04_href = (assets.get("B04") or {}).get("href")
                    b08_href = (assets.get("B08") or {}).get("href")
                    b11_href = (assets.get("B11") or {}).get("href")
                    scl_href = (assets.get("SCL") or {}).get("href")
                    if not (b04_href and b08_href and b11_href and scl_href):
                        continue

                    epsg = int(props.get("proj:epsg") or (32600 + utm_zone_for_lon(centroid_lon)))
                    utm_zone = epsg % 100
                    utm_coords = [latlon_to_utm(lat, lon, zone=utm_zone)[:2] for lon, lat in poly_geo.exterior.coords]
                    poly_utm = Polygon(utm_coords)
                    if not poly_utm.is_valid:
                        poly_utm = poly_utm.buffer(0)
                    min_x, min_y, max_x, max_y = poly_utm.bounds

                    scl_raw, scl_meta = RasterProcessingService._fetch_band_window(
                        client, scl_href, min_x, min_y, max_x, max_y, sas_token=sas_token
                    )
                    scl_h, scl_w = scl_raw.shape
                    sx_20, sy_20 = scl_meta["scale_x"], scl_meta["scale_y"]
                    xs_20 = scl_meta["origin_x"] + (np.arange(scl_w) + 0.5) * sx_20
                    ys_20 = scl_meta["origin_y"] - (np.arange(scl_h) + 0.5) * sy_20
                    xx_20, yy_20 = np.meshgrid(xs_20, ys_20)
                    mask_20 = contains_xy(poly_utm, xx_20, yy_20)
                    if int(np.sum(mask_20)) == 0:
                        # Small polygon centroid sampling
                        cx_u, cy_u, _ = latlon_to_utm(float(poly_geo.centroid.y), centroid_lon, zone=utm_zone)
                        col_c = max(0, min(scl_w - 1, int((cx_u - scl_meta["origin_x"]) / sx_20)))
                        row_c = max(0, min(scl_h - 1, int((scl_meta["origin_y"] - cy_u) / sy_20)))
                        scl_pt = int(scl_raw[row_c, col_c])
                        cloud_pct = 100.0 if scl_pt in SENTINEL_CLOUD_SCL_CLASSES else 0.0
                    else:
                        cloud_pixels = int(np.sum(mask_20 & np.isin(scl_raw, SENTINEL_CLOUD_SCL_CLASSES)))
                        cloud_pct = round(cloud_pixels / float(np.sum(mask_20)) * 100.0, 1)

                    max_cloud_found = cloud_pct
                    if cloud_pct > 50.0:
                        saw_cloudy_scene = True
                        continue

                    b04_raw, meta_10m = RasterProcessingService._fetch_band_window(
                        client, b04_href, min_x, min_y, max_x, max_y, sas_token=sas_token
                    )
                    b08_raw, _ = RasterProcessingService._fetch_band_window(
                        client, b08_href, min_x, min_y, max_x, max_y, sas_token=sas_token
                    )
                    b11_raw, _ = RasterProcessingService._fetch_band_window(
                        client, b11_href, min_x, min_y, max_x, max_y, sas_token=sas_token
                    )

                    h10, w10 = b04_raw.shape
                    sx_10, sy_10 = meta_10m["scale_x"], meta_10m["scale_y"]
                    xs_10 = meta_10m["origin_x"] + (np.arange(w10) + 0.5) * sx_10
                    ys_10 = meta_10m["origin_y"] - (np.arange(h10) + 0.5) * sy_10
                    xx_10, yy_10 = np.meshgrid(xs_10, ys_10)

                    cols_20 = np.clip(((xs_10 - scl_meta["origin_x"]) / sx_20).astype(int), 0, scl_w - 1)
                    rows_20 = np.clip(((scl_meta["origin_y"] - ys_10) / sy_20).astype(int), 0, scl_h - 1)
                    b11_10m = b11_raw[np.ix_(rows_20, cols_20)]
                    scl_10m = scl_raw[np.ix_(rows_20, cols_20)]

                    mask_10 = contains_xy(poly_utm, xx_10, yy_10)
                    valid_mask = mask_10 & (~np.isin(scl_10m, SENTINEL_CLOUD_SCL_CLASSES)) & (b04_raw > 0) & (b08_raw > 0)
                    if int(np.sum(valid_mask)) == 0:
                        cx_u, cy_u, _ = latlon_to_utm(float(poly_geo.centroid.y), centroid_lon, zone=utm_zone)
                        c10 = max(0, min(w10 - 1, int((cx_u - meta_10m["origin_x"]) / sx_10)))
                        r10 = max(0, min(h10 - 1, int((meta_10m["origin_y"] - cy_u) / sy_10)))
                        valid_mask = np.zeros_like(b04_raw, dtype=bool)
                        if b04_raw[r10, c10] > 0 and b08_raw[r10, c10] > 0:
                            valid_mask[r10, c10] = True

                    if int(np.sum(valid_mask)) == 0:
                        continue

                    try:
                        baseline_val = float(props.get("s2:processing_baseline") or 0.0)
                    except (TypeError, ValueError):
                        baseline_val = 0.0

                    red = RasterProcessingService._band_to_reflectance(b04_raw[valid_mask], baseline_val)
                    nir = RasterProcessingService._band_to_reflectance(b08_raw[valid_mask], baseline_val)
                    swir = RasterProcessingService._band_to_reflectance(b11_10m[valid_mask], baseline_val)

                    ndvi_den = nir + red
                    ndvi = np.where(ndvi_den > 1e-6, (nir - red) / np.maximum(ndvi_den, 1e-6), 0.0)
                    ndbi_den = swir + nir
                    ndbi = np.where(ndbi_den > 1e-6, (swir - nir) / np.maximum(ndbi_den, 1e-6), 0.0)

                    veg_pct = round(float(np.mean(ndvi >= 0.28) * 100.0), 2)
                    imperv_pct = round(float(np.mean((ndbi > 0.0) & (ndvi < 0.25)) * 100.0), 2)

                    return {
                        "available": True,
                        "source": f"Copernicus Sentinel-2 L2A ({scene_id})",
                        "image_acquisition_date": str(acq_date)[:10] if acq_date else None,
                        "cloud_cover_pct": cloud_pct,
                        "pixel_count": int(np.sum(valid_mask)),
                        "mean_ndvi": round(float(np.mean(ndvi)), 3),
                        "mean_ndbi": round(float(np.mean(ndbi)), 3),
                        "vegetated_pixel_pct": veg_pct,
                        "impervious_spectral_pct": imperv_pct,
                    }

                return {
                    "available": False,
                    "source": "Copernicus Sentinel-2 L2A",
                    "cloud_only": saw_cloudy_scene,
                    "cloud_cover_pct": max_cloud_found,
                    "error": "Recent Sentinel-2 passes are heavily cloud-covered over this parcel." if saw_cloudy_scene else "No clear Sentinel-2 pixels extracted.",
                }
        except Exception as exc:
            logger.warning("Sentinel-2 land validation fetch failed: %s", exc)
            return {"available": False, "source": "Copernicus Sentinel-2 L2A", "cloud_only": False, "error": str(exc)}

    @staticmethod
    def classify_evidence(
        area_m2: float,
        area_acres: float,
        centroid_lat: float,
        centroid_lon: float,
        osm: Dict[str, Any],
        worldcover: Dict[str, Any],
        sentinel: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Pure scientific decision classifier combining OSM footprints, ESA WorldCover 10m,
        and Copernicus Sentinel-2 spectral indices with transparent provenance & edge-case guards.
        """
        osm_ok = bool(osm.get("available"))
        wc_ok = bool(worldcover.get("available"))
        s2_ok = bool(sentinel.get("available"))

        sources_used: List[str] = []
        missing_sources: List[str] = []
        limitations: List[str] = [
            "10m–20m satellite imagery can miss small rural sheds (<100 m2); OSM footprints are combined where mapped.",
            "Seasonal fallow or freshly ploughed soil can temporarily show low greenness before crop emergence.",
        ]

        if osm_ok:
            sources_used.append(str(osm.get("source") or "OpenStreetMap Overpass"))
        else:
            missing_sources.append(f"OpenStreetMap Overpass ({osm.get('error', 'unavailable')})")

        if wc_ok:
            sources_used.append(str(worldcover.get("source") or "ESA WorldCover 10m"))
        else:
            missing_sources.append(f"ESA WorldCover 10m ({worldcover.get('error', 'unavailable')})")

        if s2_ok:
            sources_used.append(str(sentinel.get("source") or "Copernicus Sentinel-2 L2A"))
        else:
            missing_sources.append(f"Copernicus Sentinel-2 L2A ({sentinel.get('error', 'unavailable')})")

        validated_at = _now_utc_iso()
        b_count = int(osm.get("building_count", 0)) if osm_ok else 0
        major_b_count = int(osm.get("major_building_count", 0)) if osm_ok else 0
        minor_b_count = int(osm.get("minor_farm_structures_count", 0)) if osm_ok else 0
        b_cov_pct = float(osm.get("building_coverage_pct", 0.0)) if osm_ok else 0.0
        major_b_cov_pct = float(osm.get("major_building_coverage_pct", 0.0)) if osm_ok else 0.0
        non_agri_osm_pct = float(osm.get("non_agri_landuse_pct", 0.0)) if osm_ok else 0.0
        agri_osm_pct = float(osm.get("agri_landuse_pct", 0.0)) if osm_ok else 0.0

        wc_built = float(worldcover.get("built_up_pct", 0.0)) if wc_ok else 0.0
        wc_crop = float(worldcover.get("cropland_pct", 0.0)) if wc_ok else 0.0
        wc_tree = float(worldcover.get("tree_pct", 0.0)) if wc_ok else 0.0
        wc_grass = float(worldcover.get("grass_shrub_pct", 0.0)) if wc_ok else 0.0
        wc_bare = float(worldcover.get("bare_pct", 0.0)) if wc_ok else 0.0
        wc_water = float(worldcover.get("water_pct", 0.0)) if wc_ok else 0.0

        mean_ndvi = sentinel.get("mean_ndvi") if s2_ok else None
        mean_ndbi = sentinel.get("mean_ndbi") if s2_ok else None
        s2_veg_pct = float(sentinel.get("vegetated_pixel_pct", 0.0)) if s2_ok else 0.0
        s2_imp_pct = float(sentinel.get("impervious_spectral_pct", 0.0)) if s2_ok else 0.0
        cloud_pct = sentinel.get("cloud_cover_pct")

        # Derived summary metrics for UI & storage
        effective_built_pct = round(max(b_cov_pct, non_agri_osm_pct, wc_built), 2)
        effective_veg_pct = round(
            max(wc_crop + wc_tree + wc_grass, s2_veg_pct, agri_osm_pct),
            2,
        )

        # 1. Total External Outage
        if not osm_ok and not wc_ok and not s2_ok:
            return {
                "status": "UNAVAILABLE",
                "is_agricultural_valid": False,
                "can_register": False,
                "confidence_level": "LOW",
                "suitability_score": None,
                "area_m2": round(area_m2, 1),
                "area_acres": round(area_acres, 4),
                "centroid_lat": round(centroid_lat, 6),
                "centroid_lon": round(centroid_lon, 6),
                "building_count": 0,
                "minor_farm_structures_count": 0,
                "building_coverage_pct": 0.0,
                "built_up_pct": 0.0,
                "cropland_pct": 0.0,
                "vegetation_pct": 0.0,
                "water_pct": 0.0,
                "mean_ndvi": None,
                "mean_ndbi": None,
                "cloud_cover_pct": cloud_pct,
                "title": "Land Verification Temporarily Unavailable",
                "farmer_message": (
                    "External satellite and building-footprint services could not be reached right now. "
                    "GeoPulse cannot verify whether this boundary is farmland without live data. Please try again in a moment."
                ),
                "farmer_message_ta": (
                    "செயற்கைக்கோள் மற்றும் கட்டிட வரைபட சேவைகள் தற்போது கிடைக்கவில்லை. "
                    "தயவுசெய்து சற்று நேரத்தில் மீண்டும் முயற்சிக்கவும்."
                ),
                "recommended_action": "Retry land verification once internet or map services respond.",
                "recommended_action_ta": "சற்று நேரத்தில் மீண்டும் நில சரிபார்ப்பை முயற்சிக்கவும்.",
                "reasons": ["All external geospatial providers (OSM Overpass, ESA WorldCover, Sentinel-2) were unreachable."],
                "data_sources_used": sources_used,
                "missing_or_unavailable_sources": missing_sources,
                "image_acquisition_date": None,
                "land_cover_source": None,
                "building_footprint_source": None,
                "building_footprint_date": None,
                "limitations": limitations,
                "validated_at": validated_at,
                "retry_recommended": True,
            }

        reasons: List[str] = []

        # 2. Micro-farm-structure awareness (Requirement 4)
        # Only count major_b_cov_pct when deciding built-up rejection; tiny pumphouses/sheds
        # (<5% coverage) inside predominantly cultivated land are permitted.
        has_minor_farm_infra_only = minor_b_count > 0 and major_b_count == 0 and b_cov_pct < 5.0

        # 3. Classify BUILT_UP (predominantly buildings, residential/commercial/industrial, parking)
        is_built_up_osm = (
            major_b_cov_pct >= 25.0
            or (non_agri_osm_pct >= 45.0 and wc_crop < 25.0 and agri_osm_pct < 20.0)
        )
        is_built_up_wc = (
            wc_ok
            and wc_built >= 45.0
            and wc_crop < 20.0
            and (mean_ndvi is None or float(mean_ndvi) < 0.35)
        )
        is_built_up_corroborated = (
            major_b_cov_pct >= 15.0 and wc_built >= 25.0 and wc_crop < 25.0
        )
        is_built_up_spectral = (
            (major_b_cov_pct >= 15.0 or non_agri_osm_pct >= 25.0)
            and s2_ok
            and float(mean_ndbi or -1.0) > 0.0
            and float(mean_ndvi or 1.0) < 0.22
        )
        is_built_up_pure_spectral = (
            not wc_ok
            and s2_ok
            and s2_imp_pct >= 65.0
            and float(mean_ndbi or -1.0) > 0.05
            and float(mean_ndvi or 1.0) < 0.18
            and (major_b_count > 0 or non_agri_osm_pct > 0.0 or not osm_ok)
        )

        if is_built_up_osm or is_built_up_wc or is_built_up_corroborated or is_built_up_spectral or is_built_up_pure_spectral:
            if major_b_cov_pct >= 15.0:
                reasons.append(f"{major_b_count} building footprint(s) cover {major_b_cov_pct:.1f}% of the marked area.")
            if non_agri_osm_pct >= 25.0:
                reasons.append(
                    f"Mapped non-agricultural surface ({', '.join(osm.get('landuse_tags') or ['built-up'])}) covers {non_agri_osm_pct:.1f}%."
                )
            if wc_ok and wc_built >= 25.0:
                reasons.append(f"10m satellite land cover shows {wc_built:.1f}% built-up surface and {wc_crop:.1f}% cropland.")
            if s2_ok:
                reasons.append(f"Satellite surface readings show NDVI {mean_ndvi:.2f} and built-up NDBI {mean_ndbi:.2f}.")

            evidence_sources = sum((1 if major_b_cov_pct >= 15 or non_agri_osm_pct >= 25 else 0, 1 if wc_built >= 35 else 0, 1 if (s2_ok and float(mean_ndbi or 0) > 0) else 0))
            confidence = "HIGH" if evidence_sources >= 2 or wc_built >= 70.0 or major_b_cov_pct >= 40.0 else "MODERATE"
            score = round(max(0.0, 1.0 - max(effective_built_pct / 100.0, 0.7)), 2)

            return {
                "status": "BUILT_UP",
                "is_agricultural_valid": False,
                "can_register": False,
                "confidence_level": confidence,
                "suitability_score": score,
                "area_m2": round(area_m2, 1),
                "area_acres": round(area_acres, 4),
                "centroid_lat": round(centroid_lat, 6),
                "centroid_lon": round(centroid_lon, 6),
                "building_count": b_count,
                "minor_farm_structures_count": minor_b_count,
                "building_coverage_pct": b_cov_pct,
                "built_up_pct": effective_built_pct,
                "cropland_pct": wc_crop,
                "vegetation_pct": effective_veg_pct,
                "water_pct": wc_water,
                "mean_ndvi": mean_ndvi,
                "mean_ndbi": mean_ndbi,
                "cloud_cover_pct": cloud_pct,
                "title": "⚠️ This doesn't appear to be agricultural land.",
                "farmer_message": (
                    "⚠️ This doesn't appear to be agricultural land.\n\n"
                    "The area you marked looks like buildings or a built-up property from satellite imagery. "
                    "GeoPulse can analyse agricultural fields, not buildings. Please select another land parcel."
                ),
                "farmer_message_ta": (
                    "⚠️ இது விவசாய நிலமாகத் தெரியவில்லை.\n\n"
                    "நீங்கள் குறித்த இடம் செயற்கைக்கோள் படங்களில் கட்டிடங்கள் அல்லது நகர்ப்புற பகுதியாகத் தெரிகிறது. "
                    "தயவுசெய்து வேறு விவசாய நிலத்தைத் தேர்ந்தெடுக்கவும்."
                ),
                "recommended_action": "Clear this boundary and mark a cultivated farm field instead.",
                "recommended_action_ta": "இந்த எல்லையை அழித்து, உண்மையான விவசாய வயலைத் தேர்ந்தெடுக்கவும்.",
                "reasons": reasons,
                "data_sources_used": sources_used,
                "missing_or_unavailable_sources": missing_sources,
                "image_acquisition_date": sentinel.get("image_acquisition_date") if s2_ok else None,
                "land_cover_source": worldcover.get("source") if wc_ok else None,
                "building_footprint_source": osm.get("source") if osm_ok else None,
                "building_footprint_date": osm.get("osm_timestamp") if osm_ok else None,
                "limitations": limitations,
                "validated_at": validated_at,
                "retry_recommended": False,
            }

        # 3B. Sub-pixel parcel guard (DEF-002): 10m WorldCover/Sentinel-2 pixel = 100 m2.
        # Tiny boundaries below 100 m2 (~0.025 ac) cannot safely be confirmed AGRICULTURAL
        # at HIGH confidence and break area-proportional fertilizer dosing.
        if area_m2 < 100.0:
            subpixel_reasons = list(reasons) + [
                f"Marked area ({area_m2:.1f} m2) is smaller than a single 10m satellite pixel (100 m2)."
            ]
            return {
                "status": "UNCERTAIN",
                "is_agricultural_valid": False,
                "can_register": False,
                "confidence_level": "LOW",
                "suitability_score": round(max(0.15, wc_crop / 100.0), 2) if wc_ok else None,
                "area_m2": round(area_m2, 1),
                "area_acres": round(area_acres, 4),
                "centroid_lat": round(centroid_lat, 6),
                "centroid_lon": round(centroid_lon, 6),
                "building_count": b_count,
                "minor_farm_structures_count": minor_b_count,
                "building_coverage_pct": b_cov_pct,
                "built_up_pct": effective_built_pct,
                "cropland_pct": wc_crop,
                "vegetation_pct": effective_veg_pct,
                "water_pct": wc_water,
                "mean_ndvi": mean_ndvi,
                "mean_ndbi": mean_ndbi,
                "cloud_cover_pct": cloud_pct,
                "title": "Marked Area Too Small to Confirm",
                "farmer_message": (
                    "The area you marked is too small (under 100 m² / 0.025 acre) for 10m satellite imagery to "
                    "confirm farmland reliably. Please mark the full crop plot border."
                ),
                "farmer_message_ta": (
                    "நீங்கள் குறித்த நிலம் மிகச் சிறியதாக (100 சதுர மீட்டருக்கும் குறைவு) உள்ளதால் செயற்கைக்கோள் படத்தால் "
                    "உறுதிப்படுத்த முடியவில்லை. முழு வயல் எல்லையையும் தெளிவாக வரையவும்."
                ),
                "recommended_action": "Redraw your boundary cleanly around the full cultivated plot (at least 100 m²).",
                "recommended_action_ta": "குறைந்தது 100 சதுர மீட்டருக்கு மேல் உள்ள முழு வயல் எல்லையை மீண்டும் வரையவும்.",
                "reasons": subpixel_reasons,
                "data_sources_used": sources_used,
                "missing_or_unavailable_sources": missing_sources,
                "image_acquisition_date": sentinel.get("image_acquisition_date") if s2_ok else None,
                "land_cover_source": worldcover.get("source") if wc_ok else None,
                "building_footprint_source": osm.get("source") if osm_ok else None,
                "building_footprint_date": osm.get("osm_timestamp") if osm_ok else None,
                "limitations": limitations,
                "validated_at": validated_at,
                "retry_recommended": False,
            }

        # 4. Classify MIXED (both cultivated land AND substantial buildings/paved area inside polygon)
        has_substantial_farm_part = (
            wc_crop >= 25.0
            or (wc_crop + wc_tree + wc_grass >= 35.0 and (s2_veg_pct >= 30.0 or wc_crop >= 15.0))
            or agri_osm_pct >= 25.0
            or (s2_ok and float(mean_ndvi or 0.0) >= 0.30)
        )
        has_substantial_built_part = (
            (5.0 <= major_b_cov_pct < 25.0)
            or (20.0 <= non_agri_osm_pct < 45.0)
            or (15.0 <= wc_built < 45.0)
        )

        if has_substantial_farm_part and has_substantial_built_part:
            if major_b_cov_pct >= 5.0:
                reasons.append(f"{major_b_count} structure(s) cover {major_b_cov_pct:.1f}% inside this parcel.")
            if wc_ok and wc_built >= 15.0:
                reasons.append(f"Satellite land cover detects {wc_built:.1f}% built-up area alongside {wc_crop + wc_grass:.1f}% farmland/vegetation.")
            if non_agri_osm_pct >= 20.0:
                reasons.append(f"Non-agricultural area covers {non_agri_osm_pct:.1f}% alongside farm land.")

            return {
                "status": "MIXED",
                "is_agricultural_valid": False,
                "can_register": False,
                "confidence_level": "MODERATE",
                "suitability_score": round(max(0.25, min(0.65, wc_crop / 100.0)), 2),
                "area_m2": round(area_m2, 1),
                "area_acres": round(area_acres, 4),
                "centroid_lat": round(centroid_lat, 6),
                "centroid_lon": round(centroid_lon, 6),
                "building_count": b_count,
                "minor_farm_structures_count": minor_b_count,
                "building_coverage_pct": b_cov_pct,
                "built_up_pct": effective_built_pct,
                "cropland_pct": wc_crop,
                "vegetation_pct": effective_veg_pct,
                "water_pct": wc_water,
                "mean_ndvi": mean_ndvi,
                "mean_ndbi": mean_ndbi,
                "cloud_cover_pct": cloud_pct,
                "title": "Parcel Contains Both Farmland and Built-Up Property",
                "farmer_message": (
                    "The boundary you marked includes both farmland and a sizable building or paved area. "
                    "Please draw your boundary around the cultivated crop portion only so water and fertilizer amounts stay accurate."
                ),
                "farmer_message_ta": (
                    "நீங்கள் குறித்த எல்லையில் விவசாய நிலத்துடன் பெரிய கட்டிடங்கள் அல்லது சாலை பகுதியும் உள்ளது. "
                    "பயிர் சாகுபடி செய்யும் பகுதியை மட்டும் தனியாக வரையவும்."
                ),
                "recommended_action": "Redraw your border around the cultivated field portion only.",
                "recommended_action_ta": "பயிர் உள்ள விவசாய பகுதியை மட்டும் மீண்டும் வரையவும்.",
                "reasons": reasons,
                "data_sources_used": sources_used,
                "missing_or_unavailable_sources": missing_sources,
                "image_acquisition_date": sentinel.get("image_acquisition_date") if s2_ok else None,
                "land_cover_source": worldcover.get("source") if wc_ok else None,
                "building_footprint_source": osm.get("source") if osm_ok else None,
                "building_footprint_date": osm.get("osm_timestamp") if osm_ok else None,
                "limitations": limitations,
                "validated_at": validated_at,
                "retry_recommended": False,
            }

        # 5. Classify AGRICULTURAL (strong farm / cropland / vegetated parcel with at most minor farm structures)
        positive_wc_farm = wc_ok and (wc_crop >= 30.0 or (wc_crop + wc_tree + wc_grass >= 65.0 and wc_water < 40.0 and wc_built < 15.0))
        positive_osm_farm = osm_ok and agri_osm_pct >= 50.0 and wc_built < 15.0
        positive_s2_crop = s2_ok and float(mean_ndvi or 0.0) >= 0.30 and s2_veg_pct >= 50.0 and s2_imp_pct < 20.0

        # Also handle dry-season barren cropland in ESA WorldCover (bare + crop >= 50% with crop >= 20% and built < 10%)
        seasonal_fallow_farm = wc_ok and wc_crop >= 20.0 and (wc_crop + wc_bare + wc_grass + wc_tree >= 75.0) and wc_built < 10.0

        if (positive_wc_farm or positive_osm_farm or positive_s2_crop or seasonal_fallow_farm) and major_b_cov_pct < 5.0 and non_agri_osm_pct < 20.0 and wc_built < 15.0:
            if wc_ok:
                reasons.append(
                    f"10m land cover shows {wc_crop:.1f}% cropland and {wc_tree + wc_grass:.1f}% trees/pasture (only {wc_built:.1f}% built-up)."
                )
            if osm_ok and agri_osm_pct >= 20.0:
                reasons.append(f"OpenStreetMap tags confirm {agri_osm_pct:.1f}% farmland/orchard area.")
            if s2_ok:
                reasons.append(f"Recent satellite pass confirms active vegetation (mean NDVI {mean_ndvi:.2f}).")
            if has_minor_farm_infra_only:
                reasons.append(
                    f"Detected {minor_b_count} minor agricultural structure(s) (<5% parcel area); accepted as normal farm infrastructure."
                )
            elif wc_tree > 5.0 or wc_water > 0.0:
                reasons.append("Perimeter trees/bunds and minor water channels kept within valid farmland thresholds.")

            evidence_count = sum((1 if positive_wc_farm else 0, 1 if positive_s2_crop else 0, 1 if positive_osm_farm else 0))
            confidence = "HIGH" if evidence_count >= 2 or wc_crop >= 75.0 else "MODERATE"
            score = round(min(0.98, max(0.68, (wc_crop + 0.5 * wc_grass + 0.3 * wc_tree) / 100.0 if wc_ok else 0.78)), 2)

            return {
                "status": "AGRICULTURAL",
                "is_agricultural_valid": True,
                "can_register": True,
                "confidence_level": confidence,
                "suitability_score": score,
                "area_m2": round(area_m2, 1),
                "area_acres": round(area_acres, 4),
                "centroid_lat": round(centroid_lat, 6),
                "centroid_lon": round(centroid_lon, 6),
                "building_count": b_count,
                "minor_farm_structures_count": minor_b_count,
                "building_coverage_pct": b_cov_pct,
                "built_up_pct": effective_built_pct,
                "cropland_pct": wc_crop,
                "vegetation_pct": effective_veg_pct,
                "water_pct": wc_water,
                "mean_ndvi": mean_ndvi,
                "mean_ndbi": mean_ndbi,
                "cloud_cover_pct": cloud_pct,
                "title": "Verified Agricultural Land",
                "farmer_message": "This parcel matches agricultural farmland and is ready for crop, water, and fertilizer guidance.",
                "farmer_message_ta": "இது விவசாய நிலமாக உறுதிப்படுத்தப்பட்டது. பயிர் மற்றும் பாசன ஆலோசனைகளைத் தொடங்கலாம்.",
                "recommended_action": "Continue saving this field.",
                "recommended_action_ta": "இந்த வயலைச் சேமித்து தொடரவும்.",
                "reasons": reasons or ["Satellite land-cover evidence confirms cultivated agricultural land."],
                "data_sources_used": sources_used,
                "missing_or_unavailable_sources": missing_sources,
                "image_acquisition_date": sentinel.get("image_acquisition_date") if s2_ok else None,
                "land_cover_source": worldcover.get("source") if wc_ok else None,
                "building_footprint_source": osm.get("source") if osm_ok else None,
                "building_footprint_date": osm.get("osm_timestamp") if osm_ok else None,
                "limitations": limitations,
                "validated_at": validated_at,
                "retry_recommended": False,
            }

        # 6. Remaining Insufficient / Cloudy / Bare Soil / Tiny Plot -> UNCERTAIN
        if sentinel.get("cloud_only"):
            reasons.append("Recent Sentinel-2 imagery over this parcel had >50% cloud cover.")
        if wc_ok and wc_bare >= 50.0:
            reasons.append(f"Surface appears mostly bare soil ({wc_bare:.1f}%) without confirmed cropland coverage yet.")
        if wc_ok and wc_water >= 50.0:
            reasons.append(f"Area is predominantly water ({wc_water:.1f}%), not cultivated dry/wet crop ground.")
        if area_m2 < 300.0:
            reasons.append("Marked plot is very small (<300 m2) for 10m satellite pixels without detailed footprint mapping.")
        if not reasons:
            reasons.append("Available satellite and footprint layers did not provide strong enough evidence of active farmland.")

        return {
            "status": "UNCERTAIN",
            "is_agricultural_valid": False,
            "can_register": False,
            "confidence_level": "LOW",
            "suitability_score": round(max(0.15, wc_crop / 100.0), 2) if wc_ok else None,
            "area_m2": round(area_m2, 1),
            "area_acres": round(area_acres, 4),
            "centroid_lat": round(centroid_lat, 6),
            "centroid_lon": round(centroid_lon, 6),
            "building_count": b_count,
            "minor_farm_structures_count": minor_b_count,
            "building_coverage_pct": b_cov_pct,
            "built_up_pct": effective_built_pct,
            "cropland_pct": wc_crop,
            "vegetation_pct": effective_veg_pct,
            "water_pct": wc_water,
            "mean_ndvi": mean_ndvi,
            "mean_ndbi": mean_ndbi,
            "cloud_cover_pct": cloud_pct,
            "title": "Could Not Confirm Farmland Yet",
            "farmer_message": (
                "Available satellite imagery or map data is unclear here (due to clouds, bare earth, or a very small border). "
                "Please adjust your field border onto the cultivated area cleanly or try again after a clearer satellite pass."
            ),
            "farmer_message_ta": (
                "மேகமூட்டம் அல்லது தெளிவற்ற தரவு காரணமாக இது விவசாய நிலமா என உறுதிப்படுத்த முடியவில்லை. "
                "வயல் எல்லையைச் சரிசெய்து மீண்டும் முயற்சிக்கவும்."
            ),
            "recommended_action": "Adjust the boundary slightly around your cultivated field or retry verification.",
            "recommended_action_ta": "வயலின் எல்லையைத் தெளிவாக வரைந்து மீண்டும் சரிபார்க்கவும்.",
            "reasons": reasons,
            "data_sources_used": sources_used,
            "missing_or_unavailable_sources": missing_sources,
            "image_acquisition_date": sentinel.get("image_acquisition_date") if s2_ok else None,
            "land_cover_source": worldcover.get("source") if wc_ok else None,
            "building_footprint_source": osm.get("source") if osm_ok else None,
            "building_footprint_date": osm.get("osm_timestamp") if osm_ok else None,
            "limitations": limitations,
            "validated_at": validated_at,
            "retry_recommended": True,
        }

    @classmethod
    def validate_parcel(
        cls,
        boundary_wkt: Optional[str] = None,
        latitude: Optional[float] = None,
        longitude: Optional[float] = None,
        area_acres: Optional[float] = None,
    ) -> Dict[str, Any]:
        """
        Execute authoritative parallel multi-source geospatial validation on a candidate boundary
        or coordinate footprint. Never returns fake AGRICULTURAL when services are unavailable.
        """
        if boundary_wkt and boundary_wkt.strip():
            poly_geo = GeospatialEngine.parse_polygon(boundary_wkt)
            area_info = GeospatialEngine.calculate_geodesic_area(poly_geo)
            centroid_info = GeospatialEngine.get_centroid_and_bbox(poly_geo)
            area_m2 = float(area_info.get("area_sq_meters") or 0.0)
            resolved_acres = float(area_info.get("area_acres") or 0.0)
            c_lat = float(centroid_info["centroid_latitude"])
            c_lon = float(centroid_info["centroid_longitude"])
        elif latitude is not None and longitude is not None:
            poly_geo = _synthesize_polygon_around_point(float(latitude), float(longitude), area_acres=area_acres)
            area_info = GeospatialEngine.calculate_geodesic_area(poly_geo)
            area_m2 = float(area_info.get("area_sq_meters") or 0.0)
            resolved_acres = float(area_acres) if area_acres and float(area_acres) > 0 else float(area_info.get("area_acres") or 0.0)
            c_lat = float(latitude)
            c_lon = float(longitude)
        else:
            raise ValueError("Either boundary_wkt or (latitude, longitude) must be provided for land validation.")

        utm_zone = utm_zone_for_lon(c_lon)
        utm_coords = [latlon_to_utm(lat, lon, zone=utm_zone)[:2] for lon, lat in poly_geo.exterior.coords]
        poly_utm = Polygon(utm_coords)
        if not poly_utm.is_valid:
            poly_utm = poly_utm.buffer(0)
        bbox = list(poly_geo.bounds)

        with concurrent.futures.ThreadPoolExecutor(max_workers=3) as pool:
            f_osm = pool.submit(cls._fetch_osm_evidence, poly_geo, poly_utm, area_m2)
            f_wc = pool.submit(cls._fetch_worldcover_evidence, poly_geo, bbox)
            f_s2 = pool.submit(cls._fetch_sentinel_surface_evidence, poly_geo, bbox)

            osm = f_osm.result()
            worldcover = f_wc.result()
            sentinel = f_s2.result()

        return cls.classify_evidence(
            area_m2=area_m2,
            area_acres=resolved_acres,
            centroid_lat=c_lat,
            centroid_lon=c_lon,
            osm=osm,
            worldcover=worldcover,
            sentinel=sentinel,
        )

    @classmethod
    def record_validation_audit(
        cls,
        db: Session,
        user_id: int,
        validation_result: Dict[str, Any],
        boundary_wkt: Optional[str] = None,
        field_id: Optional[int] = None,
    ) -> models.FieldValidationRecordModel:
        row = models.FieldValidationRecordModel(
            user_id=user_id,
            field_id=field_id,
            boundary_wkt=boundary_wkt,
            centroid_lat=validation_result["centroid_lat"],
            centroid_lon=validation_result["centroid_lon"],
            area_m2=validation_result["area_m2"],
            status=validation_result["status"],
            confidence=validation_result["confidence_level"],
            suitability_score=validation_result.get("suitability_score"),
            building_count=validation_result.get("building_count", 0),
            minor_farm_structures_count=validation_result.get("minor_farm_structures_count", 0),
            building_coverage_pct=validation_result.get("building_coverage_pct", 0.0),
            built_up_pct=validation_result.get("built_up_pct", 0.0),
            cropland_pct=validation_result.get("cropland_pct", 0.0),
            vegetation_pct=validation_result.get("vegetation_pct", 0.0),
            water_pct=validation_result.get("water_pct", 0.0),
            mean_ndvi=validation_result.get("mean_ndvi"),
            mean_ndbi=validation_result.get("mean_ndbi"),
            cloud_cover_pct=validation_result.get("cloud_cover_pct"),
            image_acquisition_date=validation_result.get("image_acquisition_date"),
            footprint_source=validation_result.get("building_footprint_source"),
            footprint_source_date=validation_result.get("building_footprint_date"),
            sources_json=json.dumps(validation_result.get("data_sources_used") or []),
            missing_sources_json=json.dumps(validation_result.get("missing_or_unavailable_sources") or []),
            farmer_message=validation_result.get("farmer_message"),
            farmer_message_ta=validation_result.get("farmer_message_ta"),
            validated_at=utc_now_naive(),
        )
        db.add(row)
        return row

    @classmethod
    def apply_validation_to_field(
        cls,
        field: models.FieldModel,
        validation_result: Dict[str, Any],
        db: Session,
    ) -> models.FieldModel:
        status = validation_result["status"]
        field.land_validation_status = status
        field.land_validation_confidence = validation_result["confidence_level"]
        field.land_validation_score = validation_result.get("suitability_score")
        field.land_validated_at = utc_now_naive()
        field.land_validation_summary = validation_result["farmer_message"]
        field.land_validation_sources_json = json.dumps({
            "sources": validation_result.get("data_sources_used") or [],
            "missing": validation_result.get("missing_or_unavailable_sources") or [],
            "image_acquisition_date": validation_result.get("image_acquisition_date"),
            "footprint_source": validation_result.get("building_footprint_source"),
            "footprint_source_date": validation_result.get("building_footprint_date"),
            "reasons": validation_result.get("reasons") or [],
        })
        if status in ("BUILT_UP", "MIXED"):
            field.status = "Review Needed"
        cls.record_validation_audit(
            db=db,
            user_id=int(field.user_id or 0),
            validation_result=validation_result,
            boundary_wkt=field.boundary,
            field_id=field.id,
        )
        db.commit()
        db.refresh(field)
        return field

    @classmethod
    def ensure_field_validated_for_analysis(
        cls,
        field: models.FieldModel,
        db: Session,
        force_refresh: bool = False,
    ) -> Tuple[bool, Optional[Dict[str, Any]]]:
        """
        Audit an existing registered field before serving agricultural recommendations.
        Returns (allowed: bool, blocking_details: Optional[dict]).
        Never deletes a farmer's field; blocks fabricated agricultural advice when unverified or built-up.
        """
        status = (field.land_validation_status or "UNCERTAIN").upper()
        needs_recheck = force_refresh or status in ("UNCERTAIN", "UNAVAILABLE", None, "")
        if not needs_recheck and field.land_validated_at:
            age = utc_now() - ensure_utc_aware(field.land_validated_at)
            if age > timedelta(days=VALIDATION_RECHECK_DAYS):
                needs_recheck = True

        if needs_recheck and field.latitude is not None and field.longitude is not None:
            try:
                res = cls.validate_parcel(
                    boundary_wkt=field.boundary,
                    latitude=field.latitude,
                    longitude=field.longitude,
                    area_acres=field.area_acres,
                )
                # Preserve existing BUILT_UP/MIXED flag if outage prevented refreshing
                if not (res["status"] == "UNAVAILABLE" and status in ("BUILT_UP", "MIXED")):
                    cls.apply_validation_to_field(field, res, db)
                    status = res["status"]
            except Exception as exc:
                logger.warning("Existing field %s re-validation failed: %s", field.id, exc)

        if status == "AGRICULTURAL":
            return True, None

        blocking_msg = field.land_validation_summary or (
            "This parcel has not been verified as cultivated agricultural land yet. "
            "Agricultural recommendations are paused until verification succeeds."
        )
        return False, {
            "suitability_blocked": True,
            "land_validation_status": status,
            "land_validation_confidence": field.land_validation_confidence or "LOW",
            "farmer_message": blocking_msg,
            "field_id": field.id,
            "field_name": field.name,
        }
