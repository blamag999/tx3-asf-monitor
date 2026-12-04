import importlib.util
import io
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HELPER_PATH = Path(__file__).resolve().parent.parent / "helpers" / "tx3-cockpit-backup.py"
spec = importlib.util.spec_from_file_location("tx3_cockpit_backup", HELPER_PATH)
bkp = importlib.util.module_from_spec(spec)
spec.loader.exec_module(bkp)


class TestBackupHelper(unittest.TestCase):
    def test_baseline_protection_blocks_delete(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "tx3-2026-12-04_010000.zip"
            archive.write_bytes(b"zipdata")
            env_file = root / "baseline.env"
            sha = bkp._sha256_file(archive)
            env_file.write_text(f"TX3_BASELINE={archive.name}\nTX3_BASELINE_SHA256={sha}\n", encoding="utf-8")

            with mock.patch.object(bkp, "BACKUP_DIR", root), \
                 mock.patch.object(bkp, "BASELINE_ENV", env_file), \
                 mock.patch.object(bkp, "BACKUP_LOCK", root / "bkp.lock"), \
                 mock.patch.object(bkp.common, "require_root"), \
                 mock.patch.object(bkp.common, "read_json_stdin", return_value={"name": archive.name, "tier": "local", "confirm": True}):
                with self.assertRaises(PermissionError):
                    bkp.cmd_archive_delete()
                self.assertTrue(archive.exists())

    def test_non_baseline_delete_succeeds(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            archive = root / "tx3-2026-12-04_020000.zip"
            archive.write_bytes(b"zipdata")
            env_file = root / "baseline.env"

            with mock.patch.object(bkp, "BACKUP_DIR", root), \
                 mock.patch.object(bkp, "BASELINE_ENV", env_file), \
                 mock.patch.object(bkp, "BACKUP_LOCK", root / "bkp.lock"), \
                 mock.patch.object(bkp.common, "require_root"), \
                 mock.patch.object(bkp.common, "read_json_stdin", return_value={"name": archive.name, "tier": "local", "confirm": True}):
                buf = io.StringIO()
                with mock.patch.object(sys, "stdout", buf):
                    bkp.cmd_archive_delete()
                out = json.loads(buf.getvalue())
                self.assertTrue(out["deleted_local"])
                self.assertFalse(archive.exists())


if __name__ == "__main__":
    unittest.main()
