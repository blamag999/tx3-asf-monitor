import base64
import json
import os
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import adguard


class _MockAdGuardHandler(BaseHTTPRequestHandler):
    expected_auth = "Basic " + base64.b64encode(b"admin:super-secret-pass").decode("ascii")

    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.headers.get("Authorization") != self.expected_auth:
            self.send_response(401)
            self.end_headers()
            return
        if self.path == "/control/status":
            payload = {
                "version": "v1.0.1",
                "dns_addresses": ["192.168.31.11"],
                "dns_port": 53,
                "http_port": 3003,
                "protection_enabled": True,
                "running": True,
            }
        elif self.path == "/control/stats":
            payload = {
                "num_dns_queries": 2500,
                "num_blocked_filtering": 375,
                "avg_processing_time": 0.00425,
            }
        else:
            self.send_response(404)
            self.end_headers()
            return
        body = json.dumps(payload).encode("utf-8")
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


class AdGuardTest(unittest.TestCase):
    def test_unconfigured_returns_safe_defaults(self):
        with tempfile.TemporaryDirectory() as tmp:
            missing = Path(tmp) / "adguard.json"
            with patch.object(adguard, "CREDENTIALS_PATH", missing), \
                 patch.dict(os.environ, {}, clear=False), \
                 patch.object(adguard, "unit_state", return_value="active"):
                os.environ.pop("CREDENTIALS_DIRECTORY", None)
                summary = adguard.fetch_summary()
        self.assertFalse(summary["configured"])
        self.assertFalse(summary["api_ok"])
        self.assertEqual(summary["service"], "active")
        self.assertEqual(summary["dns"], "192.168.31.11:53")
        self.assertEqual(summary["web_url"], "http://192.168.31.11:3003")

    def test_authenticated_summary_and_no_credential_leak(self):
        server = HTTPServer(("127.0.0.1", 0), _MockAdGuardHandler)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

        base_url = f"http://127.0.0.1:{server.server_port}"
        with tempfile.TemporaryDirectory() as tmp:
            cred_file = Path(tmp) / "adguard-api"
            cred_file.write_text(json.dumps({
                "url": base_url,
                "web_url": "http://192.168.31.11:3003",
                "username": "admin",
                "password": "super-secret-pass",
            }), encoding="utf-8")
            with patch.dict(os.environ, {"CREDENTIALS_DIRECTORY": tmp}), \
                 patch.object(adguard, "unit_state", return_value="active"):
                summary = adguard.fetch_summary()

        serialized = json.dumps(summary)
        self.assertNotIn("super-secret-pass", serialized)
        self.assertNotIn("admin", serialized)
        self.assertTrue(summary["configured"])
        self.assertTrue(summary["api_ok"])
        self.assertTrue(summary["running"])
        self.assertTrue(summary["protection_enabled"])
        self.assertEqual(summary["version"], "v1.0.1")
        self.assertEqual(summary["queries"], 2500)
        self.assertEqual(summary["blocked"], 375)
        self.assertEqual(summary["blocked_percent"], 15.0)
        self.assertEqual(summary["latency_ms"], 4.25)
        self.assertEqual(summary["web_url"], "http://192.168.31.11:3003")

    def test_invalid_metrics_and_nonlocal_endpoint(self):
        config = {"url": "http://127.0.0.1:3003", "web_url": "http://127.0.0.1:3003",
                  "username": "test", "password": "fixture"}
        stats = {"num_dns_queries": float("inf"), "num_blocked_filtering": 2 ** 53,
                 "avg_processing_time": float("nan")}
        with patch.object(adguard, "unit_state"), patch.object(adguard, "_get_json", side_effect=[{}, stats]):
            summary = adguard.fetch_summary(config)
        self.assertTrue(summary["api_ok"])
        for key in ("queries", "blocked", "blocked_percent", "latency_ms"):
            self.assertIsNone(summary[key])
        config["url"] = "https://example.test:3003"
        with patch.object(adguard, "unit_state"), patch.object(adguard, "_get_json") as get:
            self.assertFalse(adguard.fetch_summary(config)["api_ok"])
            get.assert_not_called()

    def test_declines_redirect_callback(self):
        handler = adguard.NoRedirects()
        self.assertIsNone(handler.redirect_request(None, None, 302, None, {}, "https://example.test/"))

    def test_auth_failure_sets_api_ok_false_without_leaking(self):
        server = HTTPServer(("127.0.0.1", 0), _MockAdGuardHandler)
        self.addCleanup(server.server_close)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(thread.join, 2)
        self.addCleanup(server.shutdown)

        config = {
            "url": f"http://127.0.0.1:{server.server_port}",
            "web_url": "http://192.168.31.11:3003",
            "username": "admin",
            "password": "wrong-password",
        }
        with patch.object(adguard, "unit_state", return_value="active"):
            summary = adguard.fetch_summary(config=config)
        serialized = json.dumps(summary)
        self.assertNotIn("wrong-password", serialized)
        self.assertTrue(summary["configured"])
        self.assertFalse(summary["api_ok"])
        self.assertIsNone(summary["queries"])


if __name__ == "__main__":
    unittest.main()
