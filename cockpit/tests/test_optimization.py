import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HELPER_PATH = Path(__file__).resolve().parent.parent / "helpers" / "tx3-cockpit-optimization.py"
spec = importlib.util.spec_from_file_location("tx3_cockpit_optimization", HELPER_PATH)
opt = importlib.util.module_from_spec(spec)
spec.loader.exec_module(opt)


class TestOptimizationHelper(unittest.TestCase):
    def test_status_lists_all_six_optimizations(self):
        with mock.patch.object(opt.common, "run_cmd") as mrun:
            mrun.return_value = mock.Mock(returncode=0, stdout="state=not_applied\n")
            buf = io.StringIO()
            with mock.patch.object(sys, "stdout", buf):
                opt.cmd_status()
            out = json.loads(buf.getvalue())
            ids = [i["id"] for i in out["items"]]
            self.assertEqual(ids, ["cpufreq", "journal-persistent", "journal-nocow", "wifi", "bluetooth", "pcp"])

    def test_rejects_unknown_or_bulk_id(self):
        with mock.patch.object(opt.common, "require_root"), \
             mock.patch.object(opt.common, "read_json_stdin", return_value={"id": "all", "confirm": True}):
            with self.assertRaises(ValueError):
                opt.cmd_mutate("apply")


if __name__ == "__main__":
    unittest.main()
