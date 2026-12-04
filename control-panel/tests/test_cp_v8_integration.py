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
import backup_ops  # noqa: E402
import home_server  # noqa: E402
import system_auth  # noqa: E402
import password_lifecycle as pl  # noqa: E402
import recovery_envelope as re_env  # noqa: E402


class TestCpV8Integration(unittest.TestCase):
    def test_format_dotnet_timespan(self):
        self.assertEqual(home_server.format_dotnet_timespan("1.02:03:04"), "1d 2h 3m")
        self.assertEqual(home_server.format_dotnet_timespan("00:00:30"), "< 1m")
        self.assertIsNone(home_server.format_dotnet_timespan("invalid"))
        self.assertIsNone(home_server.format_dotnet_timespan(None))

    def test_home_config_projection_excludes_unrelated_fields(self):
        with tempfile.TemporaryDirectory() as directory:
            config = Path(directory) / "home-server.json"
            config.write_text(json.dumps({
                "router_host": "192.168.1.1", "router_port": 443,
                "router_url": "https://operator:secret@192.168.1.1/?token=secret",
                "adguard_password": "secret",
            }))
            with mock.patch.object(home_server, "HOME_CONFIG_PATH", config):
                self.assertEqual(home_server.public_config(), {
                    "router_host": "192.168.1.1", "router_port": 443, "router_url": None,
                })

    def test_account_policy_denies_root_service_accounts_and_password_locks(self):
        admin = mock.Mock(pw_name="operator", pw_uid=1000, pw_gid=1000, pw_shell="/bin/bash")
        with mock.patch.object(system_auth.pwd, "getpwnam", return_value=admin), \
             mock.patch.object(system_auth.grp, "getgrnam", return_value=mock.Mock(gr_gid=27)), \
             mock.patch.object(system_auth.os, "getgrouplist", return_value=[1000, 27]), \
             mock.patch.object(system_auth.os, "access", return_value=True), \
             mock.patch.object(Path, "read_text", side_effect=("UID_MIN 1000", "/bin/bash") * 5), \
             mock.patch.object(Path, "exists", return_value=False), \
             mock.patch.object(system_auth.subprocess, "run") as status, \
             mock.patch.object(system_auth, "pam_check", return_value=True) as pam:
            status.return_value.stdout = b"operator L"
            self.assertFalse(system_auth.authorized("operator"))
            pam.assert_not_called()
            status.return_value.stdout = b"operator P"
            self.assertTrue(system_auth.authorized("operator", b"fixture"))
            pam.assert_called_once_with("operator", b"fixture")
            pam.return_value = False
            self.assertFalse(system_auth.authorized("operator"))
            for uid in (0, 999):
                admin.pw_uid = uid
                self.assertFalse(system_auth.authorized("operator"))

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
            admin.validate({"action": "optimization-apply", "confirm": True, "args": {"id": "unsupported"}})
        cmd3, _ = admin.validate({"action": "backup-status"})
        self.assertEqual(cmd3, [])
        cmd4, _ = admin.validate({"action": "optimization-status"})
        self.assertEqual(cmd4, [])

    def test_baseline_uses_full_cached_inventory(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            baseline_name = "tx3-2024-01-01_000000.zip"
            (root / "baseline.env").write_text(f"TX3_BASELINE={baseline_name}\n")
            cloud = [baseline_name] + [f"tx3-2026-01-{day:02d}_000000.zip" for day in range(1, 32)]
            (root / "status.json").write_text(json.dumps({
                "cloud": cloud, "verified_at": "2026-01-31T00:00:00Z", "remote": "backupdrive:",
            }))
            with mock.patch.multiple(backup_ops, BACKUP_DIR=root, BASELINE_ENV=root / "baseline.env",
                                     KEYS_PATH=root / "passwords.json", ENCRYPTION_CONFIG=root / "encryption.json",
                                     RECOVERY_META=root / "recovery.json"), \
                 mock.patch("admin.dashboard_activity", return_value={"backup": {}}):
                state = backup_ops.backup_status()
            self.assertNotIn(baseline_name, state["cloud"])
            self.assertEqual(state["baseline"]["state"], "verified")

    def test_archive_and_rclone_actions_protect_boundaries(self):
        command, _ = admin.validate({
            "action": "backup-archive-stage", "confirm": True,
            "args": {"archive": "tx3-2026-01-01_000000.zip", "source": "cloud"},
        })
        self.assertEqual(command[-1], "cloud")
        with self.assertRaises(ValueError):
            admin.validate({"action": "backup-archive-delete", "confirm": True,
                            "args": {"archive": "../tx3-2026-01-01_000000.zip"}})
        with tempfile.TemporaryDirectory() as directory:
            conf = Path(directory) / "rclone.conf"
            original = "[backupdrive]\ntype=drive\n[aux]\ntype=drive\n[secure]\ntype=crypt\nremote=aux:dir\n"
            conf.write_text(original)
            with mock.patch.object(admin, "RCLONE_CONF", conf):
                for name in ("backupdrive", "aux"):
                    with self.assertRaises(ValueError):
                        admin.rclone_delete({"name": name})
            self.assertEqual(conf.read_text(), original)

    def test_install_sh_lists_all_python_modules(self):
        install_sh = (CP_DIR / "install.sh").read_text(encoding="utf-8")
        py_files = sorted(p.name for p in CP_DIR.glob("*.py"))
        install_line = next(
            (line for line in install_sh.splitlines() if 'install -m 644' in line and '"$stage/"' in line and 'VERSION' in line),
            "",
        )
        for name in py_files:
            self.assertIn(name, install_line, f"{name} missing from control-panel/install.sh")

    def test_server_and_backup_ops_unprivileged_import_safety(self):
        import ast
        server_tree = ast.parse((CP_DIR / "server.py").read_text(encoding="utf-8"))
        top_imports = {
            alias.name
            for node in server_tree.body
            if isinstance(node, ast.Import)
            for alias in node.names
        } | {
            node.module
            for node in server_tree.body
            if isinstance(node, ast.ImportFrom) and node.module
        }
        self.assertNotIn("backup_ops", top_imports)
        self.assertNotIn("optimization_ops", top_imports)
        import os
        with mock.patch.dict(os.environ, {"TX3_BACKUP_LIB_DIR": "/nonexistent/tx3-backup"}):
            import importlib
            import backup_ops
            importlib.reload(backup_ops)


if __name__ == "__main__":
    unittest.main()
