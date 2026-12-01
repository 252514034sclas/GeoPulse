"""Protect mandi-price and JWT configuration data integrity."""

import os
import unittest
from unittest import mock

from adapters.agmarknet_adapter import (
    AgmarknetAdapter,
    DATA_GOV_IN_BASE_URL,
)
from services.auth_service import get_secret_key


class FakeResponse:
    def __init__(self, payload, status_code=200):
        self._payload = payload
        self.status_code = status_code

    def raise_for_status(self):
        if self.status_code >= 400:
            import httpx
            raise httpx.HTTPStatusError("upstream error", request=None, response=None)

    def json(self):
        return self._payload


class TestMandiDataIntegrity(unittest.TestCase):
    def test_no_api_key_returns_no_sample_prices(self):
        with mock.patch.dict(os.environ, {"AGMARKNET_API_KEY": "", "DATA_GOV_IN_API_KEY": ""}, clear=False):
            adapter = AgmarknetAdapter()
        self.assertFalse(adapter.is_configured)
        self.assertEqual(adapter.get_mandi_prices(), [])

    def test_missing_price_fields_are_not_filled_with_defaults(self):
        record = {
            "state": "Tamil Nadu",
            "district": "Thanjavur",
            "market": "Test Market",
            "commodity": "Paddy",
            "arrival_date": "01/12/2026",
            "min_price": "2100",
            "max_price": "2300",
            # modal_price deliberately absent
        }
        with mock.patch.dict(os.environ, {"DATA_GOV_IN_API_KEY": "valid-test-key"}):
            adapter = AgmarknetAdapter()
        with mock.patch("httpx.get", return_value=FakeResponse({"records": [record]})) as request:
            self.assertEqual(adapter.get_mandi_prices(), [])
        self.assertEqual(request.call_args.args[0], DATA_GOV_IN_BASE_URL)

    def test_valid_upstream_prices_are_returned_without_invented_trend(self):
        record = {
            "state": "Tamil Nadu",
            "district": "Thanjavur",
            "market": "Test Market",
            "commodity": "Paddy",
            "variety": "Common",
            "arrival_date": "01/12/2026",
            "min_price": "2100",
            "max_price": "2300",
            "modal_price": "2200",
        }
        with mock.patch.dict(os.environ, {"DATA_GOV_IN_API_KEY": "valid-test-key"}):
            adapter = AgmarknetAdapter()
        with mock.patch("httpx.get", return_value=FakeResponse({"records": [record]})) as request:
            prices = adapter.get_mandi_prices(commodity="Paddy", district="Thanjavur", state="Tamil Nadu")
        self.assertEqual(len(prices), 1)
        self.assertEqual(prices[0]["modal_price_per_quintal"], 2200.0)
        self.assertIsNone(prices[0]["price_change"])
        self.assertIsNone(prices[0]["trend"])
        self.assertTrue(prices[0]["is_live"])
        params = request.call_args.kwargs["params"]
        self.assertEqual(params["filters[State]"], "Tamil Nadu")
        self.assertEqual(params["filters[District]"], "Thanjavur")
        self.assertEqual(params["filters[Commodity]"], "Paddy")

    def test_inconsistent_price_range_is_rejected(self):
        record = {
            "state": "Tamil Nadu", "district": "Thanjavur",
            "market": "Test Market", "commodity": "Paddy",
            "arrival_date": "01/12/2026",
            "min_price": "2300", "max_price": "2100", "modal_price": "2200",
        }
        with mock.patch.dict(os.environ, {"DATA_GOV_IN_API_KEY": "valid-test-key"}):
            adapter = AgmarknetAdapter()
        with mock.patch("httpx.get", return_value=FakeResponse({"records": [record]})):
            self.assertEqual(adapter.get_mandi_prices(), [])

    def test_upstream_error_returns_empty_list(self):
        with mock.patch.dict(os.environ, {"DATA_GOV_IN_API_KEY": "valid-test-key"}):
            adapter = AgmarknetAdapter()
        with mock.patch("httpx.get", side_effect=TimeoutError("offline")):
            self.assertEqual(adapter.get_mandi_prices(), [])


class TestJwtSecretConfiguration(unittest.TestCase):
    def test_missing_secret_is_rejected(self):
        with mock.patch.dict(os.environ, {"SECRET_KEY": ""}):
            with self.assertRaises(RuntimeError):
                get_secret_key()

    def test_known_example_secret_is_rejected(self):
        with mock.patch.dict(os.environ, {
            "SECRET_KEY": "geopulse_agricultural_intelligence_secret_key_change_in_production_2026"
        }):
            with self.assertRaises(RuntimeError):
                get_secret_key()

    def test_generated_secret_is_accepted(self):
        with mock.patch.dict(os.environ, {"SECRET_KEY": "random-generated-secret-value-1234567890"}):
            self.assertEqual(get_secret_key(), "random-generated-secret-value-1234567890")


if __name__ == "__main__":
    unittest.main()
