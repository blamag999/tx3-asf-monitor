import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COCKPIT_DIR = REPO_ROOT / "cockpit"
INSTALLER = COCKPIT_DIR / "install-extensions.sh"
GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")


def _to_posix(p: Path) -> str:
    s = str(p).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


class TestInstallerFunctional(unittest.TestCase):
    @unittest.skipUnless(GIT_BASH.is_file(), "Git Bash required for shell installer tests")
    def test_rollback_isolation_and_fail_closed_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home_dir = root / "home"
            home_dir.mkdir()
            # Copy cockpit + optimization into sandbox so we can test update + fail-closed corruption
            sb_repo = root / "repo"
            shutil.copytree(COCKPIT_DIR / "dist", sb_repo / "cockpit" / "dist")
            shutil.copytree(COCKPIT_DIR / "helpers", sb_repo / "cockpit" / "helpers")
            shutil.copy2(INSTALLER, sb_repo / "cockpit" / "install-extensions.sh")
            shutil.copy2(COCKPIT_DIR / "VERSION", sb_repo / "cockpit" / "VERSION")
            shutil.copytree(REPO_ROOT / "optimization", sb_repo / "optimization")
            (sb_repo / "backup").mkdir(parents=True)
            for fname in ("registry.json", "backup.sh", "aes_archive.py", "password_lifecycle.py", "recovery_envelope.py"):
                shutil.copy2(REPO_ROOT / "backup" / fname, sb_repo / "backup" / fname)
            (sb_repo / "recovery").mkdir(parents=True)
            for fname in ("stage.py", "restore-data.py"):
                shutil.copy2(REPO_ROOT / "recovery" / fname, sb_repo / "recovery" / fname)

            env = {
                **os.environ,
                "HOME": str(home_dir),
                "XDG_DATA_HOME": str(home_dir / ".local" / "share"),
            }
            inst_posix = _to_posix(sb_repo / "cockpit" / "install-extensions.sh")

            # 1. Install all 5 packages
            r1 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "all", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            installed_json = home_dir / ".local" / "state" / "tx3-cockpit" / "installed.json"
            data1 = json.loads(installed_json.read_text(encoding="utf-8"))
            self.assertEqual(len(data1["packages"]), 5)

            # 2. Fail closed on extra unexpected file in cockpit-home-server
            extra = sb_repo / "cockpit" / "dist" / "cockpit-home-server" / "evil.txt"
            extra.write_text("bad", encoding="utf-8")
            r_bad = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "cockpit-home-server", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(r_bad.returncode, 0)
            extra.unlink()

            # 2b. Fail closed on tampered backend module
            pl_file = sb_repo / "backup" / "password_lifecycle.py"
            orig_pl = pl_file.read_bytes()
            pl_file.write_bytes(orig_pl + b"\n# tampered\n")
            r_bad_be = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "cockpit-backup", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(r_bad_be.returncode, 0)
            pl_file.write_bytes(orig_pl)

            # 3. Update ONLY cockpit-home-server (--no-verify to simulate v2 content), then rollback
            marker = sb_repo / "cockpit" / "dist" / "cockpit-home-server" / "index.html"
            orig_html = marker.read_text(encoding="utf-8")
            marker.write_text(orig_html + "<!-- v2 -->\n", encoding="utf-8")
            r2 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "cockpit-home-server", "--no-verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)

            # 4. Rollback: cockpit-home-server reverts to v1, other 4 packages remain intact!
            r3 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--rollback"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            restored_html = (home_dir / ".local" / "share" / "cockpit" / "tx3-home-server" / "index.html").read_text(encoding="utf-8")
            self.assertEqual(restored_html, orig_html)
            for other in ("tx3-compact-overview", "tx3-backup", "tx3-optimization", "tx3-maintenance"):
                self.assertTrue((home_dir / ".local" / "share" / "cockpit" / other / "manifest.json").is_file(), f"{other} missing after rollback")

    @unittest.skipUnless(GIT_BASH.is_file(), "Git Bash required for shell installer tests")
    def test_v5_upgrade_backend_deploy_helper_and_rollback(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home_dir = root / "home"
            home_dir.mkdir()
            sb_repo = root / "repo"
            shutil.copytree(COCKPIT_DIR / "dist", sb_repo / "cockpit" / "dist")
            shutil.copytree(COCKPIT_DIR / "helpers", sb_repo / "cockpit" / "helpers")
            shutil.copy2(INSTALLER, sb_repo / "cockpit" / "install-extensions.sh")
            shutil.copy2(COCKPIT_DIR / "VERSION", sb_repo / "cockpit" / "VERSION")
            shutil.copytree(REPO_ROOT / "optimization", sb_repo / "optimization")
            (sb_repo / "backup").mkdir(parents=True)
            for fname in ("registry.json", "backup.sh", "aes_archive.py", "password_lifecycle.py", "recovery_envelope.py"):
                shutil.copy2(REPO_ROOT / "backup" / fname, sb_repo / "backup" / fname)
            (sb_repo / "recovery").mkdir(parents=True)
            for fname in ("stage.py", "restore-data.py"):
                shutil.copy2(REPO_ROOT / "recovery" / fname, sb_repo / "recovery" / fname)

            # Seed simulated V5 state + user configs + archives
            backup_dst = root / "opt" / "tx3-backup"
            recovery_dst = root / "opt" / "tx3-recovery"
            etc_backup = root / "etc" / "tx3-backup"
            var_backups = root / "var" / "backups" / "tx3"
            backup_dst.mkdir(parents=True)
            (recovery_dst / "recovery").mkdir(parents=True)
            (recovery_dst / "backup").mkdir(parents=True)
            etc_backup.mkdir(parents=True)
            var_backups.mkdir(parents=True)

            (backup_dst / "backup.sh").write_text("#!/bin/bash\necho v5\n", encoding="utf-8")
            (backup_dst / "registry.json").write_text('{"v5": true}\n', encoding="utf-8")
            (backup_dst / "aes_archive.py").write_text("# v5 aes\n", encoding="utf-8")
            (backup_dst / "rclone-recovery.py").write_text("# keep me\n", encoding="utf-8")
            (recovery_dst / "recovery" / "stage.py").write_text("# v5 stage\n", encoding="utf-8")
            (recovery_dst / "recovery" / "restore-data.py").write_text("# v5 restore\n", encoding="utf-8")
            (recovery_dst / "recovery" / "recover.sh").write_text("# keep recover.sh\n", encoding="utf-8")

            user_files = {
                etc_backup / "passwords.json": json.dumps({"active": "0" * 32, "passwords": {"0" * 32: "secret-pw-1234"}, "pins": [], "fingerprint_key": "0" * 64}),
                etc_backup / "rclone.conf": "[backupdrive]\ntype = drive\n",
                etc_backup / "baseline.env": "TX3_BASELINE=tx3-2026-01-01_000000.zip\n",
                etc_backup / "recovery-key.meta.json": json.dumps({"synced": False}),
                var_backups / "tx3-2026-01-01_000000.zip": "ARCHIVE_BYTES",
            }
            for p, content in user_files.items():
                p.write_text(content, encoding="utf-8")

            env = {
                **os.environ,
                "HOME": str(home_dir),
                "XDG_DATA_HOME": str(home_dir / ".local" / "share"),
                "TX3_BACKUP_DST": _to_posix(backup_dst),
                "TX3_RECOVERY_DST": _to_posix(recovery_dst),
            }
            inst_posix = _to_posix(sb_repo / "cockpit" / "install-extensions.sh")

            # Upgrade from V5
            r_up = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "all", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r_up.returncode, 0, r_up.stderr)

            for fname in ("registry.json", "backup.sh", "aes_archive.py", "password_lifecycle.py", "recovery_envelope.py"):
                self.assertTrue((backup_dst / fname).is_file(), f"Missing {fname} in backup_dst")
            for fname in ("stage.py", "restore-data.py"):
                self.assertTrue((recovery_dst / "recovery" / fname).is_file(), f"Missing {fname} in recovery_dst/recovery")
            for fname in ("registry.json", "aes_archive.py", "password_lifecycle.py", "recovery_envelope.py"):
                self.assertTrue((recovery_dst / "backup" / fname).is_file(), f"Missing {fname} in recovery_dst/backup")

            # Unrelated files and user configs/archives preserved
            self.assertEqual((backup_dst / "rclone-recovery.py").read_text(encoding="utf-8"), "# keep me\n")
            self.assertEqual((recovery_dst / "recovery" / "recover.sh").read_text(encoding="utf-8"), "# keep recover.sh\n")
            for p, content in user_files.items():
                self.assertEqual(p.read_text(encoding="utf-8"), content)

            installed_json = json.loads((home_dir / ".local" / "state" / "tx3-cockpit" / "installed.json").read_text(encoding="utf-8"))
            self.assertEqual(installed_json["version"], "cockpit-v1.0.1")

            # Execute installed Backup helper against deployed backend dirs (no ModuleNotFoundError)
            helper_py = home_dir / ".local" / "libexec" / "tx3-cockpit" / "tx3-cockpit-backup.py"
            helper_env = {
                **os.environ,
                "TX3_BACKUP_LIB_DIR": str(backup_dst),
                "TX3_RECOVERY_DIR": str(recovery_dst),
                "TX3_BACKUP_SCRIPT": str(backup_dst / "backup.sh"),
                "TX3_PASSWORD_REGISTRY": str(etc_backup / "passwords.json"),
                "TX3_ENCRYPTION_CONFIG": str(etc_backup / "encryption.json"),
                "TX3_RECOVERY_META": str(etc_backup / "recovery-key.meta.json"),
                "TX3_BASELINE_ENV": str(etc_backup / "baseline.env"),
                "TX3_RCLONE_CONF": str(etc_backup / "rclone.conf"),
                "TX3_BACKUP_DIR": str(var_backups),
            }
            py_runner = (
                "import importlib.util, sys; from unittest import mock; "
                f"spec = importlib.util.spec_from_file_location('b', {str(helper_py)!r}); "
                "m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); "
                "m.common.run_cmd = lambda *a, **k: mock.Mock(returncode=1, stdout='', stderr=''); "
                "m.cmd_status()"
            )
            r_helper = subprocess.run(
                [sys.executable, "-B", "-c", py_runner],
                env=helper_env, capture_output=True, text=True, timeout=15,
            )
            self.assertEqual(r_helper.returncode, 0, f"stdout={r_helper.stdout} stderr={r_helper.stderr}")
            h_out = json.loads(r_helper.stdout)
            self.assertTrue(h_out["ok"])
            self.assertIn("encryption", h_out)
            self.assertIn("generations", h_out["encryption"])
            self.assertIn("recovery_key", h_out)

            # Rollback to V5
            r_rb = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--rollback"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r_rb.returncode, 0, r_rb.stderr)
            self.assertEqual((backup_dst / "backup.sh").read_text(encoding="utf-8"), "#!/bin/bash\necho v5\n")
            self.assertEqual((recovery_dst / "recovery" / "stage.py").read_text(encoding="utf-8"), "# v5 stage\n")
            self.assertFalse((backup_dst / "password_lifecycle.py").exists())
            self.assertFalse((backup_dst / "recovery_envelope.py").exists())
            self.assertFalse((recovery_dst / "backup" / "password_lifecycle.py").exists())
            self.assertEqual((backup_dst / "rclone-recovery.py").read_text(encoding="utf-8"), "# keep me\n")
            for p, content in user_files.items():
                self.assertEqual(p.read_text(encoding="utf-8"), content)


if __name__ == "__main__":
    unittest.main()
