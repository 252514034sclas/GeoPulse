import ast
import pathlib
import unittest
from datetime import datetime, timedelta, timezone
from unittest.mock import patch

from services.provider_health_monitor import ProviderHealthMonitor


NOW = datetime(2026, 12, 5, 12, 0, tzinfo=timezone.utc)


class ProviderHealthTimestampTests(unittest.TestCase):
    def freshness(self, timestamp: str) -> str:
        with patch("services.provider_health_monitor.utc_now", return_value=NOW):
            return ProviderHealthMonitor.calculate_freshness_label(timestamp)

    def test_freshness_accepts_naive_utc(self):
        timestamp = (NOW - timedelta(seconds=1)).replace(tzinfo=None).isoformat()
        self.assertEqual(self.freshness(timestamp), "Live")

    def test_freshness_accepts_z_suffix_and_fractional_seconds(self):
        timestamp = "2026-12-05T11:59:59.123456Z"
        self.assertEqual(self.freshness(timestamp), "Live")

    def test_freshness_converts_explicit_offset_to_utc(self):
        timestamp = "2026-12-05T17:29:59.123456+05:30"
        self.assertEqual(self.freshness(timestamp), "Live")

    def test_freshness_marks_future_timestamps_as_forecast(self):
        timestamp = (NOW + timedelta(minutes=5)).isoformat()
        self.assertEqual(self.freshness(timestamp), "Forecast")

    def test_freshness_reports_hours_and_days(self):
        two_hours_old = (NOW - timedelta(hours=2)).isoformat()
        one_day_old = (NOW - timedelta(hours=26)).isoformat()
        self.assertEqual(self.freshness(two_hours_old), "Updated 2 hours ago")
        self.assertEqual(
            self.freshness(one_day_old),
            "Latest available satellite observation (1d ago)",
        )

    def test_freshness_handles_unparseable_timestamps(self):
        self.assertEqual(self.freshness("not-a-timestamp"), "Observation timestamped")

    def test_backend_runtime_contains_no_datetime_utcnow(self):
        backend_root = pathlib.Path(__file__).resolve().parent
        scan_dirs = [
            backend_root / "main.py",
            backend_root / "models.py",
            *(backend_root / "services").glob("*.py"),
            *(backend_root / "adapters").glob("*.py"),
            *(backend_root / "scripts").glob("*.py"),
        ]
        found = []
        for path in scan_dirs:
            if not path.is_file():
                continue
            tree = ast.parse(path.read_text(encoding="utf-8"), filename=str(path))
            for node in ast.walk(tree):
                if (
                    isinstance(node, ast.Attribute)
                    and node.attr == "utcnow"
                    and isinstance(node.value, ast.Name)
                    and node.value.id == "datetime"
                ):
                    found.append(f"{path.name}:{node.lineno}")
        self.assertEqual(found, [], f"Deprecated datetime.utcnow calls remain: {found}")


if __name__ == "__main__":
    unittest.main()
