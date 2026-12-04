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

    def test_update_apply_rejects_bad_signature_and_traversal(self):
        import io
        import json
        import tarfile
        import tempfile

        with mock.patch.object(maint_helper.common, "require_root", side_effect=PermissionError("Root required")):
            with self.assertRaises(PermissionError):
                maint_helper.cmd_update_apply()

        with tempfile.TemporaryDirectory() as td:
            root = Path(td)
            upd_dir = root / "updates"
            upd_dir.mkdir()
            pub = root / "pub.pem"
            pub.write_text("KEY", encoding="utf-8")
            arc = upd_dir / "tx3-cockpit-extensions-v2.tar.gz"
            sig = upd_dir / "tx3-cockpit-extensions-v2.tar.gz.sig"
            with tarfile.open(arc, "w:gz") as tf:
                info = tarfile.TarInfo("../evil.txt")
                info.size = 3
                tf.addfile(info, io.BytesIO(b"bad"))
            sig.write_bytes(b"sig")

            with mock.patch.object(maint_helper, "UPDATES_DIR", upd_dir), \
                 mock.patch.object(maint_helper, "RELEASE_PUBKEY", pub), \
                 mock.patch.object(maint_helper.common, "require_root"), \
                 mock.patch.object(maint_helper.common, "read_json_stdin", return_value={"archive": arc.name, "confirm": True}), \
                 mock.patch.object(maint_helper.common, "is_lock_held", return_value=False), \
                 mock.patch.object(maint_helper.common, "run_cmd", return_value=mock.Mock(returncode=1, stderr="bad sig")):
                with self.assertRaises(PermissionError):
                    maint_helper.cmd_update_apply()

            with self.assertRaises(ValueError):
                maint_helper._safe_unpack_extension_archive(arc, root / "out")


if __name__ == "__main__":
    unittest.main()
