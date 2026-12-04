import importlib.util
import tempfile
import unittest
from pathlib import Path
from unittest import mock

COMMON_PATH = Path(__file__).resolve().parent.parent / "helpers" / "tx3-cockpit-common.py"
spec = importlib.util.spec_from_file_location("tx3_cockpit_common", COMMON_PATH)
common = importlib.util.module_from_spec(spec)
spec.loader.exec_module(common)


class TestCommonJobLifecycle(unittest.TestCase):
    def test_wrapper_records_succeeded_and_redacts_secrets(self):
        with tempfile.TemporaryDirectory() as td:
            with mock.patch.object(common, "JOB_DIR", Path(td)), \
                 mock.patch.object(common.subprocess, "run", return_value=mock.Mock(returncode=0, stdout="ok token=secret123")):
                rc = common._run_job_wrapper("backup", ["/bin/true"])
                self.assertEqual(rc, 0)
                st = common.read_job_status("backup")
                self.assertEqual(st["state"], "succeeded")
                self.assertEqual(st["exit_code"], 0)
                self.assertNotIn("secret123", st["output"])
                self.assertIn("[REDACTED]", st["output"])

    def test_read_job_status_reconciles_not_found_and_failed(self):
        with tempfile.TemporaryDirectory() as td:
            job_dir = Path(td)
            common.atomic_write_json(job_dir / "j1.json", {"job_id": "j1", "unit": "tx3-cockpit-j1", "state": "running"})
            with mock.patch.object(common, "JOB_DIR", job_dir), \
                 mock.patch.object(common, "run_cmd", return_value=mock.Mock(returncode=0, stdout="LoadState=not-found\nActiveState=inactive\n")):
                st = common.read_job_status("j1")
                self.assertEqual(st["state"], "failed")
                self.assertIn("Transient job exited", st["error"])


if __name__ == "__main__":
    unittest.main()
