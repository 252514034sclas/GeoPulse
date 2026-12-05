import unittest

from services.provider_health_monitor import ProviderHealthMonitor
from time_utils import utc_now


class ProviderHealthTimestampTests(unittest.TestCase):
    def test_freshness_accepts_naive_utc(self):
        timestamp = utc_now().replace(tzinfo=None).isoformat()
        self.assertEqual(ProviderHealthMonitor.calculate_freshness_label(timestamp), "Live")

    def test_freshness_accepts_z_suffix_and_fractional_seconds(self):
        timestamp = utc_now().strftime("%Y-%m-%dT%H:%M:%S.%fZ")
        self.assertEqual(ProviderHealthMonitor.calculate_freshness_label(timestamp), "Live")

    def test_freshness_accepts_explicit_utc_offset(self):
        timestamp = utc_now().isoformat()
        self.assertEqual(ProviderHealthMonitor.calculate_freshness_label(timestamp), "Live")


if __name__ == "__main__":
    unittest.main()
