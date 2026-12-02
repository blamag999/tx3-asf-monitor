import fcntl
import hashlib
import os
import shutil
import subprocess
import tarfile
import tempfile
import unittest
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
BASE = "tx3-2026-12-02_030000.tar.gz"
DIGEST = "bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841"
V1_FILES = (
    "opt/tx3-backup/backup.sh",
    "etc/systemd/system/tx3-backup.service",
    "etc/systemd/system/tx3-backup.timer",
)


def archive(month):
    return f"tx3-2027-{month:02d}-01_030000.tar.gz"


class BackupTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory(prefix="tx3-backup-test-")
        self.addCleanup(temp.cleanup)
        self.root = Path(temp.name)
        self.local = self.root / "var/backups/tx3"
        self.local.mkdir(parents=True)
        self.cloud = self.root / "cloud"
        self.cloud.mkdir()
        self.calls = self.root / "calls"
        self.calls.touch()
        for unit in ("asf.service", "tx3-asf-monitor.timer", "tx3-backup.timer"):
            (self.root / unit).write_text("active")
        for unit in ("tx3-asf-monitor.service", "tx3-backup.service"):
            (self.root / unit).write_text("inactive")
        config = self.root / "mock.conf"
        config.touch()
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("rclone", "systemctl", "install", "tar"):
            (tools / name).symlink_to(SOURCE / "tests/mock.py")
        self.lock = self.root / "run/lock/tx3-backup.lock"
        self.lock.parent.mkdir(parents=True)
        self.env = dict(
            os.environ,
            PATH=f"{tools}:{os.environ['PATH']}",
            FIXTURE=str(self.root),
            TX3_BACKUP_DIR=str(self.local),
            TX3_RCLONE_CONF=str(config),
            TX3_LOCK=str(self.lock),
        )
        self.env.pop("TX3_PRUNE", None)
        self.env.pop("FAIL", None)
        self.payload = self.root / "payload"
        self.payload.write_text("synthetic data")
        self.add_archive(BASE, self.local)
        shutil.copyfile(self.local / BASE, self.cloud / BASE)
        self.baseline = (self.local / BASE).read_bytes()
        digest = hashlib.sha256(self.baseline).hexdigest()
        self.src = self.root / "source"
        self.src.mkdir()
        shutil.copytree(SOURCE / "systemd", self.src / "systemd")
        # Change only deployment addresses, the root gate and the fixed digest
        # in copies under the fixture. Commands and control flow stay intact.
        backup = (SOURCE / "backup.sh").read_text().replace(DIGEST, digest)
        backup = backup.replace('"/$p"', f'"{self.root}/$p"')
        backup = backup.replace('-C / "', f'-C "{self.root}" "')
        (self.src / "backup.sh").write_text(backup)
        installer = (SOURCE / "install.sh").read_text().replace(DIGEST, digest)
        installer = installer.replace("[[ $EUID == 0 ]]", "[[ -n $FIXTURE ]]")
        for path in ("/opt/tx3-backup", "/etc/systemd/system", "/var/backups", "/run/lock"):
            installer = installer.replace(path, f"{self.root}{path}")
        (self.src / "install.sh").write_text(installer)
        for name in (*V1_FILES, "opt/asf/config", "opt/tx3-asf-monitor",
                     "etc/tx3-asf-monitor", "var/lib/private/tx3-asf-monitor",
                     "etc/systemd/system/asf.service",
                     "etc/systemd/system/tx3-asf-monitor.service",
                     "etc/systemd/system/tx3-asf-monitor.timer"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"V1 {name}")
        (self.root / V1_FILES[0]).chmod(0o750)

    def add_archive(self, name, directory):
        with tarfile.open(directory / name, "w:gz") as output:
            output.add(self.payload, arcname="payload")

    def run_script(self, script, *args, success=True, **overrides):
        self.calls.write_text("")
        result = subprocess.run(
            ["bash", str(self.src / script), *args],
            env=self.env | overrides, capture_output=True, text=True, timeout=30,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        return self.calls.read_text()

    @staticmethod
    def names(directory):
        return {p.name for p in directory.iterdir()}

    def seed(self):
        for month in range(1, 5):
            self.add_archive(archive(month), self.local)

    def assert_baseline(self):
        for directory in (self.local, self.cloud):
            self.assertEqual((directory / BASE).read_bytes(), self.baseline)

    def test_retention_multiple_cycles(self):
        for month in range(1, 7):
            self.add_archive(archive(month), self.local)
            calls = self.run_script("backup.sh", "sync")
            self.assertNotIn("systemctl", calls)
            self.assertEqual(self.names(self.local), {BASE} | {
                archive(i) for i in range(max(1, month - 1), month + 1)
            })
            self.assertEqual(self.names(self.cloud), {BASE} | {
                archive(i) for i in range(max(1, month - 2), month + 1)
            })
            self.assert_baseline()

    @unittest.skipUnless(shutil.which("rclone"), "rclone is required for the Crypt integration")
    def test_local_crypt_integration(self):
        (self.root / "bin/rclone").unlink()
        rclone = shutil.which("rclone")
        password = subprocess.check_output(
            [rclone, "obscure", "synthetic-test-password"], text=True,
        ).strip()
        config = Path(self.env["TX3_RCLONE_CONF"])
        config.write_text(
            f"[backupcrypt]\ntype = crypt\nremote = {self.cloud}\npassword = {password}\n"
        )
        (self.cloud / BASE).unlink()
        subprocess.run(
            [rclone, "--config", str(config), "copyto",
             str(self.local / BASE), f"backupcrypt:{BASE}"],
            check=True,
        )
        self.seed()
        self.run_script("backup.sh", "sync")
        self.run_script("backup.sh", "verify")
        self.assertEqual(self.names(self.local), {BASE, archive(3), archive(4)})
        self.assertEqual(len(self.names(self.cloud)), 4)
        self.assertNotIn(BASE, self.names(self.cloud))

    def test_verify_and_prune_override(self):
        self.seed()
        calls = self.run_script("backup.sh", "sync", TX3_PRUNE="0")
        self.assertNotIn("deletefile", calls)
        calls = self.run_script("backup.sh", "verify")
        for operation in ("copyto", "deletefile", "systemctl"):
            self.assertNotIn(operation, calls)
        self.assertEqual(len(self.names(self.local)), 5)
        self.assertEqual(len(self.names(self.cloud)), 5)

    def test_quota_and_inventory_fail_closed(self):
        self.seed()
        for failure in ("quota", "inventory", "invalid-json", "duplicate"):
            with self.subTest(failure=failure):
                calls = self.run_script("backup.sh", "sync", success=False, FAIL=failure)
                self.assertNotIn("deletefile", calls)
                if failure != "quota":
                    self.assertNotIn("copyto", calls)
                self.assertEqual(len(self.names(self.local)), 5)
                self.assertEqual(self.names(self.cloud), {BASE})
                self.assert_baseline()

    def test_baseline_must_match(self):
        self.add_archive(archive(1), self.local)
        self.payload.write_text("different")
        self.add_archive(BASE, self.cloud)
        calls = self.run_script("backup.sh", "sync", success=False)
        self.assertNotIn("deletefile", calls)
        self.assertEqual((self.local / BASE).read_bytes(), self.baseline)
        (self.cloud / BASE).unlink()
        calls = self.run_script("backup.sh", "sync", success=False)
        self.assertNotIn("copyto", calls)
        (self.local / BASE).write_text("broken")
        calls = self.run_script("backup.sh", "sync", success=False)
        self.assertEqual(calls, "")

    def test_verify_failure_preserves_all_archives(self):
        self.seed()
        old = "tx3-2025-01-01_030000.tar.gz"
        self.add_archive(old, self.cloud)
        for failure in (f"cat:{archive(3)}", f"cat:{old}"):
            with self.subTest(failure=failure):
                calls = self.run_script("backup.sh", "sync", success=False, FAIL=failure)
                self.assertNotIn("deletefile", calls)
                self.assertEqual(len(self.names(self.local)), 5)
                self.assertEqual(len(self.names(self.cloud)), 6)
        (self.cloud / old).write_bytes(b"broken")
        self.run_script("backup.sh", "sync", success=False)
        self.assertEqual(len(self.names(self.local)), 5)
        self.assertEqual(len(self.names(self.cloud)), 6)

    def test_lock_blocks_backup_and_install(self):
        with self.lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.assertEqual(self.run_script("backup.sh", "sync", success=False), "")
            calls = self.run_script("install.sh", success=False)
            self.assertNotIn("systemctl stop", calls)

    def test_service_recovery(self):
        for failure in ("tar", "start:asf.service", "quota"):
            with self.subTest(failure=failure):
                (self.root / "failed-once").unlink(missing_ok=True)
                calls = self.run_script("backup.sh", "backup", success=False, FAIL=failure)
                for unit in ("asf.service", "tx3-asf-monitor.timer"):
                    self.assertIn(f"systemctl stop {unit}", calls)
                    self.assertIn(f"systemctl start {unit}", calls)
                    self.assertEqual((self.root / unit).read_text(), "active")
                if failure == "quota":
                    self.assertLess(calls.index("systemctl start"), calls.index("rclone"))
                    self.assertEqual(len(self.names(self.local)), 2)
                else:
                    self.assertNotIn("rclone", calls)
                for output in self.local.glob("tx3-*.tar.gz"):
                    if output.name != BASE:
                        output.unlink()

    def test_installer_success(self):
        self.run_script("install.sh")
        saved, = (self.root / "var/backups").glob("tx3-v1-config.*")
        for name in V1_FILES:
            self.assertEqual((saved / Path(name).name).read_text(), f"V1 {name}")
        self.assertEqual((saved / "backup.sh").stat().st_mode & 0o777, 0o750)
        self.assertIn("OnCalendar=*-*-01 03:00:00", (self.root / V1_FILES[2]).read_text())
        self.assertIn("Persistent=true", (self.root / V1_FILES[2]).read_text())
        self.assertEqual((self.root / "tx3-backup.timer").read_text(), "active")

    def test_installer_rollback(self):
        for failure in ("stop:tx3-backup.timer", "install", "daemon-reload:daemon-reload",
                        "start:tx3-backup.timer", "is-active:tx3-backup.timer"):
            with self.subTest(failure=failure):
                (self.root / "failed-once").unlink(missing_ok=True)
                calls = self.run_script("install.sh", success=False, FAIL=failure)
                if failure == "is-active:tx3-backup.timer":
                    self.assertIn("systemctl stop tx3-backup.service", calls)
                    self.assertEqual((self.root / "tx3-backup.service").read_text(), "inactive")
                for name in V1_FILES:
                    self.assertEqual((self.root / name).read_text(), f"V1 {name}")
                self.assertEqual((self.root / V1_FILES[0]).stat().st_mode & 0o777, 0o750)
                self.assertEqual((self.root / "tx3-backup.timer").read_text(), "active")


if __name__ == "__main__":
    unittest.main()
