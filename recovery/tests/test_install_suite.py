import os
from pathlib import Path
import subprocess
import tempfile
import unittest

INSTALLER = Path(__file__).resolve().parents[1] / "install-suite.sh"


class SuiteInstallTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.bundle = self.root / "bundle"
        for path in ("opt/tx3-panel/VERSION", "opt/tx3-backup/backup.sh",
                     "opt/tx3-backup/aes_archive.py",
                     "opt/tx3-asf-monitor/collector.py", "etc/tx3-asf-monitor/config.json",
                     "etc/systemd/system/tx3-backup.timer"):
            self.write(path, "original\n")
        self.write("opt/tx3-panel/VERSION", "panel-v1.1.5\n")
        for path in ("run/lock", "var/backups", "bin"):
            (self.root / path).mkdir(parents=True)
        self.write("opt/asf/ArchiSteamFarm", "").chmod(0o755)
        self.write("opt/AdGuardHome/AdGuardHome", "").chmod(0o755)
        self.write("etc/systemd/system/asf.service.d/tx3-hardening.conf", "original\n")
        self.write("bundle/asf/systemd/asf.service.d/tx3-hardening.conf", "[Service]\n")
        self.write("bundle/extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf", "[Service]\n")
        self.write("bundle/control-panel/VERSION", "panel-v1.5.0\n")
        for name in ("firewall.sh", "install-lan.sh", "stop-lan.sh", "notify.py", "status.py",
                     "lan_tools.py", "tx3-adguard-firewall.service", "tx3-management-firewall.service"):
            self.write(f"bundle/extensions/home-server/{name}", "")
        self.write("bundle/armbian/ssh/00-tx3-no-x11.conf", "X11Forwarding no\n")
        self.write("bundle/backup/registry.json", "{}\n")
        for name in ("rclone-recovery.py", "aes-install.sh", "aes_archive.py", "aes-requirements.txt"):
            self.write(f"bundle/backup/{name}", "")
        for path in ("recovery/recover.sh", "recovery/inventory.sh", "recovery/stage.py", "recovery/apply.sh", "recovery/restore-data.py",
                     "recovery/restore-adguard.sh", "recovery/adguard-vendor.sh",
                     "recovery/install-adguard.sh", "recovery/verified-release.sh",
                     "docs/07-RECOVERY.md"):
            self.write("bundle/" + path, "")
        self.write("bundle/backup/install.sh",
                   '[[ $1 == --no-start ]] && echo upgraded > "$FIXTURE/opt/tx3-backup/backup.sh"\necho upgraded > "$FIXTURE/opt/tx3-backup/aes_archive.py"\n')
        self.write("bundle/monitor/install.sh",
                   '[[ $1 == --no-start ]] && echo upgraded > "$FIXTURE/opt/tx3-asf-monitor/collector.py"\n')
        self.write("bundle/control-panel/install.sh",
                   '[[ $PANEL_EXIT == 0 ]] || exit "$PANEL_EXIT"\n'
                   '[[ -f "$TX3_SUITE_SNAPSHOT/snapshot-ready" ]] || exit 1\n'
                   'printf "%s\\n" "${TX3_SUITE_SNAPSHOT##*/}" > "$FIXTURE/opt/tx3-panel/suite-rollback-id"\n'
                   'cp "$TX3_SUITE_SNAPSHOT$FIXTURE/opt/tx3-panel/VERSION" "$FIXTURE/opt/tx3-panel/rollback-version"\n'
                    'cp "$TX3_SUITE_SNAPSHOT/next-components.json" "$FIXTURE/opt/tx3-panel/suite-components.json"\n'
                   'echo panel >> "$FIXTURE/installs"\n'
                   'cp control-panel/VERSION "$FIXTURE/opt/tx3-panel/VERSION"\n')
        mock = self.write("bin/systemctl", """#!/bin/bash
printf '%s\\n' "$*" >> "$FIXTURE/calls"
case "$1" in
    show) echo active ;;
    is-enabled) echo enabled ;;
esac
""")
        mock.chmod(0o755)
        text = INSTALLER.read_text().replace("[[ $EUID == 0 ]]", "[[ -n $FIXTURE ]]")
        text = text.replace("== 0:700", '== "$(id -u):700"')
        for path in ("/opt/", "/etc/", "/run/lock/", "/var/backups/", "/usr/local/"):
            text = text.replace(path, str(self.root) + path)
        self.script = self.write("bundle/recovery/install-suite.sh", text)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def install(self, panel_exit, *args):
        env = os.environ | {"FIXTURE": str(self.root), "PANEL_EXIT": str(panel_exit),
                            "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}"}
        return subprocess.run(["bash", self.script, *args], capture_output=True, text=True, env=env, timeout=12)

    def test_install_keeps_owner_config(self):
        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "etc/tx3-asf-monitor/config.json").read_text(), "original\n")
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "upgraded\n")
        for path in ("recovery/recover.sh", "recovery/restore-adguard.sh",
                     "backup/aes_archive.py", "backup/aes-install.sh", "backup/aes-requirements.txt"):
            self.assertTrue((self.root / "opt/tx3-recovery" / path).is_file())
        for unit in ("asf", "AdGuardHome"):
            dropin = self.root / f"etc/systemd/system/{unit}.service.d/tx3-hardening.conf"
            self.assertEqual(dropin.read_text(), "[Service]\n")
            self.assertEqual(dropin.stat().st_mode & 0o777, 0o644)

    def test_panel_failure_restores_previous_backup_and_monitor(self):
        result = self.install(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Previous suite files restored", result.stderr)
        for path in ("opt/tx3-backup/backup.sh", "opt/tx3-backup/aes_archive.py",
                     "opt/tx3-asf-monitor/collector.py",
                     "etc/systemd/system/tx3-backup.timer",
                     "etc/systemd/system/asf.service.d/tx3-hardening.conf"):
            self.assertEqual((self.root / path).read_text(), "original\n")
        self.assertFalse((self.root / "opt/tx3-recovery").exists())
        self.assertFalse((self.root / "etc/systemd/system/AdGuardHome.service.d/tx3-hardening.conf").exists())
        self.assertIn("start tx3-backup.timer", (self.root / "calls").read_text())

    def test_backup_failure_restores_previous_backup(self):
        self.write("bundle/backup/install.sh", (
            "#!/bin/sh\n"
            'echo modified > "$FIXTURE/opt/tx3-backup/backup.sh"\n'
            "exit 1\n"
        ))
        result = self.install(0)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Previous suite files restored", result.stderr)
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "original\n")

    def test_manual_rollback_restores_whole_suite(self):
        curl = self.write("bin/curl", "#!/bin/sh\nexit 0\n")
        curl.chmod(0o755)
        self.assertEqual(self.install(0).returncode, 0)
        result = self.install(0, "--rollback")
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "opt/tx3-panel/VERSION").read_text(), "panel-v1.1.5\n")
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "original\n")
        self.assertEqual((self.root / "opt/tx3-asf-monitor/collector.py").read_text(), "original\n")
        self.assertFalse((self.root / "opt/tx3-recovery").exists())

    def test_panel_change_does_not_replace_backup_or_restart_monitor(self):
        initial = self.install(0)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        self.write("opt/tx3-backup/backup.sh", "keep local backup\n")
        self.write("opt/tx3-asf-monitor/collector.py", "keep local monitor\n")
        self.write("bundle/control-panel/VERSION", "panel-v1.5.1\n")
        self.write("bundle/control-panel/static/admin.js", "// Panel-only change\n")
        self.write("calls", "")
        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "installs").read_text().splitlines(), ["panel", "panel"])
        self.assertEqual((self.root / "opt/tx3-panel/VERSION").read_text(), "panel-v1.5.1\n")
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "keep local backup\n")
        self.assertEqual((self.root / "opt/tx3-asf-monitor/collector.py").read_text(), "keep local monitor\n")
        self.assertNotIn("tx3-asf-monitor", (self.root / "calls").read_text())

    def test_monitor_change_keeps_panel_runtime_and_backup(self):
        initial = self.install(0)
        self.assertEqual(initial.returncode, 0, initial.stderr)
        self.write("opt/tx3-backup/backup.sh", "keep local backup\n")
        self.write("bundle/control-panel/VERSION", "panel-v1.5.1\n")
        self.write("bundle/monitor/collector.py", "# Monitor-only change\n")
        self.write("calls", "")
        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "installs").read_text().splitlines(), ["panel"])
        self.assertEqual((self.root / "opt/tx3-panel/VERSION").read_text(), "panel-v1.5.1\n")
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "keep local backup\n")
        self.assertNotIn("tx3-backup", (self.root / "calls").read_text())

    def test_preflight_initializes_valid_backup_registry(self):
        self.write("etc/tx3-backup/passwords.json", "{}\n")
        self.assertEqual(self.install(0).returncode, 0)
        self.assertEqual((self.root / "etc/tx3-backup/passwords.json").read_text(encoding="utf-8"), "{}\n")

    def test_ota_provisions_missing_managed_features_when_digests_match(self):
        for name in ("tx3-cpufreq.sh", "tx3-journal-persistent.sh", "tx3-journal-nocow.sh", "tx3-radio.sh"):
            self.write(f"bundle/optimization/{name}", "#!/bin/sh\n")
        self.write("bundle/backup/recovery_envelope.py", "# envelope\n")
        self.write("bundle/backup/install.sh", (
            "#!/bin/sh\n"
            '[[ $1 == --no-start ]] && echo upgraded > "$FIXTURE/opt/tx3-backup/backup.sh"\n'
            'cp backup/recovery_envelope.py "$FIXTURE/opt/tx3-backup/recovery_envelope.py"\n'
            'echo upgraded > "$FIXTURE/opt/tx3-backup/aes_archive.py"\n'
        ))
        self.assertEqual(self.install(0).returncode, 0)

        # Simulate an older installation whose suite-components.json matches digests
        # but is missing newly added/deleted runtime files and drop-ins.
        (self.root / "usr/local/libexec/tx3-optimization/tx3-radio.sh").unlink()
        (self.root / "opt/tx3-recovery/recovery/verified-release.sh").unlink()
        (self.root / "opt/tx3-backup/recovery_envelope.py").unlink()
        (self.root / "etc/systemd/system/AdGuardHome.service.d/tx3-hardening.conf").unlink()
        self.write("bundle/control-panel/VERSION", "panel-v1.5.1\n")

        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertTrue((self.root / "usr/local/libexec/tx3-optimization/tx3-radio.sh").is_file())
        self.assertTrue((self.root / "opt/tx3-recovery/recovery/verified-release.sh").is_file())
        self.assertTrue((self.root / "opt/tx3-backup/recovery_envelope.py").is_file())
        self.assertTrue((self.root / "etc/systemd/system/AdGuardHome.service.d/tx3-hardening.conf").is_file())

    def test_ota_repairs_partial_backup_and_provisions_missing_monitor_config(self):
        (self.root / "opt/tx3-backup/backup.sh").unlink()
        (self.root / "opt/tx3-asf-monitor/collector.py").unlink()
        (self.root / "opt/tx3-asf-monitor").rmdir()
        (self.root / "etc/tx3-asf-monitor/config.json").unlink()
        self.write("bundle/backup/install.sh", (
            "#!/bin/sh\n"
            'if [ "$1" != --no-start ]; then exit 99; fi\n'
            'mkdir -p "$FIXTURE/opt/tx3-backup"\n'
            'echo repaired > "$FIXTURE/opt/tx3-backup/backup.sh"\n'
            'echo repaired > "$FIXTURE/opt/tx3-backup/aes_archive.py"\n'
        ))
        self.write("bundle/monitor/install.sh", (
            "#!/bin/sh\n"
            'mkdir -p "$FIXTURE/opt/tx3-asf-monitor"\n'
            'echo provisioned > "$FIXTURE/opt/tx3-asf-monitor/collector.py"\n'
        ))
        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "repaired\n")
        self.assertEqual((self.root / "opt/tx3-asf-monitor/collector.py").read_text(), "provisioned\n")
        import json
        cfg = json.loads((self.root / "etc/tx3-asf-monitor/config.json").read_text())
        self.assertEqual(cfg["url"], "")
        self.assertEqual(cfg["secret"], "")
        self.assertTrue(cfg["interface"])
