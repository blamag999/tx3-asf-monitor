import json
import os
from pathlib import Path
import re
import shlex
import subprocess
import tempfile
import unittest

REPO_ROOT = Path(__file__).resolve().parents[2]
TX3_INSTALL = REPO_ROOT / "tx3-install.sh"


class Tx3InstallTest(unittest.TestCase):
    def test_cli_help_and_validation(self):
        help_run = subprocess.run(
            ["bash", str(TX3_INSTALL), "--help"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(help_run.returncode, 0, help_run.stderr)
        self.assertIn("tx3-install.sh install", help_run.stdout)
        self.assertIn("tx3-install.sh repair", help_run.stdout)

        bad_mode = subprocess.run(
            ["bash", str(TX3_INSTALL), "unknown-mode"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(bad_mode.returncode, 2)

        bad_comp = subprocess.run(
            ["bash", str(TX3_INSTALL), "install", "--components", "panel,bogus"],
            capture_output=True, text=True, timeout=10,
        )
        self.assertEqual(bad_comp.returncode, 2)

    def test_write_manifest_merges_incremental_components(self):
        script_text = TX3_INSTALL.read_text(encoding="utf-8")
        match = re.search(r"(?ms)^write_manifest\(\) \{\n.*?\nPY\n\}", script_text)
        self.assertIsNotNone(match)
        fn_body = match.group(0)

        with tempfile.TemporaryDirectory(prefix="tx3-manifest-test-") as tmp:
            manifest_dir = Path(tmp)
            env = os.environ | {"MANIFEST_DIR": str(manifest_dir)}

            def call_write(mode, components, checkpoint, health=""):
                cmd = (
                    "set -Eeuo pipefail\n"
                    f"SCRIPT_DIR={shlex.quote(str(REPO_ROOT))}\n"
                    f"MANIFEST_DIR={shlex.quote(str(manifest_dir))}\n"
                    'MANIFEST_PATH="$MANIFEST_DIR/install-manifest.json"\n'
                    f"MODE={shlex.quote(mode)}\n"
                    "TARGET_USER=tx3\n"
                    "LAN_IP=192.168.1.10\n"
                    f"COMPONENTS={shlex.quote(components)}\n"
                    f"{fn_body}\n"
                    f"write_manifest {shlex.quote(checkpoint)} {shlex.quote(health)}\n"
                )
                res = subprocess.run(["bash", "-c", cmd], capture_output=True, text=True, env=env, timeout=10)
                self.assertEqual(res.returncode, 0, res.stderr)
                return json.loads((manifest_dir / "install-manifest.json").read_text(encoding="utf-8"))

            first = call_write("install", "panel,asf", "complete", "  panel  Ready\n  asf  Pending authentication\n")
            self.assertEqual(first["components"], "panel,asf")
            self.assertEqual(first["panel_version"], (REPO_ROOT / "control-panel/VERSION").read_text().strip())
            self.assertEqual(first["component_details"]["panel"]["status"], "Ready")
            self.assertEqual(first["component_details"]["asf"]["status"], "Pending authentication")

            second = call_write("install", "adguard,optimization", "complete", "  adguard  Pending configuration\n  optimization  Ready\n")
            self.assertEqual(second["components"], "panel,asf,adguard,optimization")
            self.assertEqual(second["component_details"]["panel"]["status"], "Ready")
            self.assertEqual(second["component_details"]["asf"]["status"], "Pending authentication")
            self.assertEqual(second["component_details"]["adguard"]["status"], "Pending configuration")
            self.assertEqual(second["component_details"]["optimization"]["status"], "Ready")

            third = call_write("repair", "backup", "complete", "  backup  Pending configuration\n")
            self.assertEqual(third["components"], "panel,asf,adguard,backup,optimization")
            self.assertEqual(third["component_details"]["backup"]["status"], "Pending configuration")
            self.assertEqual(third["component_details"]["panel"]["status"], "Ready")


if __name__ == "__main__":
    unittest.main()
