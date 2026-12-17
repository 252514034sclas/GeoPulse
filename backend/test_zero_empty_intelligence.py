"""
Comprehensive Zero-Empty-Intelligence & Intelligent Fallback Verification Suite.

Verifies that across live sources, partial inputs, ML model errors, out-of-envelope
coordinates, stale caches, and complete external API outages:
  - No endpoint returns a generic dead-end error (404/503) or empty advice string.
  - Missing satellite pixels never fabricate NDVI numbers (ndvi_value remains None).
  - Historical weather (ERA5-Land 12-hub archive) and historical mandi archives
    (TN Cotton 2010-2025, WFP 2026 Retail context) carry exact timestamps and disclaimers.
  - Disease & pest risk screening executes transparently with spray-lock enforcement.
  - Unsafe operations (offline chemical spraying, zero-area chemical broadcast) stay gated.
"""

import contextlib
import csv
import os
import tempfile
import unittest
from time_utils import utc_now_naive
from unittest import mock

os.environ.setdefault("SECRET_KEY", "geopulse-ci-test-only-random-signing-secret-2026")

from fastapi.testclient import TestClient

import models
from database import SessionLocal, engine
from main import app
from services import historical_archive_service
from services.unified_intelligence_service import InformationType, UnifiedIntelligenceService


@contextlib.contextmanager
def _ensure_archive_csv_fixtures():
    """Provide minimal schema-accurate CSV test fixtures only when raw ML datasets are absent (CI clean checkout)."""
    need_era5 = not os.path.exists(historical_archive_service._ERA5_CSV)
    need_cotton = not os.path.exists(historical_archive_service._TN_COTTON_CSV)
    if not need_era5 and not need_cotton:
        yield
        return

    with tempfile.TemporaryDirectory() as tmpdir:
        patches = []
        if need_era5:
            era5_tmp = os.path.join(tmpdir, "era5_daily_all_hubs.csv")
            with open(era5_tmp, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["hub_id", "hub_name", "state", "latitude", "longitude", "time", "temperature_2m_max", "temperature_2m_min", "precipitation_sum", "et0_fao_evapotranspiration"])
                for day in range(1, 10):
                    writer.writerow(["thanjavur", "Thanjavur", "Tamil Nadu", 10.787, 79.1378, f"2026-11-{day:02d}", 31.4, 24.1, 2.5 if day % 3 == 0 else 0.0, 4.1])
            patches.append(mock.patch.object(historical_archive_service, "_ERA5_CSV", era5_tmp))

        if need_cotton:
            cotton_tmp = os.path.join(tmpdir, "tn_cotton_weekly_2010_2025.csv")
            with open(cotton_tmp, "w", newline="", encoding="utf-8") as fh:
                writer = csv.writer(fh)
                writer.writerow(["district", "year", "week", "price_t0_inr_qtl", "ret_4w"])
                for wk in range(45, 50):
                    writer.writerow(["Salem", 2025, wk, 7120.0 + (wk - 45) * 40.0, 0.015])
            patches.append(mock.patch.object(historical_archive_service, "_TN_COTTON_CSV", cotton_tmp))

        with contextlib.ExitStack() as stack:
            for p in patches:
                stack.enter_context(p)
            historical_archive_service._load_era5_hubs.cache_clear()
            historical_archive_service._load_market_archives.cache_clear()
            try:
                yield
            finally:
                historical_archive_service._load_era5_hubs.cache_clear()
                historical_archive_service._load_market_archives.cache_clear()


class TestZeroEmptyIntelligence(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        models.Base.metadata.create_all(bind=engine)
        cls._ctx = TestClient(app)
        cls.client = cls._ctx.__enter__()

        from datetime import datetime

        ts = int(utc_now_naive().timestamp() * 1000)
        r_a = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"zero_a_{ts}@geopulse.test",
                "password": "StrongPassword#2026",
                "full_name": "Farmer Zero Test",
                "farm_name": "Cauvery Zero Test Farm",
            },
        )
        cls.headers_a = {"Authorization": f"Bearer {r_a.json()['access_token']}"}

        r_b = cls.client.post(
            "/api/v1/auth/register",
            json={
                "email": f"zero_b_{ts}@geopulse.test",
                "password": "StrongPassword#2026",
                "full_name": "Other Farmer",
                "farm_name": "Other Farm",
            },
        )
        cls.headers_b = {"Authorization": f"Bearer {r_b.json()['access_token']}"}

        val_payload = {
            "status": "AGRICULTURAL",
            "is_agricultural_valid": True,
            "can_register": True,
            "confidence_level": "HIGH",
            "suitability_score": 0.92,
            "area_m2": 10000.0,
            "area_acres": 2.47,
            "centroid_lat": 10.7850,
            "centroid_lon": 79.1345,
            "building_count": 0,
            "minor_farm_structures_count": 0,
            "building_coverage_pct": 0.0,
            "built_up_pct": 0.0,
            "cropland_pct": 95.0,
            "vegetation_pct": 95.0,
            "water_pct": 0.0,
            "mean_ndvi": 0.68,
            "mean_ndbi": -0.32,
            "cloud_cover_pct": 5.0,
            "title": "Verified Agricultural Land",
            "farmer_message": "Verified agricultural farmland.",
            "farmer_message_ta": "விவசாய நிலம் உறுதிப்படுத்தப்பட்டது.",
            "recommended_action": "Continue saving this field.",
            "recommended_action_ta": "தொடரவும்.",
            "reasons": ["CI mock cropland confirmation"],
            "data_sources_used": ["Mock CI WorldCover"],
            "missing_or_unavailable_sources": [],
            "limitations": [],
            "validated_at": "2026-12-08T00:00:00+00:00",
            "retry_recommended": False,
        }
        with mock.patch("services.land_validation_service.LandValidationService.validate_parcel", return_value=val_payload):
            f_paddy = cls.client.post(
                "/api/v1/fields/draw",
                params={
                    "name": "Thanjavur Paddy Parcel",
                    "crop_type": "Paddy (Rice)",
                    "boundary_wkt": "POLYGON((79.1335 10.7840, 79.1355 10.7840, 79.1355 10.7860, 79.1335 10.7860, 79.1335 10.7840))",
                    "sowing_date": "2026-09-01",
                    "soil_type": "Clay Loam",
                },
                headers=cls.headers_a,
            )
            assert f_paddy.status_code in (200, 201), f_paddy.text
            cls.field_id = f_paddy.json()["id"]

            f_cotton = cls.client.post(
                "/api/v1/fields/draw",
                params={
                    "name": "Salem Cotton Parcel",
                    "crop_type": "Cotton",
                    "boundary_wkt": "POLYGON((78.1450 11.6633, 78.1470 11.6633, 78.1470 11.6653, 78.1450 11.6653, 78.1450 11.6633))",
                    "sowing_date": "2026-08-15",
                    "soil_type": "Black Cotton",
                },
                headers=cls.headers_a,
            )
            assert f_cotton.status_code in (200, 201), f_cotton.text
            cls.cotton_field_id = f_cotton.json()["id"]

    @classmethod
    def tearDownClass(cls):
        cls._ctx.__exit__(None, None, None)

    def test_01_satellite_health_cloud_outage_never_returns_no_observation_or_fake_ndvi(self):
        """When Copernicus STAC has no pixels and no prior DB pass exists, return canopy screening without fake NDVI."""
        with mock.patch(
            "adapters.copernicus_adapter.CopernicusSentinelAdapter.query_latest_scene",
            return_value={
                "status": "UNAVAILABLE",
                "data_type": "UNAVAILABLE",
                "crop_health_index": None,
                "crop_water_status_index": None,
                "provenance": "Clouds occluded recent Sentinel-2 passes",
            },
        ), mock.patch(
            "services.unified_intelligence_service.OpenMeteoAdapter.get_forecast",
            side_effect=RuntimeError("offline"),
        ):
            res = self.client.get(f"/api/v1/satellite/health/{self.field_id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertIsNone(body["ndvi_value"])
        self.assertEqual(body["data_type"], "CANOPY_SCREENING_FALLBACK")
        self.assertNotIn("No Satellite Observation", body["health_status"])
        self.assertTrue(len(body["layman_advice"]) > 20)

    def test_02_weather_history_outage_falls_back_to_era5_hub_never_503(self):
        """If Open-Meteo Archive fails, /api/v1/weather/history must serve ERA5-Land nearest hub without HTTP 503."""
        with _ensure_archive_csv_fixtures(), mock.patch(
            "adapters.open_meteo_adapter.OpenMeteoAdapter.get_historical",
            return_value={"status": "UNAVAILABLE", "error_note": "Simulated archive outage"},
        ):
            res = self.client.get(f"/api/v1/weather/history?field_id={self.field_id}&days_back=7", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["status"], "HISTORICAL_ARCHIVE_HUB")
        self.assertFalse(body["is_live"])
        self.assertEqual(len(body["daily"]["dates"]), 7)
        self.assertIn("ERA5-Land", body["source"])

    def test_03_mandi_rates_and_prices_zero_404_with_real_historical_archives(self):
        """Missing DB commodity rows never throw 404 or status=UNAVAILABLE; TN Cotton 2010-2025 resolves cleanly."""
        res_rate = self.client.get("/api/v1/mandi/rates/Cotton", headers=self.headers_a)
        self.assertEqual(res_rate.status_code, 200)
        rows = res_rate.json()
        self.assertGreaterEqual(len(rows), 1)
        self.assertGreater(rows[0]["modal_price"], 3000.0)

        with _ensure_archive_csv_fixtures(), mock.patch("adapters.agmarknet_adapter.AgmarknetAdapter.get_mandi_prices", return_value=[]):
            res_price = self.client.get("/api/v1/mandi/prices?commodity=Cotton", headers=self.headers_a)
        self.assertEqual(res_price.status_code, 200)
        p_body = res_price.json()
        self.assertNotEqual(p_body["status"], "UNAVAILABLE")
        self.assertEqual(p_body["status"], "HISTORICAL_FALLBACK")
        self.assertEqual(p_body["fallback_guidance"]["fallback_level"], 3)
        self.assertEqual(p_body["fallback_guidance"]["information_type"], InformationType.HISTORICAL.value)

    def test_04_disease_risk_endpoint_honesty_anti_idor_and_spray_lock(self):
        """Disease risk endpoint returns RULE_BASED_SCREENING, locks sprays when weather offline, and blocks IDOR."""
        idor = self.client.get(f"/api/v1/intelligence/disease-risk/{self.field_id}", headers=self.headers_b)
        self.assertEqual(idor.status_code, 403)

        with mock.patch(
            "services.unified_intelligence_service.OpenMeteoAdapter.get_forecast",
            side_effect=RuntimeError("offline"),
        ), mock.patch(
            "services.unified_intelligence_service.NasaPowerAdapter.get_agroclimatology",
            return_value={"status": "UNAVAILABLE"},
        ):
            res = self.client.get(f"/api/v1/intelligence/disease-risk/{self.field_id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertEqual(body["information_type"], "RULE_BASED_SCREENING")
        self.assertIn(body["risk_level"], ("LOW", "MODERATE", "HIGH"))
        self.assertFalse(body["spray_safe_now"])
        self.assertIn("not a visual leaf pathology diagnosis", body["limitations"].lower())

        # Offline spray window endpoint also holds spray safely
        with mock.patch(
            "services.unified_intelligence_service.OpenMeteoAdapter.get_forecast",
            side_effect=RuntimeError("offline"),
        ), mock.patch(
            "services.unified_intelligence_service.NasaPowerAdapter.get_agroclimatology",
            return_value={"status": "UNAVAILABLE"},
        ):
            sp = self.client.get(f"/api/v1/weather/spray-window?field_id={self.field_id}", headers=self.headers_a)
        self.assertEqual(sp.status_code, 200)
        self.assertFalse(sp.json()["is_safe_now"])
        self.assertIn("Paused", sp.json()["verdict"])

    def test_05_total_outage_plus_ml_failure_unified_intelligence_stays_informative(self):
        """Even if EVERY external feed AND EVERY ML artifact raises, unified intelligence serves safe scientific guidance."""
        with mock.patch(
            "services.unified_intelligence_service.OpenMeteoAdapter.get_forecast",
            side_effect=RuntimeError("offline"),
        ), mock.patch(
            "services.unified_intelligence_service.NasaPowerAdapter.get_agroclimatology",
            return_value={"status": "UNAVAILABLE"},
        ), mock.patch(
            "adapters.agmarknet_adapter.AgmarknetAdapter.get_mandi_prices",
            return_value=[],
        ), mock.patch(
            "ml.inference.service.ml_inference_service.predict_crop_suitability",
            side_effect=RuntimeError("ML broken"),
        ), mock.patch(
            "ml.inference.service.ml_inference_service.predict_yield",
            return_value={"ml_used": False, "fallback_used": True},
        ), mock.patch(
            "ml.inference.service.ml_inference_service.predict_agro_weather_risks",
            side_effect=RuntimeError("ML broken"),
        ):
            res = self.client.get(f"/api/v1/intelligence/unified/{self.field_id}", headers=self.headers_a)
        self.assertEqual(res.status_code, 200)
        data = res.json()
        self.assertEqual(data["status"], "SUCCESS")
        for var_key in ("weather", "soil_moisture", "crop_health", "yield_outlook", "disease_risk", "market"):
            v = data["variables"][var_key]
            self.assertNotEqual(v["display_value"], "Unavailable")
            self.assertIn("limitations", v)
            self.assertIn("prediction_horizon", v)
            self.assertIn("geographic_resolution", v)
        self.assertIn("soil_hydraulic_profile", data["variables"]["soil_moisture"])
        self.assertFalse(data["spraying_detail"]["is_safe_now"])

    def test_06_out_of_envelope_coordinates_graceful_fallback(self):
        """Foreign/out-of-envelope coordinates never crash crop suitability or weather resolution."""
        res = self.client.get(
            "/api/v1/intelligence/crop-recommendation?lat=48.8566&lon=2.3522&soil_type=Loam",
            headers=self.headers_a,
        )
        self.assertEqual(res.status_code, 200)
        body = res.json()
        self.assertTrue(body["fallback_used"])
        self.assertGreaterEqual(len(body["ranked_crops"]), 1)


if __name__ == "__main__":
    unittest.main()
