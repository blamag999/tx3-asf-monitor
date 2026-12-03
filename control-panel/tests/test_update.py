import io
import json
import shutil
import subprocess
import sys
import tarfile
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import admin
import update


class UpdateTest(unittest.TestCase):
    def test_release_is_stable_and_requires_signature_asset(self):
        tag = "panel-v1.2.0"
        filename = "tx3-control-" + tag + ".tar.gz"
        data = {"tag_name": tag, "draft": False, "prerelease": False,
                "assets": [{"name": filename}]}
        with patch.object(update, "fetch", side_effect=lambda *args: json.dumps(data)):
            with self.assertRaises(ValueError):
                update.release()
            data["assets"].append({"name": filename + ".sig"})
            self.assertEqual(update.release(tag), (tag, filename))
            data["prerelease"] = True
            with self.assertRaises(ValueError):
                update.release()

    def test_prefers_signed_patch_only_for_exact_suite_version(self):
        base = "panel-v1.4.8"
        tag = "panel-v1.4.9"
        full = f"tx3-control-{tag}.tar.gz"
        patch_name = f"tx3-patch-{base}-to-{tag}.tar.gz"
        data = {"tag_name": tag, "assets": [
            {"name": name} for name in (full, full + ".sig", patch_name, patch_name + ".sig")
        ]}
        with patch.object(update, "fetch", side_effect=lambda *_: json.dumps(data)):
            self.assertEqual(update.release(tag, patch_from=base), (tag, patch_name))
            self.assertEqual(update.release(tag, patch_from="panel-v1.4.7"), (tag, full))
            data["assets"].pop()
            self.assertEqual(update.release(tag, patch_from=base), (tag, full))

    def test_signed_patch_with_wrong_base_cannot_start_installer(self):
        base, tag = "panel-v1.4.8", "panel-v1.4.9"
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory)
            (app / "VERSION").write_text(tag + "\n")
            (app / "PATCH-BASE").write_text("panel-v1.4.7\n")
            with patch.object(update.os, "geteuid", return_value=0), \
                    patch.object(update, "key_ready", return_value=True), \
                    patch.object(update, "installed", return_value=base), \
                    patch.object(update, "patch_base", return_value=base), \
                    patch.object(update, "release", return_value=(tag, f"tx3-patch-{base}-to-{tag}.tar.gz")), \
                    patch.object(update, "fetch", return_value=b"fixture"), \
                    patch.object(update, "unpack", return_value=app), \
                    patch.object(update, "write_status"), \
                    patch.object(update.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "does not match"):
                    update.apply(tag)
                self.assertEqual(run.call_count, 1)

    def test_bridge_discovers_suite_without_changing_github_latest(self):
        def release(tag=None):
            return (tag or update.BRIDGE, "package")
        with patch.object(update, "release", side_effect=release) as releases, \
                patch.object(update, "installed", return_value=update.BRIDGE):
            info = update.update_info()
        self.assertEqual(info["latest"], update.SUITE)
        self.assertTrue(info["available"])
        self.assertEqual(releases.call_count, 2)

    def test_installed_version_is_available_without_contacting_github(self):
        with patch.object(update, "installed", return_value="panel-v1.4.7"), \
                patch.object(update, "rollback_version", return_value="panel-v1.4.6"), \
                patch.object(update, "release") as github:
            info = update.update_info(check_github=False)
        self.assertEqual(info["installed"], "panel-v1.4.7")
        self.assertEqual(info["rollback"], "panel-v1.4.6")
        self.assertIsNone(info["check"])
        github.assert_not_called()

    def test_stable_older_than_installed_and_github_error_are_distinct(self):
        with patch.object(update, "installed", return_value="panel-v1.4.7"):
            with patch.object(update, "release", return_value=("panel-v1.4.5", "asset")):
                info = update.update_info()
            self.assertEqual(info["check"], "ok")
            self.assertEqual(info["latest"], "panel-v1.4.5")
            self.assertFalse(info["available"])
            for error, expected in ((OSError("offline"), "failed"), (ValueError("no asset"), "unavailable")):
                with patch.object(update, "release", side_effect=error):
                    info = update.update_info()
                self.assertEqual(info["check"], expected)
                self.assertIsNone(info["latest"])

    def test_suite_cannot_bypass_bridge(self):
        with patch.object(update.os, "geteuid", return_value=0), \
                patch.object(update, "key_ready", return_value=True), \
                patch.object(update, "installed", return_value="panel-v1.1.5"), \
                patch.object(update, "fetch") as fetch:
            with self.assertRaisesRegex(ValueError, "bridge release"):
                update.apply(update.SUITE)
        fetch.assert_not_called()

    def test_suite_requires_suite_signature(self):
        filename = "tx3-suite-" + update.SUITE + ".tar.gz"
        data = {"tag_name": update.SUITE, "assets": [{"name": filename}, {"name": filename + ".sig"}]}
        with patch.object(update, "fetch", return_value=json.dumps(data)):
            self.assertEqual(update.release(update.SUITE), (update.SUITE, filename))

    def test_rejects_untrusted_hosts_and_bad_tags(self):
        for url in ("http://github.com/x", "https://github.com.attacker.invalid/x",
                    "https://owner@github.com/x"):
            with self.assertRaises(ValueError):
                update.check_url(url)
        for tag in ("../../tmp", "panel-v1.1.0;cmd", "panel-v1.02.3"):
            with self.assertRaises(ValueError):
                admin.validate({"action": "update-install", "args": {"tag": tag}, "confirm": True})

    def test_archive_traversal_and_symlinks_are_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            archive = root / "sample.tar.gz"
            for name, kind in (("control-panel/../etc/test", tarfile.REGTYPE),
                               ("control-panel/linked", tarfile.SYMTYPE)):
                with tarfile.open(archive, "w:gz") as bundle:
                    member = tarfile.TarInfo(name)
                    member.type = kind
                    member.linkname = "/etc"
                    bundle.addfile(member, io.BytesIO())
                with self.assertRaises(ValueError):
                    update.unpack(archive, root)
            self.assertFalse((root / "etc").exists())

    def test_rollback_only_targets_local_previous_installation(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            (root / "VERSION").write_text("panel-v1.4.6\n")
            with patch.object(update, "ROOT", root):
                self.assertIsNone(update.rollback_version())
                (root / "rollback-version").write_text("panel-v1.4.5\n")
                with patch.object(update.os, "geteuid", return_value=0), \
                        patch.object(update, "write_status") as status, \
                        patch.object(update.subprocess, "run") as run:
                    update.rollback()
                    self.assertEqual(run.call_args.args[0][-2:], [str(root / "install.sh"), "--rollback"])
                    self.assertEqual(status.call_args.args, ("panel-v1.4.5", "installed"))

        request = {"action": "update-rollback", "confirm": True}
        self.assertEqual(admin.validate(request)[0][-1], "--rollback")
        for payload in (request | {"confirm": False}, request | {"args": {"tag": "panel-v1.4.4"}}):
            with self.assertRaises(ValueError):
                admin.validate(payload)
        with patch.object(admin, "rollback_version", return_value=None):
            with self.assertRaises(ValueError):
                admin.execute(request)

    def test_no_install_without_root_owned_key(self):
        with patch.object(admin, "key_ready", return_value=False):
            with self.assertRaises(ValueError):
                admin.execute({"action": "update-install", "args": {"tag": "panel-v1.2.0"}, "confirm": True})

    def test_bad_signature_cannot_launch_install(self):
        with patch.object(update.os, "geteuid", return_value=0), \
                patch.object(update, "key_ready", return_value=True), \
                patch.object(update, "installed", return_value="panel-v1.1.0"), \
                patch.object(update, "release", return_value=("panel-v1.2.0", "fixture.tar.gz")), \
                patch.object(update, "fetch", return_value=b"synthetic"), \
                patch.object(update, "write_status") as status, \
                patch.object(update, "unpack") as unpack, \
                patch.object(update.subprocess, "run", side_effect=update.subprocess.CalledProcessError(1, "openssl")) as run:
            with self.assertRaises(update.subprocess.CalledProcessError):
                update.apply("panel-v1.2.0")
            unpack.assert_not_called()
            self.assertEqual(run.call_count, 1)
            status.assert_called_with("panel-v1.2.0", "failed")

    def test_new_update_cannot_install_panel_without_matching_suite(self):
        tag = update.UNIFIED
        with tempfile.TemporaryDirectory() as directory:
            app = Path(directory)
            (app / "install.sh").touch()
            (app / "VERSION").write_text(tag + "\n")
            with patch.object(update.os, "geteuid", return_value=0), \
                    patch.object(update, "key_ready", return_value=True), \
                    patch.object(update, "installed", return_value="panel-v1.4.7"), \
                    patch.object(update, "release", return_value=(tag, "candidate.tar.gz")), \
                    patch.object(update, "fetch", return_value=b"fixture"), \
                    patch.object(update, "unpack", return_value=app), \
                    patch.object(update, "write_status"), \
                    patch.object(update.subprocess, "run") as run:
                with self.assertRaisesRegex(ValueError, "matching TX3 suite"):
                    update.apply(tag)
                self.assertEqual(run.call_count, 1)

    @unittest.skipUnless(shutil.which("openssl"), "OpenSSL is required to verify a signed release")
    def test_real_signature_and_signed_version(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            private = root / "private.pem"
            public = root / "public.pem"
            archive = root / "signed.tar.gz"
            signature = root / "signed.tar.gz.sig"
            command = ["/usr/bin/openssl"]
            subprocess.run(command + ["genpkey", "-algorithm", "RSA", "-out", str(private)],
                           check=True, capture_output=True)
            subprocess.run(command + ["pkey", "-in", str(private), "-pubout", "-out", str(public)],
                           check=True, capture_output=True)
            with tarfile.open(archive, "w:gz") as bundle:
                for name, data in (("VERSION", b"panel-v1.2.0\n"), ("install.sh", b"exit 0\n")):
                    item = tarfile.TarInfo("control-panel/" + name)
                    item.size = len(data)
                    bundle.addfile(item, io.BytesIO(data))
            subprocess.run(command + ["dgst", "-sha256", "-sign", str(private), "-out", str(signature), str(archive)],
                           check=True, capture_output=True)
            actual_run = subprocess.run
            installers = []

            def run(argv, **kwargs):
                if argv[0] == "/usr/bin/openssl":
                    return actual_run(argv, capture_output=True, **kwargs)
                installers.append(Path(argv[-1]).read_text())

            with patch.object(update.os, "geteuid", return_value=0), \
                    patch.object(update, "key_ready", return_value=True), \
                    patch.object(update, "KEY", public), \
                    patch.object(update, "installed", return_value="panel-v1.1.0"), \
                    patch.object(update, "release", return_value=("panel-v1.2.0", "signed.tar.gz")), \
                    patch.object(update, "fetch", side_effect=[archive.read_bytes(), signature.read_bytes()]), \
                    patch.object(update, "write_status") as status, \
                    patch.object(update.subprocess, "run", side_effect=run):
                update.apply("panel-v1.2.0")
            self.assertEqual(installers, ["exit 0\n"])
            status.assert_called_with("panel-v1.2.0", "installed")
