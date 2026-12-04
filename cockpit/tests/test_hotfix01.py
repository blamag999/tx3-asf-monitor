import importlib.util
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[2]
HELPERS = ROOT / "cockpit" / "helpers"
BACKUP_DIR = ROOT / "backup"
if str(BACKUP_DIR) not in sys.path:
    sys.path.insert(0, str(BACKUP_DIR))


def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)  # type: ignore[union-attr]
    return mod


class TestHotfix01(unittest.TestCase):
    def test_f01_f08_manifests_and_theme(self):
        orders = {}
        for pkg in (
            "cockpit-compact-overview",
            "cockpit-home-server",
            "cockpit-backup",
            "cockpit-optimization",
            "cockpit-maintenance",
        ):
            m = json.loads((ROOT / "cockpit" / "dist" / pkg / "manifest.json").read_text(encoding="utf-8"))
            self.assertIn("dashboard", m)
            self.assertNotIn("tools", m)
            self.assertNotIn("unsafe-eval", m.get("content-security-policy", ""))
            orders[pkg] = m["dashboard"]["index"]["order"]
        self.assertEqual(orders["cockpit-compact-overview"], 10)
        self.assertTrue((ROOT / "cockpit" / "shared" / "theme.js").is_file())

    def test_f02_maintenance_logs_and_status(self):
        maint_helper = _load("tx3_cockpit_maintenance", HELPERS / "tx3-cockpit-maintenance.py")
        out = {}
        with mock.patch.object(maint_helper.common, "emit_json", side_effect=lambda d: out.update(d)):
            maint_helper.cmd_logs()
        self.assertTrue(out["ok"])
        self.assertIsInstance(out["logs"], list)

    def test_f05_f06_f07_home_helper(self):
        home = _load("tx3_cockpit_home", HELPERS / "tx3-cockpit-home.py")
        self.assertEqual(home.format_dotnet_timespan("2.04:15:30"), "2d 4h 15m")
        self.assertEqual(home.format_dotnet_timespan("00:00:45"), "< 1m")
        self.assertIsNone(home.format_dotnet_timespan("00:00:00"))
        self.assertIsNone(home.format_dotnet_timespan("invalid"))

        with mock.patch.object(home.common, "run_cmd") as rc:
            rc.return_value = mock.Mock(returncode=0, stdout=json.dumps({
                "BackendState": "Running",
                "Self": {"TailscaleIPs": ["100.64.0.10"], "DNSName": "tx3.ts.net."},
                "Peer": {},
            }))
            ts = home._collect_tailscale()
        self.assertNotIn("device_url", ts)
        self.assertEqual(ts["admin_url"], "https://login.tailscale.com/admin/machines")

    def test_f10_password_lifecycle_and_safe_cleanup(self):
        import password_lifecycle as pl

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cfg = d / "encryption.json"
            reg = d / "passwords.json"
            bdir = d / "backups"
            bdir.mkdir()

            res1 = pl.enable_encryption(cfg, reg, password="FirstPassword123!")
            self.assertTrue(res1["enabled"])
            g1 = res1["active_id"]

            res2 = pl.rotate_password(reg, "SecondPassword456!")
            g2 = res2["active_id"]
            self.assertNotEqual(g1, g2)

            # Offline cloud inventory blocks deletion
            with self.assertRaises(PermissionError):
                pl.delete_generation(reg, g1, config_path=cfg, backup_dir=bdir, cloud_inventory_complete=False)

            # Complete cloud inventory with zero references allows deletion of non-active g1
            del_res = pl.delete_generation(reg, g1, config_path=cfg, backup_dir=bdir, cloud_inventory_complete=True)
            self.assertEqual(del_res["deleted"], g1)

            # Disable affects future backups only, retains registry
            self.assertFalse(pl.disable_encryption(cfg)["enabled"])
            self.assertTrue(reg.is_file())

    def test_f12_recovery_envelope_export_import_and_tamper(self):
        import password_lifecycle as pl
        import recovery_envelope as re_env

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            cfg = d / "encryption.json"
            reg = d / "passwords.json"
            reg_restored = d / "passwords.restored.json"
            pl.enable_encryption(cfg, reg, password="BackupPass123!")

            exported = re_env.export_envelope(reg, "RecoveryPass789!")
            self.assertTrue(re_env.ENVELOPE_NAME_RE.fullmatch(exported["filename"]))

            # Tamper test
            tampered = bytearray(exported["content_bytes"])
            tampered[-10] ^= 0x01
            with self.assertRaises(PermissionError):
                re_env.import_envelope(bytes(tampered), "RecoveryPass789!", reg_restored)

            # Valid import
            imp = re_env.import_envelope(exported["content_bytes"], "RecoveryPass789!", reg_restored)
            self.assertEqual(imp["active_id"], exported["active_id"])

    def test_f11_ota_discovery_offline_and_semver(self):
        maint_helper = _load("tx3_cockpit_maintenance", HELPERS / "tx3-cockpit-maintenance.py")
        self.assertEqual(maint_helper._parse_cockpit_semver("cockpit-v1.2.3"), (1, 2, 3))
        self.assertIsNone(maint_helper._parse_cockpit_semver("panel-v1.5.7"))

        with mock.patch.object(maint_helper, "_fetch_bounded", side_effect=maint_helper.urllib.error.URLError("offline")):
            res = maint_helper._discover_online_release("cockpit-v1.0.0")
        self.assertEqual(res["online_status"], "offline")
        self.assertFalse(res["update_available"])


if __name__ == "__main__":
    unittest.main()
