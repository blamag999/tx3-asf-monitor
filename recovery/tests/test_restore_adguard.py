import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile
import tempfile
import unittest

SCRIPT = Path(__file__).resolve().parents[1] / "restore-adguard.sh"


class AdGuardRestoreTest(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.stage = self.root / "stage"
        for name, data in {
            ".tx3/manifest.json": "{}\n",
            ".tx3/registry.json": "{}\n",
            "opt/AdGuardHome/AdGuardHome.yaml": "users:\n  - password: synthetic\n",
            "opt/AdGuardHome/data/filters/1.txt": "filter\n",
            "etc/systemd/system/AdGuardHome.service": "[Unit]\n",
            "etc/systemd/system/tx3-adguard-firewall.service": "[Unit]\n",
            "usr/local/sbin/tx3-adguard-firewall": "#!/bin/sh\n",
        }.items():
            self.write(self.stage / name, data)
        self.trusted = self.root / "trusted"
        self.write(self.trusted / "firewall.sh", "#!/bin/sh\n# trusted firewall\n")
        self.write(self.trusted / "tx3-adguard-firewall.service", "[Unit]\n# trusted unit\n")
        self.write(self.trusted / "AdGuardHome.service.d/firewall.conf", "[Unit]\n")
        firewall_config = self.write(
            self.root / "etc/tx3-adguard-firewall.conf",
            "TX3_LAN_IF=eth0\nTX3_ROUTER_IPV4=192.0.2.1\n",
        )
        firewall_config.chmod(0o600)
        self.write(self.root / "opt/AdGuardHome/AdGuardHome", "old binary\n")
        release = self.root / "release.tar.gz"
        payload = b"#!/bin/sh\necho 'AdGuard Home, version v1.0.1'\n"
        with tarfile.open(release, "w:gz") as output:
            member = tarfile.TarInfo("AdGuardHome/AdGuardHome")
            member.mode = 0o755
            member.size = len(payload)
            output.addfile(member, io.BytesIO(payload))
        digest = hashlib.sha256(release.read_bytes()).hexdigest()
        vendor = SCRIPT.with_name("adguard-vendor.sh").read_text().replace(
            "65f64d207757b6335a79cae2c4de5576c61d42baefd09486dab4df8102ffd34e", digest
        )
        self.write(self.root / "adguard-vendor.sh", vendor)
        script = SCRIPT.read_text()
        script = script.replace('[[ $EUID == 0 ]]', '[[ -n ${FIXTURE:-} ]]')
        self.script = self.write(self.root / "restore.sh", script)
        self.script.chmod(0o755)
        tools = self.root / "bin"
        tools.mkdir()
        curl = self.write(tools / "curl", """#!/bin/bash
while (( $# )); do
  if [[ $1 == -o ]]; then cp "$FIXTURE/release.tar.gz" "$2"; exit; fi
  shift
done
exit 2
""")
        systemctl = self.write(tools / "systemctl", """#!/bin/bash
echo "$*" >> "$FIXTURE/calls"
unit=${!#}
if [[ $1 == is-active ]]; then echo active; exit 0; fi
if [[ $1 == start && $unit == AdGuardHome.service && ${FAIL_START:-0} == 1 ]]; then exit 1; fi
exit 0
""")
        analyze = self.write(tools / "systemd-analyze", "#!/bin/sh\nexit 0\n")
        install = self.write(tools / "install", """#!/bin/bash
args=()
while (( $# )); do
  case $1 in -o|-g) shift 2 ;; *) args+=("$1"); shift ;; esac
done
exec /usr/bin/install "${args[@]}"
""")
        chown = self.write(tools / "chown", "#!/bin/sh\nexit 0\n")
        for tool in (curl, systemctl, analyze, install, chown):
            tool.chmod(0o755)
        (self.root / "calls").touch()
        self.env = os.environ | {
            "FIXTURE": str(self.root),
            "TX3_RECOVERY_ROOT": str(self.root),
            "PATH": f"{tools}:{os.environ['PATH']}",
        }

    @staticmethod
    def write(path, text):
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path

    def run_restore(self, fail=False):
        return subprocess.run(
            ["bash", str(self.script), str(self.stage), str(self.trusted)],
            env=self.env | {"FAIL_START": "1" if fail else "0"},
            capture_output=True, text=True, timeout=15,
        )

    def test_restores_private_data_and_start_order(self):
        result = self.run_restore()
        self.assertEqual(result.returncode, 0, result.stdout + result.stderr)
        yaml = self.root / "opt/AdGuardHome/AdGuardHome.yaml"
        self.assertEqual(yaml.stat().st_mode & 0o777, 0o600)
        self.assertIn("trusted firewall", (self.root / "usr/local/sbin/tx3-adguard-firewall").read_text())
        calls = (self.root / "calls").read_text()
        self.assertLess(calls.index("start tx3-adguard-firewall.service"),
                        calls.index("start AdGuardHome.service"))

    def test_start_failure_rolls_back_previous_binary(self):
        result = self.run_restore(fail=True)
        self.assertNotEqual(result.returncode, 0)
        self.assertIn("previous files restored", result.stderr)
        self.assertEqual((self.root / "opt/AdGuardHome/AdGuardHome").read_text(), "old binary\n")


if __name__ == "__main__":
    unittest.main()
