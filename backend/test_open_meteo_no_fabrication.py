"""Open-Meteo integration contract tests.

These tests are deterministic (no network) and protect the P0 data-integrity rule:
missing upstream measurements must surface as ``None``/``UNAVAILABLE``, never as a
plausible constant. They also verify the historical archive parsing and the labelled
cache fallback.
"""

import unittest
from unittest import mock

from adapters.open_meteo_adapter import OpenMeteoAdapter


class FakeResponse:
    def __init__(self, status_code=200, payload=None):
        self.status_code = status_code
        self._payload = payload or {}

    def json(self):
        return self._payload


class TestOpenMeteoNoFabrication(unittest.TestCase):
    def setUp(self):
        OpenMeteoAdapter._verified_cache.clear()

    def test_missing_variables_are_none_not_constants(self):
        payload = {
            "current": {"time": "2026-12-01T10:00", "temperature_2m": 30.0},
            "hourly": {},
            "daily": {},
            "utc_offset_seconds": 19800,
            "timezone": "Asia/Kolkata",
        }
        with mock.patch("httpx.Client.get", return_value=FakeResponse(200, payload)):
            res = OpenMeteoAdapter.get_forecast(10.0, 78.0)

        self.assertEqual(res["status"], "LIVE_SUCCESS")
        self.assertEqual(res["temperature_c"], 30.0)
        # Every omitted variable must be None, not 58.0 / 8.5 / 0.32 / 4.2 etc.
        for key in [
            "humidity_percent",
            "precipitation_mm",
            "wind_speed_kmh",
            "wind_gusts_kmh",
            "wind_direction_deg",
            "cloud_cover_pct",
            "uv_index",
            "et0_fao_evapotranspiration_mm",
            "soil_moisture_topsoil",
            "soil_moisture_rootzone",
            "rain_next_24h_mm",
            "rain_next_48h_mm",
            "precipitation_probability_pct",
        ]:
            self.assertIsNone(res.get(key), f"{key} must be None when upstream omits it")

    def test_response_without_current_temperature_is_unavailable(self):
        payload = {"current": {"time": "2026-12-01T10:00"}, "hourly": {}, "daily": {}}
        with mock.patch("httpx.Client.get", return_value=FakeResponse(200, payload)):
            res = OpenMeteoAdapter.get_forecast(11.0, 77.0)

        self.assertEqual(res["status"], "UNAVAILABLE")
        self.assertIsNone(res["temperature_c"])
        self.assertIsNone(res["precipitation_mm"])
        self.assertIsNone(res["wind_speed_kmh"])

    def test_outage_without_cache_is_unavailable_and_null(self):
        with mock.patch("httpx.Client.get", side_effect=Exception("simulated outage")):
            res = OpenMeteoAdapter.get_forecast(12.3456, 76.5432)

        self.assertEqual(res["status"], "UNAVAILABLE")
        self.assertFalse(res["is_live"])
        self.assertIsNone(res["temperature_c"])
        self.assertIsNone(res["humidity_percent"])
        self.assertIsNone(res["et0_fao_evapotranspiration_mm"])
        self.assertIsNone(res["soil_moisture_rootzone"])

    def test_outage_uses_labelled_verified_cache(self):
        payload = {
            "current": {
                "time": "2026-12-01T10:00",
                "temperature_2m": 27.5,
                "relative_humidity_2m": 64.0,
                "precipitation": 0.2,
                "wind_speed_10m": 9.0,
            },
            "hourly": {},
            "daily": {},
            "utc_offset_seconds": 19800,
            "timezone": "Asia/Kolkata",
        }
        with mock.patch("httpx.Client.get", return_value=FakeResponse(200, payload)):
            live = OpenMeteoAdapter.get_forecast(13.0, 80.0)
        self.assertEqual(live["status"], "LIVE_SUCCESS")

        with mock.patch("httpx.Client.get", side_effect=Exception("simulated outage")):
            cached = OpenMeteoAdapter.get_forecast(13.0, 80.0)

        self.assertEqual(cached["status"], "CACHED_PREVIOUS_OBSERVATION")
        self.assertTrue(cached["is_cached"])
        self.assertFalse(cached["is_live"])
        self.assertEqual(cached["temperature_c"], 27.5)
        self.assertIn("Cached", cached["data_freshness_label"])

    def test_historical_parses_reanalysis(self):
        payload = {
            "timezone": "Asia/Kolkata",
            "daily": {
                "time": ["2026-11-24", "2026-11-25"],
                "temperature_2m_max": [29.8, 30.2],
                "temperature_2m_min": [24.7, 25.1],
                "precipitation_sum": [11.1, 0.0],
                "et0_fao_evapotranspiration": [2.91, 3.2],
                "weather_code": [63, 1],
            },
            "hourly": {
                "time": ["2026-11-24T00:00", "2026-11-24T01:00"],
                "temperature_2m": [25.0, 24.8],
                "relative_humidity_2m": [88, 90],
                "precipitation": [0.4, 0.1],
                "soil_moisture_0_to_7cm": [0.31, 0.312],
                "soil_moisture_7_to_28cm": [0.29, 0.291],
            },
        }
        with mock.patch("httpx.Client.get", return_value=FakeResponse(200, payload)):
            hist = OpenMeteoAdapter.get_historical(10.7905, 78.7047, days_back=7)

        self.assertEqual(hist["status"], "LIVE_SUCCESS")
        self.assertIn("ERA5", hist["data_provenance"])
        self.assertEqual(len(hist["daily"]), 2)
        self.assertEqual(hist["daily"][0]["temp_max_c"], 29.8)
        self.assertEqual(hist["daily"][0]["precipitation_sum_mm"], 11.1)
        self.assertEqual(hist["daily"][0]["weather_code"], 63)
        self.assertEqual(len(hist["hourly"]), 2)
        self.assertEqual(hist["hourly"][0]["soil_moisture_0_7cm_m3m3"], 0.31)

    def test_historical_invalid_coordinates(self):
        hist = OpenMeteoAdapter.get_historical(95.0, 200.0, days_back=7)
        self.assertEqual(hist["status"], "INVALID_COORDINATES")
        self.assertEqual(hist["daily"], [])

    def test_historical_outage_503_and_timeout_never_fabricate(self):
        with mock.patch("httpx.Client.get", return_value=FakeResponse(503, {"error": True})):
            res_503 = OpenMeteoAdapter.get_historical(10.7905, 78.7047, days_back=7)
        self.assertEqual(res_503["status"], "UNAVAILABLE")
        self.assertFalse(res_503["is_live"])
        self.assertEqual(res_503["daily"], [])
        self.assertEqual(res_503["hourly"], [])
        self.assertIn("503", res_503["error_note"])

        with mock.patch("httpx.Client.get", side_effect=TimeoutError("read timed out")):
            res_to = OpenMeteoAdapter.get_historical(10.7905, 78.7047, days_back=7)
        self.assertEqual(res_to["status"], "UNAVAILABLE")
        self.assertFalse(res_to["is_live"])
        self.assertEqual(res_to["daily"], [])
        self.assertIn("timed out", res_to["error_note"])


if __name__ == "__main__":
    unittest.main()
