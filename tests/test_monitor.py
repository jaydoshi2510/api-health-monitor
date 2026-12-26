import tempfile
import unittest
import urllib.error
from pathlib import Path
from unittest.mock import MagicMock

from health_monitor.checker import CheckResult, check_endpoint
from health_monitor.cli import load_config
from health_monitor.store import ResultStore


def fake_opener(status=200, body=b""):
    response = MagicMock()
    response.getcode.return_value = status
    response.read.return_value = body
    response.__enter__.return_value = response
    response.__exit__.return_value = False
    return MagicMock(return_value=response)


class CheckerTests(unittest.TestCase):
    def test_ok_endpoint(self):
        result = check_endpoint("ex", "https://example.com", opener=fake_opener(200))
        self.assertTrue(result.ok)
        self.assertEqual(result.status_code, 200)
        self.assertIsNotNone(result.latency_ms)

    def test_unexpected_status_is_down(self):
        result = check_endpoint("ex", "https://example.com", opener=fake_opener(503))
        self.assertFalse(result.ok)

    def test_http_error_captured(self):
        def opener(req, timeout=None):
            raise urllib.error.HTTPError(req.full_url, 500, "Server Error", {}, None)
        result = check_endpoint("ex", "https://example.com", opener=opener)
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 500)

    def test_expected_text_present_is_up(self):
        result = check_endpoint("ex", "https://example.com",
                                opener=fake_opener(200, b"<title>Example</title>"),
                                expected_text="Example")
        self.assertTrue(result.ok)

    def test_expected_text_missing_is_down_even_with_200(self):
        result = check_endpoint("ex", "https://example.com",
                                opener=fake_opener(200, b"maintenance page"),
                                expected_text="Example")
        self.assertFalse(result.ok)
        self.assertEqual(result.status_code, 200)
        self.assertIn("expected text not found", result.error)

    def test_connection_error_captured(self):
        def opener(req, timeout=None):
            raise urllib.error.URLError("name resolution failed")
        result = check_endpoint("ex", "https://invalid.example", opener=opener)
        self.assertFalse(result.ok)
        self.assertIsNone(result.status_code)
        self.assertIn("name resolution", result.error)


class StoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.store = ResultStore(Path(self.tmp.name) / "health.db")

    def tearDown(self):
        self.store.close()
        self.tmp.cleanup()

    def test_summary_uptime_and_latency(self):
        self.store.record(CheckResult("api", "https://x", True, 200, 100.0))
        self.store.record(CheckResult("api", "https://x", True, 200, 200.0))
        self.store.record(CheckResult("api", "https://x", False, 500, 300.0, "HTTP 500"))
        row = self.store.summary()[0]
        self.assertEqual(row["checks"], 3)
        self.assertAlmostEqual(row["uptime_pct"], 66.67, places=2)
        self.assertEqual(row["avg_latency_ms"], 200.0)

    def test_export_csv(self):
        self.store.record(CheckResult("api", "https://x", True, 200, 50.0))
        out = Path(self.tmp.name) / "out.csv"
        self.assertEqual(self.store.export_csv(out), 1)
        self.assertIn("api,https://x,1,200", out.read_text())


class ConfigTests(unittest.TestCase):
    def test_load_config_validates(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"endpoints": [{"name": "x"}]}')
            with self.assertRaises(ValueError):
                load_config(str(bad))

    def test_load_config_rejects_non_string_expected_text(self):
        with tempfile.TemporaryDirectory() as tmp:
            bad = Path(tmp) / "bad.json"
            bad.write_text('{"endpoints": [{"name": "x", "url": "https://x",'
                           ' "expected_text": 42}]}')
            with self.assertRaises(ValueError):
                load_config(str(bad))


if __name__ == "__main__":
    unittest.main()
