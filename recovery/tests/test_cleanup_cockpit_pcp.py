"""Tests for recovery/cleanup-cockpit-pcp.sh."""
import subprocess
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent.parent / "cleanup-cockpit-pcp.sh"


class TestCleanupCockpitPcp(unittest.TestCase):
    def test_dry_run_is_safe(self):
        res = subprocess.run(
            ["bash", str(SCRIPT), "--dry-run"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=10,
            check=False,
        )
        self.assertEqual(res.returncode, 0, msg=res.stderr)
        self.assertIn("TX3 Cockpit & PCP Cleanup (dry-run)", res.stdout)
        self.assertIn("Preserved:", res.stdout)


if __name__ == "__main__":
    unittest.main()
