import fcntl
import hashlib
import io
import json
import os
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
import pyzipper
import zipfile
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1]
BASE = "tx3-2026-12-02_030000.tar.gz"
GENERATION = "a" * 32
PASSWORD = b"synthetic backup test credential"

sys.path.insert(0, str(SOURCE))
from aes_archive import writer
V1_FILES = (
    "opt/tx3-backup/backup.sh",
    "etc/systemd/system/tx3-backup.service",
    "etc/systemd/system/tx3-backup.timer",
)


def archive(month):
    return f"tx3-2027-{month:02d}-01_030000.zip"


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
        for unit in ("asf.service", "AdGuardHome.service", "tx3-asf-monitor.timer", "tx3-backup.timer", "vnstat.service"):
            (self.root / unit).write_text("active")
        for unit in ("tx3-asf-monitor.service", "tx3-backup.service"):
            (self.root / unit).write_text("inactive")
        config = self.root / "mock.conf"
        config.write_text("[backupdrive]\ntype = drive\n")
        config.chmod(0o600)
        self.keys = self.root / "passwords.json"
        self.keys.write_text(json.dumps({
            "active": GENERATION, "passwords": {GENERATION: PASSWORD.decode()},
            "pins": [], "fingerprint_key": "f" * 64,
        }))
        self.keys.chmod(0o600)
        tools = self.root / "bin"
        tools.mkdir()
        for name in ("rclone", "systemctl", "install", "tar", "python3"):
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
            TX3_BACKUP_PYTHON=str(tools / "python3"),
            TX3_TEST_PYTHON=sys.executable,
            TX3_PASSWORD_REGISTRY=str(self.keys),
            TX3_ENCRYPTION_CONFIG=str(self.root / "encryption.json"),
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
        shutil.copyfile(SOURCE / "registry.json", self.src / "registry.json")
        for module in ("aes_archive.py", "password_lifecycle.py", "recovery_envelope.py"):
            shutil.copyfile(SOURCE / module, self.src / module)
        # Device/Drive transactions have independent mocked integration tests.
        (self.src / "rclone-recovery.py").write_text("raise SystemExit(0)\n")
        # Change only deployment addresses, the root gate and the fixed digest
        # in fixture copies; keep the commands and control flow intact.
        backup = (SOURCE / "backup.sh").read_text()
        backup = backup.replace('"/$p"', f'"{self.root}/$p"')
        backup = backup.replace(' - "/" "$TMP"', f' - "{self.root}" "$TMP"')
        (self.src / "backup.sh").write_text(backup)
        installer = (SOURCE / "install.sh").read_text()
        installer = installer.replace("[[ $EUID == 0 ]]", "[[ -n $FIXTURE ]]")
        installer = installer.replace("/etc/tx3-backup/passwords.json", str(self.keys))
        self.env.update(TX3_BASELINE=BASE, TX3_BASELINE_SHA256=digest)
        for path in ("/opt/tx3-backup", "/etc/systemd/system", "/var/backups", "/run/lock"):
            installer = installer.replace(path, f"{self.root}{path}")
        (self.src / "install.sh").write_text(installer)
        for name in (*V1_FILES, "opt/asf/config", "opt/tx3-asf-monitor",
                     "etc/tx3-asf-monitor", "var/lib/private/tx3-asf-monitor",
                     "etc/systemd/system/asf.service",
                     "etc/systemd/system/tx3-asf-monitor.service",
                     "etc/systemd/system/tx3-asf-monitor.timer",
                     "opt/AdGuardHome/AdGuardHome.yaml",
                     "opt/AdGuardHome/data/filters/filter.txt",
                     "etc/systemd/system/AdGuardHome.service",
                     "etc/systemd/system/tx3-adguard-firewall.service",
                     "usr/local/sbin/tx3-adguard-firewall"):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(f"V1 {name}")
        (self.root / V1_FILES[0]).chmod(0o750)

    def add_archive(self, name, directory, legacy=False):
        if name.endswith(".zip"):
            output = zipfile.ZipFile(directory / name, "w") if legacy else writer(
                directory / name, GENERATION, PASSWORD,
            )
            with output:
                output.write(self.payload, arcname="payload")
        else:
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
        return {p.name for p in directory.iterdir() if not p.name.startswith(".")
                and p.name not in {"status.json", "verified.sha256", "rclone-recovery.json"}}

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
            f"[backupdrive]\ntype = alias\nremote = {self.cloud}\n\n"
            f"[backupcrypt]\ntype = crypt\nremote = {self.cloud}\npassword = {password}\n"
        )
        (self.cloud / BASE).unlink()
        subprocess.run(
            [rclone, "--config", str(config), "copyto",
             str(self.local / BASE), f"backupcrypt:{BASE}"],
            check=True,
        )
        self.seed()
        self.run_script("backup.sh", "sync", TX3_GDRIVE_REMOTE="backupdrive:")
        self.run_script("backup.sh", "verify", TX3_GDRIVE_REMOTE="backupdrive:")
        self.assertEqual(self.names(self.local), {BASE, archive(3), archive(4)})
        self.assertEqual(len(self.names(self.cloud)), 4)
        self.assertNotIn(BASE, self.names(self.cloud))

    def test_verify_and_prune_override(self):
        self.seed()
        calls = self.run_script("backup.sh", "sync", TX3_PRUNE="0")
        self.assertNotIn("deletefile", calls)
        status = json.loads((self.local / "status.json").read_text())
        self.assertEqual(set(status["cloud"]), self.names(self.cloud))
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
        zip_base = "tx3-2026-12-02_030000.zip"
        self.add_archive(zip_base, self.local)
        zip_baseline = (self.local / zip_base).read_bytes()
        overrides = {"TX3_BASELINE": zip_base, "TX3_BASELINE_SHA256": hashlib.sha256(zip_baseline).hexdigest()}
        self.add_archive(archive(1), self.local)
        self.payload.write_text("different")
        self.add_archive(zip_base, self.cloud)
        calls = self.run_script("backup.sh", "sync", success=False, **overrides)
        self.assertNotIn("deletefile", calls)
        self.assertEqual((self.local / zip_base).read_bytes(), zip_baseline)
        (self.cloud / zip_base).unlink()
        calls = self.run_script("backup.sh", "sync", success=False, **overrides)
        self.assertNotIn("copyto", calls)
        (self.local / BASE).write_text("broken")
        calls = self.run_script("backup.sh", "sync", success=False)
        self.assertEqual(calls, "")

    def test_legacy_archives_are_retained_without_uploading_plaintext(self):
        local_only = archive(7)
        retained_cloud = archive(8)
        self.add_archive(local_only, self.local, legacy=True)
        self.add_archive(retained_cloud, self.cloud, legacy=True)
        self.seed()
        calls = self.run_script("backup.sh", "sync")
        self.assertNotIn("copyto --immutable " + str(self.local / local_only), calls)
        self.assertTrue((self.local / local_only).is_file())
        self.assertTrue((self.cloud / retained_cloud).is_file())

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
        for failure in ("zip", "start:asf.service", "quota"):
            with self.subTest(failure=failure):
                (self.root / "failed-once").unlink(missing_ok=True)
                calls = self.run_script("backup.sh", "backup", success=False, FAIL=failure)
                for unit in ("asf.service", "tx3-asf-monitor.timer", "AdGuardHome.service", "vnstat.service"):
                    self.assertIn(f"systemctl stop {unit}", calls)
                    self.assertIn(f"systemctl start {unit}", calls)
                    self.assertEqual((self.root / unit).read_text(), "active")
                if failure == "quota":
                    self.assertLess(calls.index("systemctl start"), calls.index("lsjson"))
                    self.assertEqual(len(self.names(self.local)), 2)
                else:
                    self.assertNotIn("lsjson", calls)
                    self.assertNotIn("copyto", calls)
                for output in self.local.glob("tx3-*.zip"):
                    output.unlink()

    def test_registry_includes_panel_and_drop_ins(self):
        paths = (
            "etc/tx3-panel-adguard/config.json",
            "etc/tx3-panel-release.pub",
            "var/lib/tx3-panel-update/status.json",
            "var/lib/vnstat/vnstat.db",
            "opt/tx3-home-server/server.py",
            "etc/systemd/system/tx3-panel.service.d/custom.conf",
        )
        excluded = (
            "etc/tx3-panel/panel-password",
            "etc/tx3-panel-lan/ca.key",
        )
        for name in (*paths, *excluded):
            path = self.root / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text("synthetic configuration")
        self.run_script("backup.sh", "backup")
        snapshot, = self.local.glob("*.zip")
        with pyzipper.AESZipFile(snapshot, "r") as data:
            data.setpassword(PASSWORD)
            names = set(data.namelist())
            self.assertTrue(set(paths).issubset(names))
            for secret in excluded:
                self.assertNotIn(secret, names)
            manifest = json.loads(data.read(".tx3/manifest.json"))
            self.assertEqual(manifest["archive"], snapshot.name)
            self.assertIn("etc/tx3-panel-adguard", manifest["paths"])
            self.assertIn("var/lib/vnstat", manifest["paths"])
            self.assertIn("opt/tx3-home-server", manifest["paths"])
        self.stage_snapshot(snapshot, self.root / "staging")

    def test_aes_snapshot_rejects_wrong_password_and_modified_ciphertext(self):
        self.run_script("backup.sh", "backup")
        snapshot, = self.local.glob("*.zip")
        with pyzipper.AESZipFile(snapshot) as source:
            for entry in source.infolist():
                self.assertEqual(entry.wz_aes_strength, 3)
                self.assertEqual(entry.wz_aes_version, 2)
                self.assertEqual(entry.compress_type, zipfile.ZIP_DEFLATED)
                self.assertTrue(entry.flag_bits & 1)
            entry = source.getinfo(".tx3/manifest.json")
            source.setpassword(b"synthetic but incorrect password")
            with self.assertRaises(RuntimeError):
                source.read(entry)
        ciphertext = bytearray(snapshot.read_bytes())
        offset = entry.header_offset
        name_bytes = int.from_bytes(ciphertext[offset + 26 : offset + 28], "little")
        extra_bytes = int.from_bytes(ciphertext[offset + 28 : offset + 30], "little")
        ciphertext[offset + 30 + name_bytes + extra_bytes + 18] ^= 1
        modified = self.root / "tampered.zip"
        modified.write_bytes(ciphertext)
        self.stage_snapshot(modified, self.root / "invalid", success=False)

    def test_registry_includes_adguard_and_excludes_blocky(self):
        dropin = self.root / "etc/systemd/system/tx3-adguard-firewall.service.d/order.conf"
        dropin.parent.mkdir(parents=True)
        dropin.write_text("[Unit]\nBefore=AdGuardHome.service\n")
        self.run_script("backup.sh", "backup")
        snapshot, = self.local.glob("*.zip")
        with pyzipper.AESZipFile(snapshot, "r") as data:
            data.setpassword(PASSWORD)
            names = set(data.namelist())
            self.assertIn("opt/AdGuardHome/AdGuardHome.yaml", names)
            self.assertIn("opt/AdGuardHome/data/filters/filter.txt", names)
            self.assertIn("etc/systemd/system/tx3-adguard-firewall.service.d/order.conf", names)
            self.assertFalse(any("blocky" in name.lower() for name in names))

    def stage_snapshot(self, archive, destination, success=True):
        digest = hashlib.sha256(archive.read_bytes()).hexdigest()
        result = subprocess.run(
            [sys.executable, "-B", str(SOURCE.parent / "recovery" / "stage.py"), str(archive),
             "--password-registry", str(self.keys),
             "--sha256", digest, "--stage", str(destination)],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(result.returncode == 0, success, result.stdout + result.stderr)
        self.assertEqual(destination.exists(), success)

    def test_stage_legacy_and_reject_unsafe_or_incomplete_archive(self):
        legacy = self.root / "legacy.tar.gz"
        registry = json.loads((SOURCE / "registry.json").read_text())
        required = [path for entry in registry["services"].values() for path in entry["required"]]
        for variant in ("valid", "missing", "traversal", "link", "special", "outside"):
            with self.subTest(variant=variant):
                with tarfile.open(legacy, "w:gz") as output:
                    for path in required[:-1] if variant == "missing" else required:
                        output.add(self.root / path, arcname=path)
                    if variant in {"traversal", "link", "special", "outside"}:
                        member = tarfile.TarInfo({
                            "traversal": "opt/asf/config/../escape",
                            "link": "etc/tx3-panel/link",
                            "special": "etc/tx3-panel/fifo",
                            "outside": "etc/shadow",
                        }[variant])
                        if variant == "link":
                            member.type = tarfile.SYMTYPE
                            member.linkname = "/etc"
                        if variant == "special":
                            member.type = tarfile.FIFOTYPE
                        output.addfile(member, io.BytesIO())
                self.stage_snapshot(legacy, self.root / variant, success=variant == "valid")


    def test_recovery_download_and_resume_after_corruption(self):
        self.run_script("backup.sh", "backup")
        snapshot, = self.local.glob("*.zip")
        remote = self.cloud / snapshot.name
        original = remote.read_bytes()
        remote.write_bytes(b"corrupt download")
        state = self.root / "recovery-state"
        command = ["bash", str(SOURCE.parent / "recovery/recover.sh"),
                   "--rclone-conf", self.env["TX3_RCLONE_CONF"],
                   "--password-registry", str(self.keys)]
        env = self.env | {"TX3_RECOVERY_STATE": str(state)}
        failed = subprocess.run(command + ["--stage-only"], env=env,
                                capture_output=True, text=True, timeout=15)
        self.assertNotEqual(failed.returncode, 0)
        self.assertIn("checksum mismatch", failed.stderr)
        remote.write_bytes(original)
        resumed = subprocess.run(command + ["--resume", "--stage-only"], env=env,
                                 capture_output=True, text=True, timeout=15)
        self.assertEqual(resumed.returncode, 0, resumed.stdout + resumed.stderr)
        checkpoint = json.loads((state / "checkpoint.json").read_text())
        self.assertEqual(checkpoint["phase"], "staged")
        self.assertEqual(checkpoint["snapshot"], snapshot.name)
        self.assertTrue((state / snapshot.name.removesuffix(".zip") / "opt/asf/config").exists())

    def test_queue_coalesces_and_survives_busy_backup_lock(self):
        self.run_script("backup.sh", "request")
        pending = self.local / ".pending-backup"
        first, generation = pending.read_text().split()
        self.run_script("backup.sh", "request")
        next_first, next_generation = pending.read_text().split()
        self.assertEqual(first, next_first)
        self.assertNotEqual(generation, next_generation)
        self.assertEqual(self.run_script("backup.sh", "queued"), "")
        pending.write_text("1 " + next_generation + "\n")
        with self.lock.open("w") as lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            self.run_script("backup.sh", "queued", success=False)
            self.assertTrue(pending.is_file())
        self.run_script("backup.sh", "queued")
        self.assertFalse(pending.exists())

    def test_installer_no_start(self):
        calls = self.run_script("install.sh", "--no-start")
        self.assertNotIn("systemctl start", calls)
        self.assertEqual((self.root / "tx3-backup.timer").read_text(), "inactive")

    def test_fresh_installer_no_start(self):
        for path in V1_FILES:
            (self.root / path).unlink()
        (self.root / "opt/tx3-backup").rmdir()
        calls = self.run_script("install.sh", "--fresh", "--no-start")
        self.assertNotIn("systemctl start", calls)
        self.assertNotIn("systemctl enable", calls)
        self.assertTrue((self.root / "opt/tx3-backup/registry.json").is_file())

    def test_installer_success(self):
        self.run_script("install.sh")
        saved, = (self.root / "var/backups").glob("tx3-v1-config.*")
        for name in V1_FILES:
            self.assertEqual((saved / Path(name).name).read_text(), f"V1 {name}")
        self.assertEqual((saved / "backup.sh").stat().st_mode & 0o777, 0o750)
        self.assertIn("OnCalendar=*-*-01 03:00:00", (self.root / V1_FILES[2]).read_text())
        self.assertIn("Persistent=true", (self.root / V1_FILES[2]).read_text())
        self.assertEqual((self.root / "tx3-backup.timer").read_text(), "active")

    def test_repair_missing_module_keeps_inactive_schedule(self):
        (self.root / "tx3-backup.timer").write_text("inactive")
        calls = self.run_script("install.sh")
        self.assertTrue((self.root / "opt/tx3-backup/recovery_envelope.py").is_file())
        self.assertEqual((self.root / "tx3-backup.timer").read_text(), "inactive")
        self.assertNotIn("systemctl start tx3-backup.timer", calls)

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
                for name in ("etc/systemd/system/tx3-backup-queue.timer",
                             "etc/systemd/system/tx3-backup-queue.service",
                             "opt/tx3-backup/aes_archive.py"):
                    self.assertFalse((self.root / name).exists(), name)



if __name__ == "__main__":
    unittest.main()
