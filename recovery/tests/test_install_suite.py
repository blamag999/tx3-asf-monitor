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
                     "opt/tx3-asf-monitor/collector.py", "etc/tx3-asf-monitor/config.json",
                     "etc/systemd/system/tx3-backup.timer"):
            self.write(path, "original\n")
        self.write("opt/tx3-panel/VERSION", "panel-v1.1.5\n")
        for path in ("run/lock", "var/backups", "bin"):
            (self.root / path).mkdir(parents=True)
        self.write("bundle/control-panel/VERSION", "panel-v1.2.2\n")
        self.write("bundle/backup/registry.json", "{}\n")
        self.write("bundle/backup/rclone-recovery.py", "")
        for path in ("recovery/recover.sh", "recovery/inventory.sh", "recovery/stage.py", "recovery/apply.sh", "recovery/restore-data.py",
                     "docs/07-RECOVERY.md"):
            self.write("bundle/" + path, "")
        self.write("bundle/backup/install.sh",
                   '[[ $1 == --no-start ]] && echo upgraded > "$FIXTURE/opt/tx3-backup/backup.sh"\n')
        self.write("bundle/monitor/install.sh",
                   '[[ $1 == --no-start ]] && echo upgraded > "$FIXTURE/opt/tx3-asf-monitor/collector.py"\n')
        self.write("bundle/control-panel/install.sh", 'exit "${PANEL_EXIT:-0}"\n')
        mock = self.write("bin/systemctl", """#!/bin/bash
printf '%s\\n' "$*" >> "$FIXTURE/calls"
case "$1" in
    show) echo active ;;
    is-enabled) echo enabled ;;
esac
""")
        mock.chmod(0o755)
        text = INSTALLER.read_text().replace("[[ $EUID == 0 ]]", "[[ -n $FIXTURE ]]")
        for path in ("/opt/", "/etc/", "/run/lock/", "/var/backups/"):
            text = text.replace(path, str(self.root) + path)
        self.script = self.write("bundle/recovery/install-suite.sh", text)

    def write(self, name, text):
        path = self.root / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def install(self, panel_exit):
        env = os.environ | {"FIXTURE": str(self.root), "PANEL_EXIT": str(panel_exit),
                            "PATH": f"{self.root / 'bin'}:{os.environ['PATH']}"}
        return subprocess.run(["bash", self.script], capture_output=True, text=True, env=env, timeout=12)

    def test_install_keeps_owner_config(self):
        result = self.install(0)
        self.assertEqual(result.returncode, 0, result.stderr)
        self.assertEqual((self.root / "etc/tx3-asf-monitor/config.json").read_text(), "original\n")
        self.assertEqual((self.root / "opt/tx3-backup/backup.sh").read_text(), "upgraded\n")
        self.assertTrue((self.root / "opt/tx3-recovery/recovery/recover.sh").is_file())

    def test_panel_failure_restores_previous_backup_and_monitor(self):
        result = self.install(1)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("Previous suite files restored", result.stderr)
        for path in ("opt/tx3-backup/backup.sh", "opt/tx3-asf-monitor/collector.py",
                     "etc/systemd/system/tx3-backup.timer"):
            self.assertEqual((self.root / path).read_text(), "original\n")
        self.assertFalse((self.root / "opt/tx3-recovery").exists())
        self.assertIn("start tx3-backup.timer", (self.root / "calls").read_text())
