import io
import json
import os
import sys
import tempfile
import time
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest import mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import cmdlog
import maintenance


def _set_old_mtime(path: Path, age_seconds: int = 30 * 3600) -> None:
    ts = time.time() - age_seconds
    os.utime(path, (ts, ts))


class MaintenanceTest(unittest.TestCase):
    def _make_env(self, root: Path) -> dict[str, Path]:
        dirs = {
            "log_dir": root / "logs",
            "status_file": root / "maintenance-status.json",
            "maint_lock": root / "locks" / "tx3-maintenance.lock",
            "busy_backup": root / "locks" / "tx3-backup.lock",
            "tx3_tmp": root / "tx3-tmp",
            "incomplete": root / "incomplete",
            "tmp": root / "tmp",
            "var_tmp": root / "var_tmp",
            "apt_cache": root / "apt_cache",
            "backups": root / "backups",
        }
        for key in ("log_dir", "tx3_tmp", "incomplete", "tmp", "var_tmp", "apt_cache", "backups"):
            dirs[key].mkdir(parents=True, exist_ok=True)
        dirs["maint_lock"].parent.mkdir(parents=True, exist_ok=True)
        return dirs

    def test_dry_run_vs_run_and_age_and_running_job_protection(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._make_env(Path(tmp))

            old_tmp = d["tx3_tmp"] / "old-artifact.tar"
            old_tmp.write_bytes(b"1" * 1024)
            _set_old_mtime(old_tmp)

            fresh_tmp = d["tx3_tmp"] / "fresh-artifact.tar"
            fresh_tmp.write_bytes(b"2" * 512)

            running_tmp = d["tx3_tmp"] / "job-running-99-work"
            running_tmp.write_bytes(b"3" * 256)
            _set_old_mtime(running_tmp)

            old_inc = d["incomplete"] / "pkg.part"
            old_inc.write_bytes(b"4" * 2048)
            _set_old_mtime(old_inc)

            fresh_inc = d["incomplete"] / "pkg2.part"
            fresh_inc.write_bytes(b"5" * 128)

            cmdlog.record(
                action="update",
                command="extract",
                status="running",
                job_id="job-running-99",
                log_dir=d["log_dir"],
            )

            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")):
                dry = maintenance.run(
                    dry_run=True,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[d["busy_backup"]],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                self.assertEqual(dry["status"], "succeeded")
                self.assertTrue(dry["dry_run"])
                self.assertEqual(dry["reclaimed_bytes"], 1024 + 2048)
                self.assertTrue(old_tmp.exists())
                self.assertTrue(old_inc.exists())
                self.assertFalse(d["status_file"].exists())

                real = maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[d["busy_backup"]],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                self.assertEqual(real["status"], "succeeded")
                self.assertFalse(real["dry_run"])
                self.assertEqual(real["reclaimed_bytes"], 1024 + 2048)
                self.assertFalse(old_tmp.exists())
                self.assertFalse(old_inc.exists())
                self.assertTrue(fresh_tmp.exists())
                self.assertTrue(fresh_inc.exists())
                self.assertTrue(running_tmp.exists())
                self.assertTrue(d["status_file"].exists())

    def test_tmp_warning_without_deletion(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._make_env(Path(tmp))
            big_tmp_file = d["tmp"] / "user-scratch.bin"
            big_tmp_file.write_bytes(b"0" * (51 * 1024 * 1024))
            _set_old_mtime(big_tmp_file)

            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")):
                st = maintenance.status(
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                self.assertTrue(any("/tmp usage" in w for w in st["warnings"]))

                res = maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                self.assertTrue(any("/tmp usage" in w for w in res["warnings"]))
                self.assertTrue(big_tmp_file.exists())

    def test_apt_cache_threshold_and_lock(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._make_env(Path(tmp))
            deb = d["apt_cache"] / "big.deb"

            # <= 100 MiB: should NOT call apt-get clean
            deb.write_bytes(b"a" * (50 * 1024 * 1024))
            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")) as m_cmd:
                maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                apt_calls = [c for c in m_cmd.call_args_list if c.args[0] == [maintenance.APT_GET, "clean"]]
                self.assertEqual(len(apt_calls), 0)

            # > 100 MiB and lock held: should NOT call apt-get clean
            deb.write_bytes(b"a" * (101 * 1024 * 1024))
            apt_lock = Path(tmp) / "dpkg-lock"
            apt_lock.write_text("")
            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")) as m_cmd, \
                 mock.patch.object(maintenance, "_is_lock_held", side_effect=lambda p: Path(p) == apt_lock):
                res = maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[apt_lock],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                apt_calls = [c for c in m_cmd.call_args_list if c.args[0] == [maintenance.APT_GET, "clean"]]
                self.assertEqual(len(apt_calls), 0)
                self.assertTrue(any("apt_cache: skipped" in a for a in res["actions"]))

            # > 100 MiB and no lock held: SHOULD call apt-get clean
            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")) as m_cmd:
                maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[apt_lock],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
                apt_calls = [c for c in m_cmd.call_args_list if c.args[0] == [maintenance.APT_GET, "clean"]]
                self.assertEqual(len(apt_calls), 1)

    def test_rollback_retention_and_protected_files(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._make_env(Path(tmp))
            now = time.time()

            rollbacks = []
            for idx, name in enumerate([
                "tx3-panel-install.20260101.tar.gz",
                "tx3-suite-install.20260102.tar.gz",
                "tx3-panel-install.20260103.tar.gz",
                "tx3-suite-install.20260104.tar.gz",
            ]):
                p = d["backups"] / name
                p.write_bytes(b"R" * 100)
                os.utime(p, (now - (1000 - idx * 100), now - (1000 - idx * 100)))
                rollbacks.append(p)

            baseline = d["backups"] / "tx3-panel-install.baseline.tar.gz"
            baseline.write_bytes(b"B" * 100)
            os.utime(baseline, (now - 5000, now - 5000))

            pending = d["backups"] / "tx3-suite-install.pending.tar.gz"
            pending.write_bytes(b"P" * 100)
            os.utime(pending, (now - 5000, now - 5000))

            db_file = d["tx3_tmp"] / "app.sqlite3"
            db_file.write_bytes(b"D" * 100)
            _set_old_mtime(db_file)

            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")):
                maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )

            self.assertFalse(rollbacks[0].exists())
            self.assertFalse(rollbacks[1].exists())
            self.assertTrue(rollbacks[2].exists())
            self.assertTrue(rollbacks[3].exists())
            self.assertTrue(baseline.exists())
            self.assertTrue(pending.exists())
            self.assertTrue(db_file.exists())

    def test_symlink_safety(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = self._make_env(root)
            outside_dir = root / "outside"
            outside_dir.mkdir()
            outside_file = outside_dir / "important.txt"
            outside_file.write_text("do not delete")

            symlink_path = d["tx3_tmp"] / "escape-link"
            try:
                symlink_path.symlink_to(outside_file)
            except OSError:
                self.skipTest("Symlink creation requires elevated privileges on this Windows host")

            with mock.patch.object(maintenance, "_run_cmd", return_value=(0, "", "")):
                maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    apt_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
            self.assertTrue(outside_file.exists())
            self.assertEqual(outside_file.read_text(), "do not delete")

    def test_symlink_safety_guard(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            d = self._make_env(root)
            target_file = d["tx3_tmp"] / "fake-symlink"
            target_file.write_text("protected")
            _set_old_mtime(target_file)

            with mock.patch.object(Path, "is_symlink", return_value=True):
                reclaimed = maintenance._safe_remove_path(target_file, [d["tx3_tmp"]], dry_run=False)
            self.assertEqual(reclaimed, 0)
            self.assertTrue(target_file.exists())

    def test_concurrent_busy_lock_skips_cleanly(self):
        with tempfile.TemporaryDirectory() as tmp:
            d = self._make_env(Path(tmp))
            d["busy_backup"].write_text("")
            old_tmp = d["tx3_tmp"] / "old.tmp"
            old_tmp.write_bytes(b"1" * 100)
            _set_old_mtime(old_tmp)

            with mock.patch.object(
                maintenance,
                "_is_lock_held",
                side_effect=lambda p: Path(p) == d["busy_backup"],
            ):
                res = maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[d["busy_backup"]],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
            self.assertEqual(res["status"], "skipped_busy")
            self.assertTrue(old_tmp.exists())

            with mock.patch.object(maintenance, "_acquire_exclusive_lock", return_value=None):
                res2 = maintenance.run(
                    dry_run=False,
                    maintenance_lock=d["maint_lock"],
                    busy_locks=[],
                    status_file=d["status_file"],
                    tx3_tmp_dirs=[d["tx3_tmp"]],
                    incomplete_dirs=[d["incomplete"]],
                    tmp_dir=d["tmp"],
                    var_tmp_dir=d["var_tmp"],
                    apt_cache_dir=d["apt_cache"],
                    backups_dir=d["backups"],
                    log_dir=d["log_dir"],
                )
            self.assertEqual(res2["status"], "skipped_busy")

    def test_toggle_and_cli(self):
        with mock.patch.object(maintenance, "_run_cmd") as m_cmd:
            m_cmd.side_effect = [
                (0, "", ""),          # enable --now
                (0, "enabled", ""),   # is-enabled
                (0, "active", ""),    # is-active
                (0, "2026-12-03", ""),  # show
            ]
            res = maintenance.toggle(True)
            self.assertTrue(res["ok"])
            self.assertTrue(res["enabled"])
            self.assertTrue(res["active"])
            self.assertEqual(res["next_run"], "2026-12-03")

        with mock.patch.object(maintenance, "status", return_value={"enabled": False, "active": False}):
            buf = io.StringIO()
            with redirect_stdout(buf):
                rc = maintenance.main(["status"])
            self.assertEqual(rc, 0)
            self.assertEqual(json.loads(buf.getvalue())["enabled"], False)


if __name__ == "__main__":
    unittest.main()
