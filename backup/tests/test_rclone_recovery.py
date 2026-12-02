import hashlib
import importlib.util
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

spec = importlib.util.spec_from_file_location(
    "rclone_recovery", Path(__file__).resolve().parents[1] / "rclone-recovery.py"
)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)


class RcloneRecoveryTest(unittest.TestCase):
    def test_rotation_and_failed_upload_preserve_good_versions(self):
        with tempfile.TemporaryDirectory() as directory:
            work = Path(directory)
            conf = work / "rclone.conf"
            objects = {}
            writes = []
            reject_upload = False

            def rclone(config, operation, *args):
                name = args[-1].partition(":")[2]
                if operation == "lsjson":
                    return json.dumps([
                        {"Name": name, "Path": name, "IsDir": False, "ID": "file1234567"}
                        for name in objects
                    ]).encode()
                if operation == "cat":
                    return objects[name]
                if operation == "copyto":
                    if reject_upload:
                        raise ValueError("synthetic upload failure")
                    objects[name] = Path(args[-2]).read_bytes()
                    writes.append(name)
                if operation == "deletefile":
                    del objects[name]

            with patch.object(sync, "private_folder", return_value=("folder1234567", "token")), \
                    patch.object(sync, "check_permissions"), patch.object(sync, "run_rclone", side_effect=rclone):
                for content in (b"first", b"second"):
                    conf.write_bytes(content)
                    self.assertEqual(sync.synchronize(conf, work), "verified")
                current = dict(objects)
                self.assertEqual(len(current), 3)
                self.assertEqual(sync.synchronize(conf, work), "verified")
                self.assertEqual(len(writes), 4)
                conf.write_bytes(b"third")
                reject_upload = True
                with self.assertRaises(ValueError):
                    sync.synchronize(conf, work)
                self.assertEqual(objects, current)
                reject_upload = False
                sync.synchronize(conf, work)
                index = json.loads(objects[sync.INDEX])
                self.assertEqual(objects[index["current"]], b"third")
                self.assertEqual(objects[index["previous"]], b"second")
                self.assertNotIn("rclone-" + hashlib.sha256(b"first").hexdigest() + ".conf", objects)

    def test_additional_permissions_stop_before_rclone_transfer(self):
        with patch.object(sync, "private_folder", return_value=("folder1234567", "token")), \
                patch.object(sync, "check_permissions", side_effect=ValueError("shared")), \
                patch.object(sync, "run_rclone") as rclone:
            with self.assertRaises(ValueError):
                sync.synchronize(Path("config"), Path("."))
        rclone.assert_not_called()
