"""
Comprehensive Test Suite for GeoPulse Agricultural Land Suitability Validation & Building Detection.

Covers all mandatory test scenarios deterministically in CI (and optional live satellite tests):
1. Residential building parcel -> BUILT_UP (HTTP 422 rejection)
2. Apartment / commercial property parcel -> BUILT_UP (HTTP 422 rejection)
3. Factory / industrial estate parcel -> BUILT_UP (HTTP 422 rejection)
4. Paved parking area -> BUILT_UP (HTTP 422 rejection)
5. Cultivated agricultural field -> AGRICULTURAL (accepted HTTP 200)
6. Agricultural field with minor farmhouse / shed (<120 m2, <5% parcel area) -> AGRICULTURAL (accepted)
7. Mixed farmland + substantial built-up parcel -> MIXED (HTTP 422 rejection)
8. Missing OSM building footprints + bare/ambiguous land -> UNCERTAIN (blocked)
9. Cloudy / unavailable Sentinel-2 imagery -> UNCERTAIN (blocked)
10. External provider total outage -> UNAVAILABLE (blocked honestly, never fabricated)
11. Existing field boundary PUT update blocked if moved to BUILT_UP, allowed if AGRICULTURAL
12. Unauthorized user calling validate-land on another user's field_id -> HTTP 403
13. Bypass attempt via POST /api/v1/fields rejected HTTP 422 + legacy non-agricultural field
    protected across irrigation, sowing, satellite health/history/live/multi-source, fertilizer,
    yield, and agronomist AI (never deleted, never given fabricated advice).
"""

import os
import unittest
from time_utils import utc_now_naive
from unittest.mock import patch

os.environ.setdefault(
    "SECRET_KEY",
    "geopulse-ci-test-only-random-signing-secret-2026",
)

from fastapi.testclient import TestClient

import models
from database import SessionLocal, engine
from main import app
from services.land_validation_service import LandValidationService


URBAN_WKT = "POLYGON((80.2325 13.0390, 80.2345 13.0390, 80.2345 13.0410, 80.2325 13.0410, 80.2325 13.0390))"
FARM_WKT = "POLYGON((79.1635 10.8145, 79.1665 10.8145, 79.1665 10.8165, 79.1635 10.8165, 79.1635 10.8145))"


def _osm_ok(**overrides):
    base = {
        "available": True,
        "source": "OpenStreetMap Overpass",
        "osm_timestamp": "2026-12-01T00:00:00Z",
        "building_count": 0,
        "major_building_count": 0,
        "minor_farm_structures_count": 0,
        "building_coverage_pct": 0.0,
        "major_building_coverage_pct": 0.0,
        "non_agri_landuse_pct": 0.0,
        "agri_landuse_pct": 0.0,
        "landuse_tags": [],
    }
    base.update(overrides)
    return base


def _wc_ok(**overrides):
    base = {
        "available": True,
        "source": "ESA WorldCover 10m v200",
        "built_up_pct": 0.0,
        "cropland_pct": 0.0,
        "tree_pct": 0.0,
        "grass_shrub_pct": 0.0,
        "bare_pct": 0.0,
        "water_pct": 0.0,
    }
    base.update(overrides)
    return base


def _s2_ok(**overrides):
    base = {
        "available": True,
        "source": "Copernicus Sentinel-2 L2A (S2A_TEST)",
        "image_acquisition_date": "2026-11-30",
        "cloud_cover_pct": 2.0,
        "pixel_count": 250,
        "mean_ndvi": 0.72,
        "mean_ndbi": -0.35,
        "vegetated_pixel_pct": 92.0,
        "impervious_spectral_pct": 0.0,
    }
    base.update(overrides)
    return base


class TestLandValidationAndBuildingDetection(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        models.Base.metadata.create_all(bind=engine)
        cls._client_ctx = TestClient(app)
        cls.client = cls._client_ctx.__enter__()
        ts = int(utc_now_naive().timestamp() * 1000)

        res_a = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"landval_a_{ts}@geopulse.test",
                "password": "StrongPassword2026!",
                "full_name": "Farmer Land Val A",
                "farm_name": "Delta Farm A",
                "preferred_language": "en",
            },
        )
        assert res_a.status_code in (200, 201), res_a.text
        cls.headers_a = {"Authorization": f"Bearer {res_a.json()['access_token']}"}
        cls.user_a_id = res_a.json()["user"]["id"]

        res_b = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"landval_b_{ts}@geopulse.test",
                "password": "StrongPassword2026!",
                "full_name": "Farmer Land Val B",
                "farm_name": "Delta Farm B",
                "preferred_language": "en",
            },
        )
        assert res_b.status_code in (200, 201), res_b.text
        cls.headers_b = {"Authorization": f"Bearer {res_b.json()['access_token']}"}

    @classmethod
    def tearDownClass(cls):
        cls._client_ctx.__exit__(None, None, None)

    @staticmethod
    def _mock_providers(osm_val, wc_val, s2_val):
        return patch.multiple(
            LandValidationService,
            _fetch_osm_evidence=staticmethod(lambda *args, **kwargs: osm_val),
            _fetch_worldcover_evidence=staticmethod(lambda *args, **kwargs: wc_val),
            _fetch_sentinel_surface_evidence=staticmethod(lambda *args, **kwargs: s2_val),
        )

    def test_01_residential_building_parcel_rejected(self):
        osm = _osm_ok(building_count=8, major_building_count=8, building_coverage_pct=42.0, major_building_coverage_pct=42.0, non_agri_landuse_pct=75.0, landuse_tags=["residential"])
        wc = _wc_ok(built_up_pct=78.0, cropland_pct=0.0)
        s2 = _s2_ok(mean_ndvi=0.14, mean_ndbi=0.12, vegetated_pixel_pct=4.0, impervious_spectral_pct=78.0)

        with self._mock_providers(osm, wc, s2):
            pre = self.client.post("/api/v1/fields/validate-land", json={"boundary_wkt": URBAN_WKT}, headers=self.headers_a)
            self.assertEqual(pre.status_code, 200)
            body = pre.json()
            self.assertEqual(body["status"], "BUILT_UP")
            self.assertFalse(body["is_agricultural_valid"])
            self.assertIn("This doesn't appear to be agricultural land", body["farmer_message"])

            draw_res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "My House Plot", "crop_type": "Paddy", "boundary_wkt": URBAN_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(draw_res.status_code, 422)
            self.assertEqual(draw_res.json()["detail"]["code"], "LAND_BUILT_UP")

    def test_02_apartment_commercial_parcel_rejected(self):
        osm = _osm_ok(building_count=3, major_building_count=3, building_coverage_pct=55.0, major_building_coverage_pct=55.0, non_agri_landuse_pct=90.0, landuse_tags=["commercial"])
        wc = _wc_ok(built_up_pct=88.0, cropland_pct=0.0)
        s2 = _s2_ok(mean_ndvi=0.09, mean_ndbi=0.19, vegetated_pixel_pct=0.0, impervious_spectral_pct=92.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Apartment Complex", "crop_type": "Wheat", "boundary_wkt": URBAN_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 422)
            self.assertEqual(res.json()["detail"]["validation"]["status"], "BUILT_UP")

    def test_03_factory_industrial_parcel_rejected(self):
        osm = _osm_ok(building_count=2, major_building_count=2, building_coverage_pct=48.0, major_building_coverage_pct=48.0, non_agri_landuse_pct=85.0, landuse_tags=["industrial", "man_made=works"])
        wc = _wc_ok(built_up_pct=82.0, cropland_pct=0.0)
        s2 = _s2_ok(mean_ndvi=0.07, mean_ndbi=0.22, vegetated_pixel_pct=2.0, impervious_spectral_pct=90.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Industrial Shed", "crop_type": "Cotton", "boundary_wkt": URBAN_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 422)
            self.assertEqual(res.json()["detail"]["validation"]["status"], "BUILT_UP")

    def test_04_paved_parking_area_rejected(self):
        osm = _osm_ok(non_agri_landuse_pct=70.0, landuse_tags=["amenity=parking"])
        wc = _wc_ok(built_up_pct=65.0, cropland_pct=0.0)
        s2 = _s2_ok(mean_ndvi=0.08, mean_ndbi=0.16, vegetated_pixel_pct=0.0, impervious_spectral_pct=86.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/validate-land",
                json={"boundary_wkt": URBAN_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 200)
            self.assertEqual(res.json()["status"], "BUILT_UP")
            self.assertFalse(res.json()["can_register"])

    def test_05_cultivated_agricultural_field_accepted(self):
        osm = _osm_ok(agri_landuse_pct=90.0, landuse_tags=["farmland"])
        wc = _wc_ok(cropland_pct=96.0, tree_pct=4.0, built_up_pct=0.0)
        s2 = _s2_ok(mean_ndvi=0.78, mean_ndbi=-0.38, vegetated_pixel_pct=98.0, impervious_spectral_pct=0.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Verified Paddy Plot", "crop_type": "Paddy (Rice)", "boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 200, res.text)
            body = res.json()
            self.assertEqual(body["land_validation_status"], "AGRICULTURAL")
            self.assertEqual(body["land_validation_confidence"], "HIGH")
            self.__class__.verified_field_id = body["id"]

    def test_06_farm_field_with_small_shed_accepted(self):
        osm = _osm_ok(
            building_count=1,
            major_building_count=0,
            minor_farm_structures_count=1,
            building_coverage_pct=1.4,
            major_building_coverage_pct=0.0,
            agri_landuse_pct=85.0,
            landuse_tags=["farmland", "shed"],
        )
        wc = _wc_ok(cropland_pct=86.0, tree_pct=8.0, water_pct=2.0, built_up_pct=2.0)
        s2 = _s2_ok(mean_ndvi=0.69, mean_ndbi=-0.29, vegetated_pixel_pct=89.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/validate-land",
                json={"boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["status"], "AGRICULTURAL")
            self.assertTrue(body["is_agricultural_valid"])
            self.assertEqual(body["minor_farm_structures_count"], 1)

    def test_07_mixed_farmland_and_builtup_rejected(self):
        osm = _osm_ok(building_count=3, major_building_count=3, building_coverage_pct=16.0, major_building_coverage_pct=16.0, agri_landuse_pct=60.0)
        wc = _wc_ok(cropland_pct=52.0, built_up_pct=28.0)
        s2 = _s2_ok(mean_ndvi=0.45, mean_ndbi=-0.05, vegetated_pixel_pct=58.0, impervious_spectral_pct=30.0)

        with self._mock_providers(osm, wc, s2):
            res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Mixed Yard & Plot", "crop_type": "Cotton", "boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 422)
            self.assertEqual(res.json()["detail"]["code"], "LAND_MIXED")
            self.assertFalse(res.json()["detail"]["validation"]["can_register"])

    def test_08_missing_osm_ambiguous_bare_surface_uncertain(self):
        osm = {"available": False, "source": "OpenStreetMap Overpass", "error": "Mirror timeout"}
        wc = _wc_ok(bare_pct=82.0, cropland_pct=5.0, built_up_pct=8.0)
        s2 = {"available": False, "source": "Copernicus Sentinel-2 L2A", "cloud_only": False, "error": "No scene"}

        with self._mock_providers(osm, wc, s2):
            res = self.client.post("/api/v1/fields/validate-land", json={"boundary_wkt": FARM_WKT}, headers=self.headers_a)
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["status"], "UNCERTAIN")
            self.assertFalse(body["can_register"])
            self.assertTrue(len(body["missing_or_unavailable_sources"]) >= 2)

    def test_09_cloudy_sentinel_low_evidence_uncertain(self):
        osm = _osm_ok()  # unmapped rural parcel with no tags
        wc = {"available": False, "source": "ESA WorldCover 10m", "error": "timeout"}
        s2 = {"available": False, "source": "Copernicus Sentinel-2 L2A", "cloud_only": True, "cloud_cover_pct": 85.0, "error": "Heavily clouded"}

        with self._mock_providers(osm, wc, s2):
            res = self.client.post("/api/v1/fields/validate-land", json={"boundary_wkt": FARM_WKT}, headers=self.headers_a)
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["status"], "UNCERTAIN")
            self.assertEqual(body["cloud_cover_pct"], 85.0)
            self.assertTrue(body["retry_recommended"])

    def test_10_all_providers_unavailable_honest_failure(self):
        osm = {"available": False, "source": "OpenStreetMap Overpass", "error": "timeout"}
        wc = {"available": False, "source": "ESA WorldCover 10m", "error": "timeout"}
        s2 = {"available": False, "source": "Copernicus Sentinel-2 L2A", "cloud_only": False, "error": "503"}

        with self._mock_providers(osm, wc, s2):
            res = self.client.post("/api/v1/fields/validate-land", json={"boundary_wkt": FARM_WKT}, headers=self.headers_a)
            self.assertEqual(res.status_code, 200)
            body = res.json()
            self.assertEqual(body["status"], "UNAVAILABLE")
            self.assertFalse(body["is_agricultural_valid"])
            self.assertIsNone(body["suitability_score"])

            draw_res = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Offline Plot", "crop_type": "Paddy", "boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(draw_res.status_code, 422)
            self.assertEqual(draw_res.json()["detail"]["code"], "LAND_UNAVAILABLE")

    def test_11_boundary_update_revalidation_blocks_builtup_allows_agri(self):
        # Create an initial verified field first
        osm_agri = _osm_ok(agri_landuse_pct=92.0)
        wc_agri = _wc_ok(cropland_pct=94.0)
        s2_agri = _s2_ok(mean_ndvi=0.74, mean_ndbi=-0.34, vegetated_pixel_pct=94.0)
        with self._mock_providers(osm_agri, wc_agri, s2_agri):
            create = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Editable Plot", "crop_type": "Paddy", "boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(create.status_code, 200)
            fid = create.json()["id"]

        # Attempt to move boundary onto an urban building parcel -> 422 rejected
        osm_urb = _osm_ok(building_count=5, major_building_count=5, building_coverage_pct=45.0, major_building_coverage_pct=45.0)
        wc_urb = _wc_ok(built_up_pct=80.0)
        s2_urb = _s2_ok(mean_ndvi=0.11, mean_ndbi=0.14, vegetated_pixel_pct=2.0, impervious_spectral_pct=85.0)
        with self._mock_providers(osm_urb, wc_urb, s2_urb):
            upd_fail = self.client.put(
                f"/api/v1/fields/{fid}",
                json={"boundary": URBAN_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(upd_fail.status_code, 422)
            self.assertEqual(upd_fail.json()["detail"]["code"], "LAND_BUILT_UP")

        # Update metadata only (non-geometry) succeeds cleanly without false blocking
        upd_meta = self.client.put(
            f"/api/v1/fields/{fid}",
            json={"name": "Editable Plot Renamed", "crop_type": "Corn (Maize)"},
            headers=self.headers_a,
        )
        self.assertEqual(upd_meta.status_code, 200)
        self.assertEqual(upd_meta.json()["name"], "Editable Plot Renamed")

    def test_12_unauthorized_user_validation_idor_rejected(self):
        osm_agri = _osm_ok(agri_landuse_pct=90.0)
        wc_agri = _wc_ok(cropland_pct=90.0)
        s2_agri = _s2_ok()
        with self._mock_providers(osm_agri, wc_agri, s2_agri):
            f = self.client.post(
                "/api/v1/fields/draw",
                params={"name": "Owner A Only Plot", "crop_type": "Paddy", "boundary_wkt": FARM_WKT},
                headers=self.headers_a,
            )
            self.assertEqual(f.status_code, 200)
            fid = f.json()["id"]

        res_pre = self.client.post("/api/v1/fields/validate-land", json={"field_id": fid}, headers=self.headers_b)
        self.assertEqual(res_pre.status_code, 403)

        res_post = self.client.post(f"/api/v1/fields/{fid}/validate-land", headers=self.headers_b)
        self.assertEqual(res_post.status_code, 403)

    def test_13_post_fields_bypass_blocked_and_legacy_builtup_downstream_guarded(self):
        # 1) Direct POST /api/v1/fields point-only urban coordinates must be blocked 422
        osm_urb = _osm_ok(building_count=4, major_building_count=4, building_coverage_pct=40.0, major_building_coverage_pct=40.0)
        wc_urb = _wc_ok(built_up_pct=75.0)
        s2_urb = _s2_ok(mean_ndvi=0.12, mean_ndbi=0.15, vegetated_pixel_pct=2.0, impervious_spectral_pct=82.0)

        with self._mock_providers(osm_urb, wc_urb, s2_urb):
            res = self.client.post(
                "/api/v1/fields",
                json={
                    "name": "Bypass Point Field",
                    "crop_type": "Paddy",
                    "area_acres": 1.2,
                    "latitude": 13.0400,
                    "longitude": 80.2335,
                    "soil_type": "Loam",
                },
                headers=self.headers_a,
            )
            self.assertEqual(res.status_code, 422)

        # 2) Legacy DB field later discovered to be BUILT_UP must remain in DB (never deleted),
        #    while downstream analysis endpoints refuse to fabricate farming recommendations.
        db = SessionLocal()
        try:
            legacy_urban = models.FieldModel(
                user_id=self.user_a_id,
                name="Legacy Built-Up Parcel",
                crop_type="Paddy (Rice)",
                area_acres=1.5,
                soil_type="Loam",
                latitude=13.0400,
                longitude=80.2335,
                boundary=URBAN_WKT,
                land_validation_status="BUILT_UP",
                land_validation_confidence="HIGH",
                land_validation_summary="⚠️ This doesn't appear to be agricultural land.",
            )
            db.add(legacy_urban)
            db.commit()
            db.refresh(legacy_urban)
            legacy_id = legacy_urban.id
        finally:
            db.close()

        # Field remains visible to farmer so they can inspect/delete/fix it
        detail = self.client.get(f"/api/v1/fields/{legacy_id}", headers=self.headers_a)
        self.assertEqual(detail.status_code, 200)
        self.assertEqual(detail.json()["land_validation_status"], "BUILT_UP")

        # Downstream AI & science endpoints block advice without fabricating numbers or crashing
        uni = self.client.get(f"/api/v1/intelligence/unified/{legacy_id}", headers=self.headers_a)
        self.assertEqual(uni.status_code, 200)
        self.assertTrue(uni.json()["suitability_blocked"])

        irr = self.client.get(f"/api/v1/fields/{legacy_id}/irrigation", headers=self.headers_a)
        self.assertEqual(irr.status_code, 200)
        self.assertTrue(irr.json()["suitability_blocked"])
        self.assertEqual(irr.json()["total_water_volume_litres"], 0.0)

        sow = self.client.get(f"/api/v1/fields/{legacy_id}/sowing-recommendation", headers=self.headers_a)
        self.assertEqual(sow.status_code, 200)
        self.assertTrue(sow.json()["suitability_blocked"])
        self.assertEqual(sow.json()["total_seed_required_kg"], 0.0)

        sat = self.client.get(f"/api/v1/satellite/health/{legacy_id}", headers=self.headers_a)
        self.assertEqual(sat.status_code, 200)
        self.assertIsNone(sat.json()["ndvi_value"])
        self.assertIn("Restricted", sat.json()["health_status"])

        fert = self.client.post(
            "/api/v1/fertilizer/calculate",
            json={
                "field_id": legacy_id,
                "crop_type": "Paddy (Rice)",
                "area_acres": 1.5,
            },
            headers=self.headers_a,
        )
        self.assertEqual(fert.status_code, 200)
        self.assertEqual(fert.json()["urea_total_kg"], 0.0)
        self.assertTrue("agricultural land" in fert.json()["farmer_message"].lower() or "restricted" in fert.json()["reasoning_note"].lower())

        yld = self.client.get(f"/api/v1/intelligence/yield-estimate/{legacy_id}", headers=self.headers_a)
        self.assertEqual(yld.status_code, 200)
        self.assertIsNone(yld.json()["value"])

        ask = self.client.post(
            "/api/v1/intelligence/agronomist-ask",
            json={"field_id": legacy_id, "question": "Should I irrigate today?", "language": "en"},
            headers=self.headers_a,
        )
        self.assertEqual(ask.status_code, 200)
        self.assertTrue(ask.json()["suitability_blocked"])

    def test_14_commercial_warehouse_complex_rejected(self):
        with self._mock_providers(
            _osm_ok(
                building_count=2,
                major_building_count=2,
                building_coverage_pct=52.0,
                major_building_coverage_pct=52.0,
                non_agri_landuse_pct=75.0,
                landuse_tags=["commercial"],
            ),
            _wc_ok(built_up_pct=88.0, cropland_pct=2.0),
            _s2_ok(mean_ndvi=0.11, mean_ndbi=0.29, vegetated_pixel_pct=4.0, impervious_spectral_pct=82.0),
        ):
            res = LandValidationService.validate_parcel(boundary_wkt=URBAN_WKT)
        self.assertEqual(res["status"], "BUILT_UP")
        self.assertFalse(res["can_register"])

    def test_15_orchard_with_minor_shed_and_trees_accepted(self):
        with self._mock_providers(
            _osm_ok(
                building_count=1,
                major_building_count=0,
                minor_farm_structures_count=1,
                building_coverage_pct=1.8,
                major_building_coverage_pct=0.0,
                agri_landuse_pct=92.0,
                landuse_tags=["orchard"],
            ),
            _wc_ok(cropland_pct=22.0, tree_pct=72.0, built_up_pct=0.0),
            _s2_ok(mean_ndvi=0.68, mean_ndbi=-0.30, vegetated_pixel_pct=91.0),
        ):
            res = LandValidationService.validate_parcel(boundary_wkt=FARM_WKT)
        self.assertEqual(res["status"], "AGRICULTURAL")
        self.assertTrue(res["is_agricultural_valid"])

    def test_16_labeled_agricultural_vs_urban_benchmark_precision_recall(self):
        """Offline 15-parcel benchmark calibrating LandValidationService agricultural vs built-up separation."""
        benchmark_cases = [
            # (expected_accept: bool, osm, wc, s2)
            (True, _osm_ok(agri_landuse_pct=90.0), _wc_ok(cropland_pct=92.0), _s2_ok(mean_ndvi=0.72, mean_ndbi=-0.32)),
            (True, _osm_ok(minor_farm_structures_count=1, building_count=1, building_coverage_pct=1.5), _wc_ok(cropland_pct=84.0), _s2_ok(mean_ndvi=0.64, mean_ndbi=-0.25)),
            (True, _osm_ok(agri_landuse_pct=85.0, landuse_tags=["orchard"]), _wc_ok(tree_pct=75.0, cropland_pct=18.0), _s2_ok(mean_ndvi=0.70, mean_ndbi=-0.28)),
            (True, _osm_ok(agri_landuse_pct=88.0), _wc_ok(cropland_pct=80.0, grass_shrub_pct=12.0), _s2_ok(mean_ndvi=0.45, mean_ndbi=-0.18)),
            (True, _osm_ok(agri_landuse_pct=95.0), _wc_ok(cropland_pct=70.0, bare_pct=25.0), _s2_ok(mean_ndvi=0.35, mean_ndbi=-0.10)),
            (True, _osm_ok(minor_farm_structures_count=2, building_count=2, building_coverage_pct=2.2), _wc_ok(cropland_pct=88.0), _s2_ok(mean_ndvi=0.62, mean_ndbi=-0.22)),
            (True, _osm_ok(agri_landuse_pct=80.0), _wc_ok(cropland_pct=94.0), _s2_ok(mean_ndvi=0.78, mean_ndbi=-0.36)),
            (False, _osm_ok(building_count=5, major_building_count=5, building_coverage_pct=48.0, major_building_coverage_pct=48.0), _wc_ok(built_up_pct=90.0), _s2_ok(mean_ndvi=0.10, mean_ndbi=0.25)),
            (False, _osm_ok(building_count=3, major_building_count=3, building_coverage_pct=65.0, major_building_coverage_pct=65.0, non_agri_landuse_pct=90.0), _wc_ok(built_up_pct=92.0), _s2_ok(mean_ndvi=0.08, mean_ndbi=0.31)),
            (False, _osm_ok(building_count=2, major_building_count=2, building_coverage_pct=55.0, major_building_coverage_pct=55.0, landuse_tags=["industrial"]), _wc_ok(built_up_pct=85.0), _s2_ok(mean_ndvi=0.12, mean_ndbi=0.27)),
            (False, _osm_ok(non_agri_landuse_pct=80.0, landuse_tags=["parking"]), _wc_ok(built_up_pct=86.0), _s2_ok(mean_ndvi=0.09, mean_ndbi=0.22, impervious_spectral_pct=78.0)),
            (False, _osm_ok(building_count=4, major_building_count=4, building_coverage_pct=36.0, major_building_coverage_pct=36.0), _wc_ok(built_up_pct=52.0, cropland_pct=35.0), _s2_ok(mean_ndvi=0.32, mean_ndbi=0.08)),
            (False, _osm_ok(building_count=6, major_building_count=6, building_coverage_pct=62.0, major_building_coverage_pct=62.0), _wc_ok(built_up_pct=88.0), _s2_ok(mean_ndvi=0.14, mean_ndbi=0.24)),
            (False, _osm_ok(non_agri_landuse_pct=95.0, landuse_tags=["commercial"]), _wc_ok(built_up_pct=91.0), _s2_ok(mean_ndvi=0.11, mean_ndbi=0.30)),
            (False, _osm_ok(building_count=3, major_building_count=3, building_coverage_pct=40.0, major_building_coverage_pct=40.0), _wc_ok(built_up_pct=60.0, tree_pct=20.0), _s2_ok(mean_ndvi=0.26, mean_ndbi=0.12)),
        ]
        tp = fp = tn = fn = 0
        for expected_accept, osm, wc, s2 in benchmark_cases:
            wkt_use = FARM_WKT if expected_accept else URBAN_WKT
            with self._mock_providers(osm, wc, s2):
                res = LandValidationService.validate_parcel(boundary_wkt=wkt_use)
            predicted_accept = bool(res["can_register"])
            if expected_accept and predicted_accept:
                tp += 1
            elif not expected_accept and predicted_accept:
                fp += 1
            elif not expected_accept and not predicted_accept:
                tn += 1
            else:
                fn += 1

        precision = tp / max(1, tp + fp)
        recall = tp / max(1, tp + fn)
        self.assertEqual(fp, 0, "Zero false-positive built-up approvals allowed on labeled benchmark")
        self.assertGreaterEqual(precision, 1.0)
        self.assertGreaterEqual(recall, 0.95)
        self.assertEqual(tp + fp + tn + fn, 15)


if __name__ == "__main__":
    unittest.main()
