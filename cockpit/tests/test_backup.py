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
                 mock.patch.object(bkp.common, "read_json_stdin", return_value={"name": archive.name, "tier": "both", "confirm": True}):
                with self.assertRaises(PermissionError):
                    bkp.cmd_archive_delete()
                self.assertTrue(archive.exists())

    def test_cloud_delete_fails_closed_when_rclone_fails(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            with mock.patch.object(bkp, "BACKUP_DIR", root), \
                 mock.patch.object(bkp, "BASELINE_ENV", root / "baseline.env"), \
                 mock.patch.object(bkp, "BACKUP_LOCK", root / "bkp.lock"), \
                 mock.patch.object(bkp, "_detect_drive_remote", return_value="backupdrive"), \
                 mock.patch.object(bkp.common, "require_root"), \
                 mock.patch.object(bkp.common, "read_json_stdin", return_value={"name": "tx3-2026-12-04_020000.zip", "tier": "cloud", "confirm": True}), \
                 mock.patch.object(bkp.common, "run_cmd", return_value=mock.Mock(returncode=1, stderr="remote error")):
                with self.assertRaises(RuntimeError):
                    bkp.cmd_archive_delete()

    def test_cloud_inventory_merges_cloud_only_and_synced(self):
        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            local_only = root / "tx3-2026-12-04_010000.zip"
            synced = root / "tx3-2026-12-04_020000.zip"
            local_only.write_bytes(b"a")
            synced.write_bytes(b"b")
            lsjson = json.dumps([
                {"Name": "tx3-2026-12-04_020000.zip", "Size": 1, "IsDir": False},
                {"Name": "tx3-2026-12-04_030000.zip", "Size": 2, "IsDir": False},
            ])
            with mock.patch.object(bkp, "BACKUP_DIR", root), \
                 mock.patch.object(bkp.common, "run_cmd", return_value=mock.Mock(returncode=0, stdout=lsjson)):
                items, status = bkp._list_archives({"name": None, "sha256": None}, "backupdrive")
                self.assertEqual(status, "live")
                by_name = {i["name"]: i for i in items}
                self.assertTrue(by_name["tx3-2026-12-04_010000.zip"]["local"])
                self.assertFalse(by_name["tx3-2026-12-04_010000.zip"]["cloud"])
                self.assertTrue(by_name["tx3-2026-12-04_020000.zip"]["local"])
                self.assertTrue(by_name["tx3-2026-12-04_020000.zip"]["cloud"])
                self.assertFalse(by_name["tx3-2026-12-04_030000.zip"]["local"])
                self.assertTrue(by_name["tx3-2026-12-04_030000.zip"]["cloud"])

    def test_check_job_records_sync_and_verify_separately(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(bkp.common, "JOB_DIR", Path(td)), \
                 mock.patch.object(bkp.common, "run_cmd", side_effect=[
                     mock.Mock(returncode=0, stdout="sync ok", stderr=""),
                     mock.Mock(returncode=1, stdout="", stderr="verify failed"),
                 ]):
                rc = bkp._run_check_job_wrapper()
                self.assertEqual(rc, 1)
                st = bkp.common.read_job_status("backup-check")
                self.assertEqual(st["state"], "failed")
                self.assertTrue(st["sync"]["ok"])
                self.assertFalse(st["verify"]["ok"])


if __name__ == "__main__":
    unittest.main()
