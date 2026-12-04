"""Targeted integration tests for CP V8 Final Integration."""
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

CP_DIR = Path(__file__).resolve().parent.parent
REPO_DIR = CP_DIR.parent
if str(CP_DIR) not in sys.path:
    sys.path.insert(0, str(CP_DIR))
if str(REPO_DIR / "backup") not in sys.path:
    sys.path.insert(0, str(REPO_DIR / "backup"))

import admin  # noqa: E402
import home_server  # noqa: E402
import password_lifecycle as pl  # noqa: E402
import recovery_envelope as re_env  # noqa: E402


class TestCpV8Integration(unittest.TestCase):
    def test_format_dotnet_timespan(self):
        self.assertEqual(home_server.format_dotnet_timespan("1.02:03:04"), "1d 2h 3m")
        self.assertEqual(home_server.format_dotnet_timespan("00:00:30"), "< 1m")
        self.assertIsNone(home_server.format_dotnet_timespan("invalid"))
        self.assertIsNone(home_server.format_dotnet_timespan(None))

    def test_tailscale_has_no_device_link(self):
        with mock.patch("home_server.subprocess.run", side_effect=FileNotFoundError):
            ts = home_server.collect_tailscale()
        self.assertEqual(ts["admin_url"], "https://login.tailscale.com/admin/machines")
        self.assertNotIn("device_url", ts)

    def test_encryption_on_off_on_and_rotation(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = root / "encryption.json"
            reg = root / "passwords.json"
            with self.assertRaises(ValueError):
                pl.enable_encryption(cfg, reg, None)
            res1 = pl.enable_encryption(cfg, reg, "UserPass123!")
            self.assertTrue(res1["enabled"])
            self.assertTrue(res1["initialized"])
            pl.disable_encryption(cfg)
            self.assertFalse(pl.get_encryption_enabled(cfg, reg))
            res2 = pl.enable_encryption(cfg, reg, None)
            self.assertTrue(res2["enabled"])
            self.assertFalse(res2["initialized"])
            self.assertEqual(res2["active_id"], res1["active_id"])
            rot = pl.rotate_password(reg, "NewUserPass456!")
            self.assertEqual(rot["generation_count"], 2)
            st = pl.lifecycle_status(config_path=cfg, registry_path=reg, backup_dir=root, cloud_inventory_complete=False)
            old_gen = [g for g in st["generations"] if not g["active"]][0]
            self.assertFalse(old_gen["deletable"])
            self.assertEqual(old_gen["reason"], "cloud_inventory_incomplete")

    def test_recovery_key_export_import(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            cfg = root / "encryption.json"
            reg = root / "passwords.json"
            pl.enable_encryption(cfg, reg, "UserPass123!")
            exported = re_env.export_envelope(reg, "RecoverySecret99!")
            self.assertTrue(exported["filename"].endswith(".tx3key.json"))
            reg2 = root / "restored_passwords.json"
            imported = re_env.import_envelope(exported["content_bytes"], "RecoverySecret99!", reg2)
            self.assertEqual(imported["generation_count"], 1)

    def test_admin_validates_new_actions(self):
        cmd, _ = admin.validate({"action": "radio-toggle", "confirm": True, "args": {"id": "wifi", "enabled": False, "force": True}})
        self.assertEqual(cmd, [])
        cmd2, _ = admin.validate({"action": "optimization-apply", "confirm": True, "args": {"id": "cpufreq"}})
        self.assertEqual(cmd2, [])
        with self.assertRaises(ValueError):
            admin.validate({"action": "optimization-apply", "confirm": True, "args": {"id": "pcp"}})


if __name__ == "__main__":
    unittest.main()
