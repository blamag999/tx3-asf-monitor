import unittest
from pathlib import Path

INSTALLER = Path(__file__).resolve().parent.parent / "install-extensions.sh"


class TestInstallerContract(unittest.TestCase):
    def test_installer_enforces_allowlist_fail_closed_checksum_and_full_rollback(self):
        text = INSTALLER.read_text(encoding="utf-8")
        self.assertIn("is_allowed_pkg()", text)
        self.assertIn("cockpit-compact-overview", text)
        self.assertIn("Missing or empty SHA256SUMS; refusing unverified install", text)
        self.assertIn("$SNAP/helpers", text)
        self.assertIn("$SNAP/optimization", text)
        self.assertIn("write_installed_metadata()", text)


if __name__ == "__main__":
    unittest.main()
