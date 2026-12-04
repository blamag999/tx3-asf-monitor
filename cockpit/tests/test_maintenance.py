import importlib.util
import io
import json
import sys
import unittest
from pathlib import Path
from unittest import mock

HELPER_PATH = Path(__file__).resolve().parent.parent / "helpers" / "tx3-cockpit-maintenance.py"
spec = importlib.util.spec_from_file_location("tx3_cockpit_maintenance", HELPER_PATH)
maint_helper = importlib.util.module_from_spec(spec)
spec.loader.exec_module(maint_helper)


class TestMaintenanceHelper(unittest.TestCase):
    def test_status_preserves_legacy_cp_and_hold_deploy(self):
        with mock.patch.object(maint_helper, "_unit_active", return_value="active"), \
             mock.patch.object(maint_helper, "_installed_extensions", return_value={"packages": {"cockpit-home-server": {"state": "applied"}}}):
            buf = io.StringIO()
            with mock.patch.object(sys, "stdout", buf):
                maint_helper.cmd_status()
            out = json.loads(buf.getvalue())
            self.assertTrue(out["ok"])
            self.assertTrue(out["migration"]["hold_deploy"])
            self.assertEqual(out["migration"]["legacy_cp"], "active")

    def test_update_apply_requires_root_and_rejects_downgrade(self):
        with mock.patch.object(maint_helper.common, "require_root", side_effect=PermissionError("Root required")):
            with self.assertRaises(PermissionError):
                maint_helper.cmd_update_apply()

        with mock.patch.object(maint_helper.common, "require_root"), \
             mock.patch.object(maint_helper.common, "read_json_stdin", return_value={"tag": "panel-v1.0.0", "confirm": True}), \
             mock.patch.object(maint_helper.common, "is_lock_held", return_value=False):
            with self.assertRaises((ValueError, RuntimeError)):
                maint_helper.cmd_update_apply()


if __name__ == "__main__":
    unittest.main()
