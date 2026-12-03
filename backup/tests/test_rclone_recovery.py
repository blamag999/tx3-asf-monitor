import importlib.util
import json
from pathlib import Path
import sys
import tempfile
import unittest
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
spec = importlib.util.spec_from_file_location(
    "rclone_recovery", Path(__file__).resolve().parents[1] / "rclone-recovery.py"
)
sync = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sync)

FIRST = b"first-synthetic-credential-value"
SECOND = b"second-synthetic-credential-value"


class RcloneRecoveryTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.work = Path(temp.name)
        self.conf = self.work / "rclone.conf"
        self.conf.write_bytes(b"synthetic rclone config")
        self.conf.chmod(0o600)
        self.registry = self.work / "passwords.json"
        self.objects = {}
        self.reject_upload = False
        for name, options in (
            ("private_folder", {"return_value": ("folder1234567", "token")}),
            ("check_permissions", {}),
            ("run_rclone", {"side_effect": self.rclone}),
        ):
            self.enterContext(patch.object(sync, name, **options))

    def rclone(self, config, operation, *args):
        name = args[-1].partition(":")[2]
        if operation == "lsjson":
            return json.dumps([
                {"Name": name, "Path": name, "IsDir": False, "ID": "file1234567"}
                for name in self.objects
            ]).encode()
        if operation == "cat":
            return self.objects[name]
        if operation == "copyto":
            if self.reject_upload:
                raise ValueError("synthetic upload failure")
            self.objects[name] = Path(args[-2]).read_bytes()
            return b""
        raise AssertionError(f"Unexpected recovery operation: {operation}")

    def rotate(self, password):
        with patch.object(sync, "prompt_password", side_effect=[password, password]):
            return sync.publish_bundle(self.conf, self.registry, rotate=True)

    def test_rotation_failure_reconciles_and_history_is_recoverable(self):
        first = self.rotate(FIRST)
        saved = self.registry.read_bytes()
        original = sync.decode_registry(saved)["active"]
        self.reject_upload = True
        with self.assertRaises(ValueError):
            self.rotate(SECOND)
        self.assertEqual(self.registry.read_bytes(), saved)
        self.assertEqual(set(self.objects), {first})
        self.reject_upload = False
        second = sync.publish_bundle(self.conf, self.registry)
        recovered, config = sync.unpack_bundle(self.objects[second], SECOND)
        self.assertEqual(config, self.conf.read_bytes())
        self.assertEqual(recovered, self.registry.read_bytes())
        self.assertEqual(sync.decode_registry(recovered)["passwords"][original], FIRST.decode())
        self.assertEqual(set(self.objects), {first, second})
        self.assertEqual(sync.publish_bundle(self.conf, self.registry), second)
        self.assertEqual(len(self.objects), 2)
        pinned = sync.publish_bundle(self.conf, self.registry, pin=original)
        recovered, _ = sync.unpack_bundle(self.objects[pinned], SECOND)
        self.assertEqual(sync.decode_registry(recovered)["pins"], [original])
        self.assertEqual(len(self.objects), 3)

    def test_interruption_after_remote_pointer_before_activation(self):
        first = self.rotate(FIRST)
        saved = self.registry.read_bytes()
        atomic = sync.atomic_private

        def interrupt(path, content):
            if path == self.registry:
                raise OSError("synthetic failure before activation")
            atomic(path, content)

        with patch.object(sync, "atomic_private", side_effect=interrupt), self.assertRaises(OSError):
            self.rotate(SECOND)
        self.assertEqual(self.registry.read_bytes(), saved)
        self.assertEqual(len(self.objects), 2)
        second = sync.publish_bundle(self.conf, self.registry)
        self.assertNotEqual(second, first)
        self.assertEqual(len(self.objects), 2)
        self.assertEqual(sync.unpack_bundle(self.objects[second], SECOND)[0], self.registry.read_bytes())

    def test_additional_permissions_stop_before_rclone_transfer(self):
        sync.check_permissions.side_effect = ValueError("shared")
        with self.assertRaises(ValueError):
            self.rotate(FIRST)
        sync.run_rclone.assert_not_called()

    def test_independent_download_audit_preserves_registry_and_remote(self):
        name = self.rotate(FIRST)
        bundle = self.work / name
        bundle.write_bytes(self.objects[name])
        bundle.chmod(0o600)
        registry = self.registry.read_bytes()
        objects = self.objects.copy()
        sync.run_rclone.reset_mock()
        sync.check_permissions.reset_mock()
        with patch("aes_archive.prompt_password", return_value=FIRST):
            sync.audit_download(self.conf, bundle)
        self.assertEqual([call.args[1] for call in sync.run_rclone.call_args_list], ["lsjson", "cat"])
        self.assertEqual(sync.check_permissions.call_count, 2)
        self.assertEqual(self.registry.read_bytes(), registry)
        self.assertEqual(self.objects, objects)

        bundle.write_bytes(b"changed ciphertext")
        sync.run_rclone.reset_mock()
        with self.assertRaisesRegex(ValueError, "ciphertext mismatch"):
            sync.audit_download(self.conf, bundle)
        sync.run_rclone.assert_not_called()

        bundle.write_bytes(objects[name])
        sync.check_permissions.side_effect = [None, ValueError("shared object")]
        with self.assertRaisesRegex(ValueError, "shared object"):
            sync.audit_download(self.conf, bundle)
        self.assertEqual([call.args[1] for call in sync.run_rclone.call_args_list], ["lsjson"])
