import json
import os
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent.parent
COCKPIT_DIR = REPO_ROOT / "cockpit"
INSTALLER = COCKPIT_DIR / "install-extensions.sh"
GIT_BASH = Path(r"C:\Program Files\Git\bin\bash.exe")


def _to_posix(p: Path) -> str:
    s = str(p).replace("\\", "/")
    if len(s) >= 2 and s[1] == ":":
        return "/" + s[0].lower() + s[2:]
    return s


class TestInstallerFunctional(unittest.TestCase):
    @unittest.skipUnless(GIT_BASH.is_file(), "Git Bash required for shell installer tests")
    def test_rollback_isolation_and_fail_closed_integrity(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            home_dir = root / "home"
            home_dir.mkdir()
            # Copy cockpit + optimization into sandbox so we can test update + fail-closed corruption
            sb_repo = root / "repo"
            shutil.copytree(COCKPIT_DIR / "dist", sb_repo / "cockpit" / "dist")
            shutil.copytree(COCKPIT_DIR / "helpers", sb_repo / "cockpit" / "helpers")
            shutil.copy2(INSTALLER, sb_repo / "cockpit" / "install-extensions.sh")
            shutil.copytree(REPO_ROOT / "optimization", sb_repo / "optimization")

            env = {
                **os.environ,
                "HOME": str(home_dir),
                "XDG_DATA_HOME": str(home_dir / ".local" / "share"),
            }
            inst_posix = _to_posix(sb_repo / "cockpit" / "install-extensions.sh")

            # 1. Install all 5 packages
            r1 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "all", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r1.returncode, 0, r1.stderr)
            installed_json = home_dir / ".local" / "state" / "tx3-cockpit" / "installed.json"
            data1 = json.loads(installed_json.read_text(encoding="utf-8"))
            self.assertEqual(len(data1["packages"]), 5)

            # 2. Fail closed on extra unexpected file in cockpit-home-server
            extra = sb_repo / "cockpit" / "dist" / "cockpit-home-server" / "evil.txt"
            extra.write_text("bad", encoding="utf-8")
            r_bad = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "cockpit-home-server", "--verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertNotEqual(r_bad.returncode, 0)
            extra.unlink()

            # 3. Update ONLY cockpit-home-server (--no-verify to simulate v2 content), then rollback
            marker = sb_repo / "cockpit" / "dist" / "cockpit-home-server" / "index.html"
            orig_html = marker.read_text(encoding="utf-8")
            marker.write_text(orig_html + "<!-- v2 -->\n", encoding="utf-8")
            r2 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--packages", "cockpit-home-server", "--no-verify"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r2.returncode, 0, r2.stderr)

            # 4. Rollback: cockpit-home-server reverts to v1, other 4 packages remain intact!
            r3 = subprocess.run(
                [str(GIT_BASH), inst_posix, "--scope", "user", "--rollback"],
                env=env, capture_output=True, text=True, timeout=30,
            )
            self.assertEqual(r3.returncode, 0, r3.stderr)
            restored_html = (home_dir / ".local" / "share" / "cockpit" / "tx3-home-server" / "index.html").read_text(encoding="utf-8")
            self.assertEqual(restored_html, orig_html)
            for other in ("tx3-compact-overview", "tx3-backup", "tx3-optimization", "tx3-maintenance"):
                self.assertTrue((home_dir / ".local" / "share" / "cockpit" / other / "manifest.json").is_file(), f"{other} missing after rollback")


if __name__ == "__main__":
    unittest.main()
