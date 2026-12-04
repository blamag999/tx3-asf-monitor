import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HELPER_PATH = Path(__file__).resolve().parent.parent / "helpers" / "tx3-cockpit-home.py"
spec = importlib.util.spec_from_file_location("tx3_cockpit_home", HELPER_PATH)
home = importlib.util.module_from_spec(spec)
spec.loader.exec_module(home)


class TestHomeHelper(unittest.TestCase):
    def test_status_never_leaks_secrets_and_isolates_missing_services(self):
        with mock.patch.object(home, "_unit_state", return_value="unknown"), \
             mock.patch.object(home.common, "discover_default_gateway", return_value=None), \
             mock.patch.object(home.common, "discover_lan_ip", return_value="10.0.0.5"), \
             mock.patch.object(home.common, "run_cmd", side_effect=FileNotFoundError):
            buf = io.StringIO()
            with mock.patch.object(sys, "stdout", buf):
                home.cmd_status()
            out = json.loads(buf.getvalue())
            self.assertTrue(out["ok"])
            self.assertEqual(out["asf"]["state"], "missing")
            self.assertEqual(out["tailscale"]["state"], "missing")
            self.assertEqual(out["cr8806"]["state"], "unconfigured")
            self.assertNotIn("password", buf.getvalue().lower())

    def test_adguard_protection_requires_root_and_confirm(self):
        with mock.patch.object(home.common, "require_root", side_effect=PermissionError("Root privileges required")):
            with self.assertRaises(PermissionError):
                home.cmd_adguard_protection()

        with mock.patch.object(home.common, "require_root"), \
             mock.patch.object(home.common, "read_json_stdin", return_value={"enabled": True}):
            with self.assertRaises(ValueError):
                home.cmd_adguard_protection()


if __name__ == "__main__":
    unittest.main()
