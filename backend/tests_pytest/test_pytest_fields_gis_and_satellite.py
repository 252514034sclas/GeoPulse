"""Pytest geospatial, land-validation, provider resilience, and non-fabricated NDVI/NDMI tests."""
from __future__ import annotations

import numpy as np
import pytest
from fastapi.testclient import TestClient

from services.geospatial_engine import GeospatialEngine
from services.land_validation_service import LandValidationService
from services.raster_processing_service import RasterProcessingService


@pytest.mark.integration
def test_field_crud_geojson_spatial_query_and_duplicate_guard(client: TestClient, farmer_factory, agri_validation_stub) -> None:
    farmer = farmer_factory()
    headers = farmer["headers"]
    wkt_poly = "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))"

    # Negative/invalid schema inputs rejected cleanly
    bad_coords = client.post(
        "/api/v1/fields",
        headers=headers,
        json={"name": "Bad Lat", "crop_type": "Paddy", "area_acres": 2.0, "latitude": 120.0, "longitude": 79.16},
    )
    assert bad_coords.status_code == 422

    bad_area = client.post(
        "/api/v1/fields",
        headers=headers,
        json={"name": "Zero Area", "crop_type": "Paddy", "area_acres": 0.0, "latitude": 10.8155, "longitude": 79.1645},
    )
    assert bad_area.status_code == 422

    created = client.post(
        "/api/v1/fields/draw",
        headers=headers,
        params={"name": "Delta Block 1", "crop_type": "Paddy (Rice)", "soil_type": "Loam", "boundary_wkt": wkt_poly},
    )
    assert created.status_code == 200
    field = created.json()
    fid = field["id"]
    assert field["area_acres"] > 0
    assert field["land_validation_status"] == "AGRICULTURAL"

    # Duplicate name or overlapping polygon must be blocked
    dup = client.post(
        "/api/v1/fields/draw",
        headers=headers,
        params={"name": "Delta Block 1", "crop_type": "Paddy (Rice)", "soil_type": "Loam", "boundary_wkt": wkt_poly},
    )
    assert dup.status_code in (400, 409)

    geojson = client.get("/api/v1/fields/geojson", headers=headers)
    assert geojson.status_code == 200
    fc = geojson.json()
    assert fc["type"] == "FeatureCollection"
    assert len(fc["features"]) == 1

    inside = client.post("/api/v1/fields/spatial-query", headers=headers, params={"lat": 10.8155, "lon": 79.1645})
    assert inside.status_code == 200
    assert any(f["id"] == fid for f in inside.json())

    outside = client.post("/api/v1/fields/spatial-query", headers=headers, params={"lat": 11.5000, "lon": 78.5000})
    assert outside.status_code == 200
    assert outside.json() == []

    updated = client.put(f"/api/v1/fields/{fid}", headers=headers, json={"sowing_date": "2026-10-12", "status": "Healthy"})
    assert updated.status_code == 200
    assert updated.json()["sowing_date"] == "2026-10-12"

    deleted = client.delete(f"/api/v1/fields/{fid}", headers=headers)
    assert deleted.status_code == 200
    assert client.get(f"/api/v1/fields/{fid}", headers=headers).status_code == 404


def test_self_intersecting_polygon_rejected(client: TestClient, farmer_factory) -> None:
    farmer = farmer_factory()
    bowtie = "POLYGON ((79.10 10.80, 79.12 10.82, 79.12 10.80, 79.10 10.82, 79.10 10.80))"
    res = client.post(
        "/api/v1/fields/draw",
        headers=farmer["headers"],
        params={"name": "Invalid Bowtie", "crop_type": "Cotton", "boundary_wkt": bowtie},
    )
    assert res.status_code == 400
    assert "invalid" in res.text.lower() or "cross" in res.text.lower()

    with pytest.raises(ValueError):
        GeospatialEngine.parse_polygon(bowtie)


def test_land_validation_blocks_builtup_and_mixed_parcels(client: TestClient, farmer_factory, monkeypatch: pytest.MonkeyPatch) -> None:
    farmer = farmer_factory()

    def _builtup(**kwargs):
        return {
            "status": "BUILT_UP",
            "is_agricultural_valid": False,
            "can_register": False,
            "confidence_level": "HIGH",
            "suitability_score": 0.1,
            "area_m2": 10000.0,
            "area_acres": 2.47,
            "centroid_lat": 10.785,
            "centroid_lon": 79.1345,
            "building_count": 8,
            "minor_farm_structures_count": 0,
            "building_coverage_pct": 52.0,
            "built_up_pct": 78.0,
            "cropland_pct": 0.0,
            "vegetation_pct": 5.0,
            "water_pct": 0.0,
            "mean_ndvi": 0.12,
            "mean_ndbi": 0.28,
            "cloud_cover_pct": 5.0,
            "title": "Built-up Land Detected",
            "farmer_message": "Buildings cover this parcel.",
            "farmer_message_ta": "கட்டிடங்கள் கண்டறியப்பட்டுள்ளன.",
            "recommended_action": "Select farmland instead.",
            "recommended_action_ta": "விவசாய நிலத்தைத் தேர்ந்தெடுக்கவும்.",
            "reasons": ["Urban buildings detected."],
            "data_sources_used": ["ESA WorldCover 10m (2.0.0)"],
            "missing_or_unavailable_sources": [],
            "image_acquisition_date": "2026-11-30",
            "land_cover_source": "ESA WorldCover 10m (2.0.0)",
            "building_footprint_source": "OpenStreetMap Overpass",
            "building_footprint_date": "2026-12-01",
            "limitations": [],
            "validated_at": "2026-12-15T00:00:00Z",
            "retry_recommended": False,
        }

    monkeypatch.setattr(LandValidationService, "validate_parcel", staticmethod(_builtup))
    val_res = client.post(
        "/api/v1/fields/validate-land",
        headers=farmer["headers"],
        json={"latitude": 10.785, "longitude": 79.1345},
    )
    assert val_res.status_code == 200
    assert val_res.json()["status"] == "BUILT_UP"
    assert val_res.json()["can_register"] is False

    save_res = client.post(
        "/api/v1/fields",
        headers=farmer["headers"],
        json={"name": "City Mall Roof", "crop_type": "Paddy", "area_acres": 2.4, "latitude": 10.785, "longitude": 79.1345},
    )
    assert save_res.status_code == 422
    assert "LAND_BUILT_UP" in save_res.text


@pytest.mark.nonfabrication
def test_sentinel2_reflectance_math_ndvi_ndmi_and_cloud_nonfabrication(monkeypatch: pytest.MonkeyPatch) -> None:
    # Verify ESA Processing Baseline 04.00+ offset (-1000.0) reflectance math exactly.
    raw_red = np.array([[2000.0, 2000.0], [0.0, 1500.0]], dtype=np.float64)
    raw_nir = np.array([[6000.0, 6000.0], [3000.0, 5500.0]], dtype=np.float64)
    raw_swir = np.array([[3000.0, 3000.0], [2000.0, 3000.0]], dtype=np.float64)

    red_r = RasterProcessingService._band_to_reflectance(raw_red, baseline_val=5.13)
    nir_r = RasterProcessingService._band_to_reflectance(raw_nir, baseline_val=5.13)
    swir_r = RasterProcessingService._band_to_reflectance(raw_swir, baseline_val=5.13)

    assert np.isclose(red_r[0, 0], 0.1)
    assert np.isclose(nir_r[0, 0], 0.5)
    assert np.isclose(swir_r[0, 0], 0.2)
    assert np.isclose(red_r[1, 0], 0.0)  # Clamped non-negative after -1000 offset

    # Verify legacy pre-04.00 baseline skips -1000 offset.
    red_legacy = RasterProcessingService._band_to_reflectance(np.array([[2000.0]]), baseline_val=2.14)
    assert np.isclose(red_legacy[0, 0], 0.2)

    expected_ndvi = (0.5 - 0.1) / (0.5 + 0.1)
    expected_ndmi = (0.5 - 0.2) / (0.5 + 0.2)
    calc_ndvi = (nir_r[0, 0] - red_r[0, 0]) / (nir_r[0, 0] + red_r[0, 0])
    calc_ndmi = (nir_r[0, 0] - swir_r[0, 0]) / (nir_r[0, 0] + swir_r[0, 0])
    assert np.isclose(calc_ndvi, expected_ndvi, atol=1e-6)
    assert np.isclose(calc_ndmi, expected_ndmi, atol=1e-6)

    # Verify when STAC discovers zero candidate scenes, RasterProcessingService NEVER invents pixels.
    monkeypatch.setattr(RasterProcessingService, "_get_sas_token", staticmethod(lambda client: "dummy-sas"))
    monkeypatch.setattr(RasterProcessingService, "_search_stac_candidates", staticmethod(lambda client, bbox, days_back: []))
    out = RasterProcessingService.process_field_raster(
        field_id=99,
        boundary_wkt="POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        latitude=10.8155,
        longitude=79.1645,
    )
    assert out["status"] == "UNAVAILABLE"
    assert out["data_type"] == "UNAVAILABLE"
    assert "field_statistics" not in out


@pytest.mark.integration
def test_satellite_and_provider_outages_degrade_honestly_without_500(
    client: TestClient, farmer_factory, agri_validation_stub, monkeypatch: pytest.MonkeyPatch
) -> None:
    farmer = farmer_factory()
    created = client.post(
        "/api/v1/fields",
        headers=farmer["headers"],
        json={
            "name": "Cloudy Field Check",
            "crop_type": "Paddy (Rice)",
            "soil_type": "Loam",
            "area_acres": 2.0,
            "sowing_date": "2026-10-10",
            "latitude": 10.8155,
            "longitude": 79.1645,
            "boundary": "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))",
        },
    )
    fid = created.json()["id"]

    monkeypatch.setattr(
        RasterProcessingService,
        "process_field_raster",
        staticmethod(lambda **kwargs: {"status": "UNAVAILABLE", "data_type": "UNAVAILABLE", "reason": "Simulated 100% cloud cover", "rejected_scenes": []}),
    )

    health = client.get(f"/api/v1/satellite/health/{fid}", headers=farmer["headers"])
    assert health.status_code == 200
    hdata = health.json()
    assert hdata["ndvi_value"] is None
    assert hdata["contract"]["result_type"] in {"RULE_BASED", "SCIENTIFICALLY_CALCULATED", "HISTORICAL_ESTIMATE"}
    assert hdata["contract"]["fallback_used"] is True

    moist = client.get(f"/api/v1/satellite/moisture/{fid}", headers=farmer["headers"])
    assert moist.status_code == 200
    assert moist.json()["information_type"] != "MEASURED"

    hist = client.get(f"/api/v1/satellite/history/{fid}", headers=farmer["headers"])
    assert hist.status_code == 200

    multi = client.get(f"/api/v1/satellite/multi-source/{fid}", headers=farmer["headers"])
    assert multi.status_code == 200


def test_overpass_mirror_success_returns_source_without_nameerror(monkeypatch: pytest.MonkeyPatch) -> None:
    """Regression guard for DEF-015: Overpass 200 mirror race must propagate mirror URL cleanly."""
    import httpx
    from shapely.geometry import Polygon
    from services.land_validation_service import latlon_to_utm, utm_zone_for_lon

    poly_geo = GeospatialEngine.parse_polygon(
        "POLYGON ((79.1640 10.8150, 79.1650 10.8150, 79.1650 10.8160, 79.1640 10.8160, 79.1640 10.8150))"
    )
    zone = utm_zone_for_lon(poly_geo.centroid.x)
    poly_utm = Polygon([latlon_to_utm(lat, lon, zone=zone)[:2] for lon, lat in poly_geo.exterior.coords])

    class _FakeResp:
        status_code = 200

        @staticmethod
        def json():
            return {"osm3s": {"timestamp_osm_base": "2026-12-01T00:00:00Z"}, "elements": []}

    class _FakeClient:
        def __init__(self, *args, **kwargs):
            pass

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def post(self, url, data=None):
            return _FakeResp()

    monkeypatch.setattr(httpx, "Client", _FakeClient)
    out = LandValidationService._fetch_osm_evidence(poly_geo, poly_utm, poly_utm.area)
    assert out["available"] is True
    assert "OpenStreetMap Overpass" in out["source"]
    assert "http" in out["source"]
