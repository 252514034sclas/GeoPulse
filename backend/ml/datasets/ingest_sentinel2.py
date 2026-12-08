"""
Reusable real Copernicus Sentinel-2 L2A reflectance ingestion pipeline.
Uses GeoPulse's RasterProcessingService primitives (_get_sas_token, _fetch_band_window,
_band_to_reflectance, latlon_to_utm, SENTINEL_CLOUD_SCL_CLASSES) over verified Tamil Nadu
agricultural parcels to extract genuine multi-year NDVI, NDMI, and band reflectance time series.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

import httpx
import numpy as np
import pandas as pd
from shapely import contains_xy
from shapely.geometry import Polygon

from ml.config import RAW_DATA_DIR, SENTINEL2_PARCELS
from services.geospatial_engine import GeospatialEngine
from services.raster_processing_service import (
    PLANETARY_COMPUTER_STAC_URL,
    RasterProcessingService,
    SENTINEL_CLOUD_SCL_CLASSES,
    latlon_to_utm,
    utm_zone_for_lon,
)


def _extract_feature_metrics(
    client: httpx.Client,
    sas_token: str,
    feature: Dict,
    poly_geo: Polygon,
    parcel: Dict,
    max_field_cloud_pct: float = 30.0,
) -> Dict | None:
    props = feature.get("properties", {})
    assets = feature.get("assets", {})
    scene_id = feature.get("id") or "unknown"
    acq_date = str(props.get("datetime") or "")[:10]
    b04_href = (assets.get("B04") or {}).get("href")
    b08_href = (assets.get("B08") or {}).get("href")
    b11_href = (assets.get("B11") or {}).get("href")
    scl_href = (assets.get("SCL") or {}).get("href")
    if not (b04_href and b08_href and b11_href and scl_href):
        return None

    epsg = int(props.get("proj:epsg") or (32600 + utm_zone_for_lon(parcel["lon"])))
    utm_zone = epsg % 100
    utm_coords = [latlon_to_utm(lat, lon, zone=utm_zone)[:2] for lon, lat in poly_geo.exterior.coords]
    poly_utm = Polygon(utm_coords)
    if not poly_utm.is_valid:
        poly_utm = poly_utm.buffer(0)
    min_utm_x, min_utm_y, max_utm_x, max_utm_y = poly_utm.bounds

    scl_raw, scl_meta = RasterProcessingService._fetch_band_window(
        client, scl_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
    )
    scl_h, scl_w = scl_raw.shape
    sx_20, sy_20 = scl_meta["scale_x"], scl_meta["scale_y"]
    xs_20 = scl_meta["origin_x"] + (np.arange(scl_w) + 0.5) * sx_20
    ys_20 = scl_meta["origin_y"] - (np.arange(scl_h) + 0.5) * sy_20
    xx_20, yy_20 = np.meshgrid(xs_20, ys_20)
    mask_20 = contains_xy(poly_utm, xx_20, yy_20)
    total_20 = int(np.sum(mask_20))
    if total_20 == 0:
        return None
    cloud_20 = mask_20 & np.isin(scl_raw, SENTINEL_CLOUD_SCL_CLASSES)
    cloud_field_20_pct = float(np.sum(cloud_20)) / float(total_20) * 100.0
    if cloud_field_20_pct > max_field_cloud_pct or (total_20 - int(np.sum(cloud_20))) < 3:
        return None

    b04_raw, meta_10m = RasterProcessingService._fetch_band_window(
        client, b04_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
    )
    b08_raw, _ = RasterProcessingService._fetch_band_window(
        client, b08_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
    )
    b11_raw, _ = RasterProcessingService._fetch_band_window(
        client, b11_href, min_utm_x, min_utm_y, max_utm_x, max_utm_y, sas_token=sas_token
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

    mask_in_field = contains_xy(poly_utm, xx_10, yy_10)
    cloud_mask = np.isin(scl_10m, SENTINEL_CLOUD_SCL_CLASSES)
    valid_mask = mask_in_field & (~cloud_mask) & (b04_raw > 0) & (b08_raw > 0)
    valid_count = int(np.sum(valid_mask))
    field_pts = max(int(np.sum(mask_in_field)), 1)
    cloud_pct_10 = round(int(np.sum(mask_in_field & cloud_mask)) / field_pts * 100.0, 2)
    if valid_count < 10 or cloud_pct_10 > max_field_cloud_pct:
        return None

    try:
        baseline_val = float(props.get("s2:processing_baseline") or 0.0)
    except (TypeError, ValueError):
        baseline_val = 0.0

    red_refl = RasterProcessingService._band_to_reflectance(b04_raw[valid_mask], baseline_val)
    nir_refl = RasterProcessingService._band_to_reflectance(b08_raw[valid_mask], baseline_val)
    swir_refl = RasterProcessingService._band_to_reflectance(b11_10m[valid_mask], baseline_val)

    ndvi_denom = nir_refl + red_refl
    ndvi_arr = (nir_refl[ndvi_denom > 1e-6] - red_refl[ndvi_denom > 1e-6]) / ndvi_denom[ndvi_denom > 1e-6]
    ndmi_denom = nir_refl + swir_refl
    ndmi_arr = (nir_refl[ndmi_denom > 1e-6] - swir_refl[ndmi_denom > 1e-6]) / ndmi_denom[ndmi_denom > 1e-6]
    if ndvi_arr.size < 10:
        return None

    return {
        "parcel_id": parcel["parcel_id"],
        "hub_id": parcel["hub_id"],
        "crop_hint": parcel["crop_hint"],
        "latitude": parcel["lat"],
        "longitude": parcel["lon"],
        "scene_id": scene_id,
        "acquisition_date": acq_date,
        "mean_ndvi": round(float(np.clip(np.mean(ndvi_arr), -1.0, 1.0)), 4),
        "std_ndvi": round(float(np.std(ndvi_arr)), 4),
        "mean_ndmi": round(float(np.clip(np.mean(ndmi_arr), -1.0, 1.0)), 4),
        "b04_red_refl": round(float(np.mean(red_refl)), 5),
        "b08_nir_refl": round(float(np.mean(nir_refl)), 5),
        "b11_swir_refl": round(float(np.mean(swir_refl)), 5),
        "valid_pixel_count": valid_count,
        "cloud_cover_field_pct": cloud_pct_10,
        "cloud_cover_scene_pct": float(props.get("eo:cloud_cover") or 0.0),
        "mgrs_tile": props.get("s2:mgrs_tile"),
        "processing_baseline": baseline_val,
    }


def ingest_sentinel2_parcel_timeseries(
    parcels: List[Dict] | None = None,
    start_date: str = "2022-01-01",
    end_date: str = "2026-12-07",
    max_scenes_per_parcel: int = 24,
) -> Path:
    parcels = parcels or SENTINEL2_PARCELS
    out_dir = RAW_DATA_DIR / "sentinel2"
    out_dir.mkdir(parents=True, exist_ok=True)
    cache_json = out_dir / "sentinel2_observations.json"
    csv_out = out_dir / "sentinel2_observations.csv"

    existing: Dict[str, Dict] = {}
    if cache_json.exists():
        for rec in json.loads(cache_json.read_text(encoding="utf-8")):
            existing[f"{rec['parcel_id']}__{rec['scene_id']}"] = rec

    with httpx.Client(timeout=30.0) as client:
        sas_token = RasterProcessingService._get_sas_token(client)
        for parcel in parcels:
            poly_geo = GeospatialEngine.parse_polygon(parcel["wkt"])
            bbox = list(poly_geo.bounds)
            search_payload = {
                "collections": ["sentinel-2-l2a"],
                "bbox": bbox,
                "datetime": f"{start_date}T00:00:00Z/{end_date}T23:59:59Z",
                "query": {"eo:cloud_cover": {"lt": 22.0}},
                "sortby": [{"field": "properties.datetime", "direction": "asc"}],
                "limit": 100,
            }
            resp = client.post(f"{PLANETARY_COMPUTER_STAC_URL}/search", json=search_payload, timeout=25)
            resp.raise_for_status()
            features = resp.json().get("features", [])
            if len(features) > max_scenes_per_parcel:
                step = len(features) / float(max_scenes_per_parcel)
                features = [features[int(i * step)] for i in range(max_scenes_per_parcel)]

            for feat in features:
                sid = feat.get("id", "")
                key = f"{parcel['parcel_id']}__{sid}"
                if key in existing:
                    continue
                try:
                    rec = _extract_feature_metrics(client, sas_token, feat, poly_geo, parcel)
                    if rec is not None:
                        existing[key] = rec
                except Exception as exc:
                    print(f"S2 skip {parcel['parcel_id']} {sid}: {exc}")

    all_recs = sorted(existing.values(), key=lambda x: (x["parcel_id"], x["acquisition_date"]))
    cache_json.write_text(json.dumps(all_recs, indent=2), encoding="utf-8")
    df = pd.DataFrame(all_recs)
    df.to_csv(csv_out, index=False)
    return csv_out


if __name__ == "__main__":
    out_csv = ingest_sentinel2_parcel_timeseries()
    df = pd.read_csv(out_csv)
    print(f"SENTINEL-2 REAL PIXELS SAVED: {out_csv} shape={df.shape} parcels={df['parcel_id'].nunique()}")
