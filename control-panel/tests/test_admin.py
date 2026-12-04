import json
import os
import socket
import sys
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import admin
import helper


class AdminTest(unittest.TestCase):
    def test_next_timer_uses_earliest_real_or_monotonic_deadline(self):
        now = 1_800_000_000
        fields = {"NextElapseUSecRealtime": now + 3600, "NextElapseUSecMonotonic": 130}
        self.assertEqual(admin.timer_next(fields, now, 100), now + 30)
        fields["NextElapseUSecMonotonic"] = 99
        self.assertEqual(admin.timer_next(fields, now, 100), now + 3600)
        self.assertIsNone(admin.timer_next({"NextElapseUSecRealtime": 2**64 / 1_000_000}, now, 100))
        self.assertIsNone(admin.timer_next({}, now, 100))

    def test_backup_status_requires_a_completed_success(self):
        fields = {"ActiveState": "inactive", "Result": "success", "ExecMainStatus": "0"}
        self.assertEqual(admin.backup_run(fields, 0), {"state": "unknown", "at": None})
        self.assertEqual(admin.backup_run(fields, 120), {"state": "saved", "at": 120})
        self.assertEqual(admin.backup_run(fields | {"ExecMainStatus": "1"}, 120),
                         {"state": "failed", "at": 120})
        self.assertEqual(admin.backup_run(fields | {"ActiveState": "activating"}, 120),
                         {"state": "running", "at": None})

    def test_protected_units_and_no_extra_arguments(self):
        for unit, operation in (("ssh.service", "stop"), ("tailscaled.service", "restart"),
                                ("tx3-backup.timer", "disable"), ("asf.service", "--force")):
            with self.subTest(unit=unit, operation=operation), self.assertRaises(ValueError):
                admin.validate({"action": "service", "confirm": True,
                                "args": {"unit": unit, "operation": operation}})
        with self.assertRaises(ValueError):
            admin.validate({"action": "backup-sync"})
        with self.assertRaises(ValueError):
            admin.validate({"action": "ntp", "confirm": True, "args": {"value": "yes"}})
        command, _ = admin.validate({"action": "service", "confirm": True,
                                     "args": {"unit": "asf.service", "operation": "restart"}})
        self.assertEqual(command, [admin.SYSTEMCTL, "restart", "asf.service"])

    def test_hostname_and_timezone_are_single_bounded_arguments(self):
        for action, value in (("hostname", "--help"), ("hostname", "tx3; reboot"),
                              ("timezone", "../../etc/passwd"), ("timezone", "/etc/passwd")):
            with self.subTest(action=action, value=value), self.assertRaises(ValueError):
                admin.validate({"action": action, "confirm": True, "args": {"value": value}})
        command, _ = admin.validate({"action": "timezone", "confirm": True,
                                     "args": {"value": "Asia/Ho_Chi_Minh"}})
        self.assertEqual(command[-1], "Asia/Ho_Chi_Minh")

    def test_software_center_is_removed(self):
        for action in ("package-plan", "package-install", "package-remove"):
            with self.subTest(action=action), self.assertRaises(ValueError):
                admin.validate({"action": action, "confirm": True, "args": {"package": "tree"}})

    def test_helper_checks_peer_for_admin_and_result_is_structured(self):
        job = {"action": "backup-verify"}
        request = {"action": "authorized-job", "username": "operator", "job": job}
        for uid, authorized, expected in (
            (os.getuid() + 1, True, b"denied\n"),
            (os.getuid(), False, b'{"error": "ValueError"}\n'),
            (os.getuid(), True, b"{}\n"),
        ):
            peer, connection = socket.socketpair()
            with peer, connection, patch.object(helper, "execute", return_value={}) as execute, \
                 patch.object(helper, "authorized", return_value=authorized):
                peer.sendall(json.dumps(request).encode() + b"\n")
                helper.handle(connection, uid)
                self.assertEqual(peer.recv(32), expected)
                if uid == os.getuid() and authorized:
                    execute.assert_called_once_with(job)
                else:
                    execute.assert_not_called()

    def test_rclone_list_hides_secrets_and_save_enforces_mode_600(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "rclone.conf"
            conf.write_text('[gdrive]\ntype = drive\nscope = drive\ntoken = {"access_token":"secret"}\n')
            conf.chmod(0o644)
            with patch.object(admin, "RCLONE_CONF", conf):
                listed = admin.execute({"action": "rclone-list"})
                self.assertEqual(listed["rclone_remotes"], [{"name": "gdrive", "type": "drive"}])
                self.assertNotIn("secret", json.dumps(listed))
                saved = admin.execute({
                    "action": "rclone-save",
                    "confirm": True,
                    "args": {
                        "name": "tx3recovery",
                        "type": "drive",
                        "root_folder_id": "1AbCdEfGhIjKlMnOpQr",
                        "clone_from": "gdrive",
                    },
                })
                self.assertEqual(conf.stat().st_mode & 0o777, 0o600)
                self.assertEqual(saved["rclone_mode"], "600")
                self.assertEqual(
                    [r["name"] for r in saved["rclone_remotes"]],
                    ["gdrive", "tx3recovery"],
                )
                self.assertIn('"access_token":"secret"', conf.read_text())

    def test_rclone_setup_recovery_clones_drive_credentials(self):
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "rclone.conf"
            conf.write_text('[gdrive]\ntype = drive\ntoken = {"access_token":"tok"}\n')
            with patch.object(admin, "RCLONE_CONF", conf):
                res = admin.execute({
                    "action": "rclone-setup-recovery",
                    "confirm": True,
                    "args": {"root_folder_id": "1RecoveryFolderId123"},
                })
                rec = next(r for r in res["rclone_remotes"] if r["name"] == "tx3recovery")
                self.assertEqual(rec["root_folder_id"], "1RecoveryFolderId123")
                self.assertIn("tx3recovery", conf.read_text())

    def test_rclone_delete_and_backup_password(self):
        import subprocess
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as tmp:
            conf = Path(tmp) / "rclone.conf"
            conf.write_text('[gdrive]\ntype = drive\n[oldremote]\ntype = drive\n')
            keys = Path(tmp) / "passwords.json"
            with patch.object(admin, "RCLONE_CONF", conf), patch.object(admin, "BACKUP_KEYS", keys):
                deleted = admin.execute({"action": "rclone-delete", "confirm": True, "args": {"name": "oldremote"}})
                self.assertEqual([r["name"] for r in deleted["rclone_remotes"]], ["gdrive"])
                admin.execute({
                    "action": "backup-password",
                    "confirm": True,
                    "args": {"password": "my-super-secure-backup-password-2026"},
                })
                self.assertEqual(keys.stat().st_mode & 0o777, 0o600)
                aes_archive = Path(__file__).resolve().parents[2] / "backup/aes_archive.py"
                check = subprocess.run(
                    ["python3", str(aes_archive), "check", str(keys)],
                    capture_output=True, text=True, check=False,
                )
                self.assertEqual(check.returncode, 0, check.stderr)
