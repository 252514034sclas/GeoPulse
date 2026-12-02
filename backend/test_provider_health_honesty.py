"""Provider health honesty regression tests.

These tests protect the rule that an unavailable or unconfigured provider must
never be reported as HEALTHY. Network providers are forced offline so the suite
is deterministic and CI-safe; the Bhoonidhi and AGMARKNET probes are exercised
through injected fakes that mirror the real adapter contract.
"""

import unittest
from unittest import mock

from services.provider_health_monitor import ProviderHealthMonitor

BHOONIDHI = "ISRO / NRSC Bhoonidhi Indian Earth Observation"
AGMARKNET = "AGMARKNET / data.gov.in Mandi Market Registry"


class _FakeBhoonidhi:
    def __init__(self, configured, token, collections=None, error=None):
        self.is_configured = configured
        self._token = token
        self._collections = collections or []
        self._last_error = error

    def authenticate(self, force=False):
        return self._token

    def get_collections(self):
        return self._collections


class _FakeAgmarknet:
    def __init__(self, configured, prices=None):
        self.is_configured = configured
        self._prices = prices or []

    def get_mandi_prices(self, commodity=None, district=None):
        return self._prices


def _offline_httpx():
    return mock.patch("httpx.Client", side_effect=RuntimeError("simulated network outage"))


class TestProviderHealthHonesty(unittest.TestCase):
    def setUp(self):
        ProviderHealthMonitor._health_cache.clear()

    def _run(self, bhoonidhi_cls, agmarknet_cls):
        with _offline_httpx(), mock.patch(
            "adapters.isro_bhoonidhi_adapter.IsroBhoonidhiAdapter", bhoonidhi_cls
        ), mock.patch("adapters.agmarknet_adapter.AgmarknetAdapter", agmarknet_cls):
            return ProviderHealthMonitor.get_summary()

    def _by_name(self, summary, name):
        return next(p for p in summary["providers"] if p["provider_name"] == name)

    def test_unconfigured_providers_are_not_healthy(self):
        summary = self._run(
            lambda *a, **k: _FakeBhoonidhi(configured=False, token=None),
            lambda *a, **k: _FakeAgmarknet(configured=False),
        )
        bhoonidhi = self._by_name(summary, BHOONIDHI)
        agmarknet = self._by_name(summary, AGMARKNET)

        self.assertEqual(bhoonidhi["status"], "NOT_CONFIGURED")
        self.assertEqual(agmarknet["status"], "NOT_CONFIGURED")
        self.assertEqual(bhoonidhi["data_records_retrieved"], 0)
        self.assertEqual(agmarknet["data_records_retrieved"], 0)
        self.assertIsNotNone(bhoonidhi["failure_reason"])
        self.assertIsNotNone(agmarknet["failure_reason"])
        self.assertNotEqual(summary["status"], "OPERATIONAL")
        self.assertEqual(summary["not_configured_providers_count"], 2)

    def test_bhoonidhi_auth_failure_is_down_not_healthy(self):
        summary = self._run(
            lambda *a, **k: _FakeBhoonidhi(
                configured=True, token=None, error="401 invalid credentials"
            ),
            lambda *a, **k: _FakeAgmarknet(configured=False),
        )
        bhoonidhi = self._by_name(summary, BHOONIDHI)
        self.assertEqual(bhoonidhi["status"], "DOWN")
        self.assertIn("401", bhoonidhi["failure_reason"])
        self.assertEqual(summary["status"], "PARTIAL_OUTAGE")

    def test_bhoonidhi_live_collections_report_healthy_with_real_count(self):
        collections = [{"collection_id": "ResourceSat-2_LISS3_L2"} for _ in range(63)]
        summary = self._run(
            lambda *a, **k: _FakeBhoonidhi(
                configured=True, token="real-token", collections=collections
            ),
            lambda *a, **k: _FakeAgmarknet(configured=False),
        )
        bhoonidhi = self._by_name(summary, BHOONIDHI)
        self.assertEqual(bhoonidhi["status"], "HEALTHY")
        self.assertEqual(bhoonidhi["data_records_retrieved"], 63)

    def test_configured_agmarknet_with_only_fallback_data_is_not_healthy(self):
        fallback = [
            {"commodity": "Paddy", "modal_price_per_quintal": 2203.0, "is_live": False}
        ]
        summary = self._run(
            lambda *a, **k: _FakeBhoonidhi(configured=False, token=None),
            lambda *a, **k: _FakeAgmarknet(configured=True, prices=fallback),
        )
        agmarknet = self._by_name(summary, AGMARKNET)
        self.assertEqual(agmarknet["status"], "DOWN")
        self.assertIn("no live records", agmarknet["failure_reason"])

    def test_agmarknet_live_records_report_healthy(self):
        live = [
            {"commodity": "Paddy", "modal_price_per_quintal": 2203.0, "is_live": True}
        ]
        summary = self._run(
            lambda *a, **k: _FakeBhoonidhi(configured=False, token=None),
            lambda *a, **k: _FakeAgmarknet(configured=True, prices=live),
        )
        agmarknet = self._by_name(summary, AGMARKNET)
        self.assertEqual(agmarknet["status"], "HEALTHY")
        self.assertEqual(agmarknet["data_records_retrieved"], 1)


if __name__ == "__main__":
    unittest.main()
