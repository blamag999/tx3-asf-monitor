import json
from pathlib import Path
import re
import unittest

REGISTRY_PATH = Path(__file__).resolve().parents[1] / "registry.json"


class RegistryTest(unittest.TestCase):
    def setUp(self):
        self.registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))

    def all_paths(self):
        paths = set()
        for service in self.registry["services"].values():
            paths.update(service["required"])
            paths.update(service["optional"])
        return paths

    def test_schema_and_valid_relative_paths(self):
        self.assertEqual(self.registry["schema"], 1)
        for path in self.all_paths():
            self.assertRegex(path, r"^(?:[a-zA-Z0-9_@.-]+/)*[a-zA-Z0-9_@.-]+$")
            self.assertNotIn("..", path.split("/"))

    def test_required_and_optional_paths_present(self):
        paths = self.all_paths()
        expected = {
            "opt/asf/config",
            "opt/AdGuardHome/AdGuardHome.yaml",
            "opt/AdGuardHome/data",
            "opt/AdGuardHome/data/filters",
            "etc/tx3-panel-adguard",
            "etc/tx3-panel-release.pub",
            "var/lib/tx3-panel-update/status.json",
            "etc/tx3-asf-monitor",
            "var/lib/private/tx3-asf-monitor",
            "var/lib/vnstat",
            "usr/local/sbin/tx3-adguard-firewall",
            "etc/systemd/system/AdGuardHome.service.d/firewall.conf",
            "opt/tx3-home-server",
            "etc/ssh/sshd_config.d",
            "etc/systemd/resolved.conf.d",
            "etc/hostname",
            "etc/hosts",
        }
        self.assertTrue(expected.issubset(paths), f"Missing: {expected - paths}")

    def test_secrets_and_binaries_excluded(self):
        paths = self.all_paths()
        forbidden = {
            "etc/tx3-panel",
            "etc/tx3-panel/panel-password",
            "etc/tx3-panel-lan",
            "etc/tx3-panel-lan/ca.key",
            "rclone.conf",
            "var/lib/tailscale",
            "opt/asf/ArchiSteamFarm",
            "opt/AdGuardHome/AdGuardHome",
        }
        self.assertEqual(paths & forbidden, set())

    def test_reauth_required_present(self):
        reauth = self.registry.get("reauth_required")
        self.assertIsInstance(reauth, list)
        self.assertGreaterEqual(len(reauth), 4)
        joined = " ".join(reauth).lower()
        for keyword in ("tailscale", "panel", "rclone", "steam guard"):
            self.assertIn(keyword, joined)


if __name__ == "__main__":
    unittest.main()
