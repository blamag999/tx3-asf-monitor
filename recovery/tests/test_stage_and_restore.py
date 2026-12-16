import hashlib
import importlib.util
import io
import json
from pathlib import Path
import stat
import sys
import tarfile
import tempfile
from types import SimpleNamespace
import unittest
from unittest.mock import patch
import zipfile

RECOVERY_DIR = Path(__file__).resolve().parents[1]
REGISTRY_PATH = RECOVERY_DIR.parent / "backup" / "registry.json"

sys.path.insert(0, str(RECOVERY_DIR))
import stage  # noqa: E402

_restore_spec = importlib.util.spec_from_file_location("restore_data", RECOVERY_DIR / "restore-data.py")
restore_data = importlib.util.module_from_spec(_restore_spec)
_restore_spec.loader.exec_module(restore_data)


def _minimal_required_files():
    registry = json.loads(REGISTRY_PATH.read_text(encoding="utf-8"))
    files = {}
    for service in registry["services"].values():
        for req in service["required"]:
            if req.endswith((".yaml", ".service", ".timer")) or "tx3-adguard-firewall" in req and "sbin" in req:
                files[req] = f"content of {req}\n".encode("utf-8")
            else:
                files[f"{req}/sample.txt"] = f"content of {req}\n".encode("utf-8")
    return registry, files


class StageAndRestoreTest(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory(prefix="tx3-recovery-test-")
        self.addCleanup(self._tmp.cleanup)
        self.root = Path(self._tmp.name)

    def _build_zip(self, filename, extra_files=None, corrupt_inventory=False, special_entry=None):
        registry, files = _minimal_required_files()
        if extra_files:
            files.update(extra_files)
        archive_path = self.root / filename
        inv_lines = []
        with zipfile.ZipFile(archive_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
            for rel, data in sorted(files.items()):
                fi = zipfile.ZipInfo(rel)
                fi.external_attr = (stat.S_IFREG | 0o644) << 16
                zf.writestr(fi, data)
                inv_lines.append(f"{hashlib.sha256(data).hexdigest()}  {rel}\n")

            if special_entry is not None:
                arcname, mode, payload = special_entry
                si = zipfile.ZipInfo(arcname)
                si.external_attr = mode << 16
                zf.writestr(si, payload)

            manifest = {
                "schema": 1,
                "archive": filename,
                "created_at": "2026-12-03T00:00:00+00:00",
                "paths": sorted({p.split("/")[0] if "/" not in p else p for p in registry["services"]["asf"]["required"]}),
                "units": {},
            }
            tx3_dir = zipfile.ZipInfo(".tx3/")
            tx3_dir.external_attr = (0o700 << 16) | 0x10
            zf.writestr(tx3_dir, b"")
            zf.writestr(".tx3/manifest.json", json.dumps(manifest).encode("utf-8"))
            zf.writestr(".tx3/registry.json", json.dumps(registry).encode("utf-8"))
            inv_text = "".join(inv_lines)
            if corrupt_inventory:
                inv_text = ("0" * 64) + "  opt/AdGuardHome/AdGuardHome.yaml\n"
            zf.writestr(".tx3/inventory.sha256", inv_text.encode("utf-8"))

        digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        return archive_path, digest

    def _build_tar_gz(self, filename):
        registry, files = _minimal_required_files()
        archive_path = self.root / filename
        with tarfile.open(archive_path, "w:gz") as tf:
            for rel, data in sorted(files.items()):
                ti = tarfile.TarInfo(rel)
                ti.size = len(data)
                ti.mode = 0o644
                tf.addfile(ti, io.BytesIO(data))
            tx3 = tarfile.TarInfo(".tx3")
            tx3.type = tarfile.DIRTYPE
            tx3.mode = 0o700
            tf.addfile(tx3)
            manifest_bytes = json.dumps({
                "schema": 1,
                "archive": filename,
                "created_at": "2026-12-02T03:00:00+00:00",
                "paths": list(registry["services"]["asf"]["required"]),
                "units": {},
            }).encode("utf-8")
            m_info = tarfile.TarInfo(".tx3/manifest.json")
            m_info.size = len(manifest_bytes)
            tf.addfile(m_info, io.BytesIO(manifest_bytes))
            reg_bytes = json.dumps(registry).encode("utf-8")
            r_info = tarfile.TarInfo(".tx3/registry.json")
            r_info.size = len(reg_bytes)
            tf.addfile(r_info, io.BytesIO(reg_bytes))
        digest = hashlib.sha256(archive_path.read_bytes()).hexdigest()
        return archive_path, digest

    def test_stage_valid_zip_and_restore_standalone(self):
        zip_path, digest = self._build_zip(
            "tx3-2026-12-03_000000.zip",
            extra_files={
                "var/lib/vnstat/vnstat.db": b"sqlite-bytes",
                "opt/tx3-home-server/server.py": b"print('ok')\n",
                "etc/tx3-panel-adguard/adguard.json": b"{}\n",
                "etc/hostname": b"tx3\n",
            },
        )
        staged = self.root / "staged-zip"
        stage.stage(zip_path, digest, staged)
        self.assertTrue((staged / "var/lib/vnstat/vnstat.db").is_file())
        self.assertTrue((staged / ".tx3/inventory.sha256").is_file())

        target_root = self.root / "target-root"
        target_root.mkdir()
        restore_data.apply_data(staged, "asf", "asf", root=target_root)
        self.assertEqual((target_root / "var/lib/vnstat/vnstat.db").read_bytes(), b"sqlite-bytes")
        self.assertEqual((target_root / "etc/hostname").read_bytes(), b"tx3\n")
        self.assertFalse((target_root / "opt/tx3-home-server/server.py").exists())

    def test_stage_valid_legacy_targz(self):
        tar_path, digest = self._build_tar_gz("tx3-2026-12-02_030000.tar.gz")
        staged = self.root / "staged-tar"
        stage.stage(tar_path, digest, staged)
        self.assertTrue((staged / "opt/AdGuardHome/AdGuardHome.yaml").is_file())

    def test_stage_rejects_zip_symlink_traversal_special_and_outside_registry(self):
        p, d = self._build_zip(
            "sym.zip",
            special_entry=("opt/asf/config/link", stat.S_IFLNK | 0o777, b"/etc/shadow"),
        )
        with self.assertRaisesRegex(ValueError, "Symlink"):
            stage.stage(p, d, None)

        p2, d2 = self._build_zip(
            "fifo.zip",
            special_entry=("opt/asf/config/pipe", stat.S_IFIFO | 0o600, b""),
        )
        with self.assertRaisesRegex(ValueError, "Special file"):
            stage.stage(p2, d2, None)

        p3, d3 = self._build_zip(
            "trav.zip",
            special_entry=("opt/asf/config/../../evil", stat.S_IFREG | 0o644, b"x"),
        )
        with self.assertRaisesRegex(ValueError, "Invalid archive path"):
            stage.stage(p3, d3, None)

        p4, d4 = self._build_zip(
            "secret.zip",
            extra_files={"etc/tx3-panel/panel-password": b"secret"},
        )
        with self.assertRaisesRegex(ValueError, "outside the registry"):
            stage.stage(p4, d4, None)

        p5, d5 = self._build_zip("badinv.zip", corrupt_inventory=True)
        with self.assertRaisesRegex(ValueError, "Inventory SHA-256 mismatch"):
            stage.stage(p5, d5, None)

    def test_apply_monitor_config_handles_valid_and_failing_ip_route(self):
        staged = self.root / "staged-monitor"
        cfg_file = staged / "etc/tx3-asf-monitor/config.json"
        cfg_file.parent.mkdir(parents=True)
        cfg_file.write_text(json.dumps({"device": "tx3", "interface": "eth0"}), encoding="utf-8")

        captured = {}

        def fake_put(source, target, mode, uid=0, gid=0, root=Path("/")):
            captured["target"] = target
            captured["data"] = json.loads(Path(source).read_text(encoding="utf-8"))

        with patch.object(restore_data, "ensure_directory"), \
                patch.object(Path, "chmod"), \
                patch.object(restore_data, "put", side_effect=fake_put):
            with patch.object(
                restore_data.subprocess,
                "run",
                return_value=SimpleNamespace(returncode=0, stdout='[{"dev":"end0"}]'),
            ):
                restore_data.apply_data(staged, "asf", "asf", root=Path("/"))
            self.assertEqual(captured["data"]["interface"], "end0")

            for bad_result in (
                SimpleNamespace(returncode=1, stdout=""),
                SimpleNamespace(returncode=0, stdout="not-json"),
                SimpleNamespace(returncode=0, stdout='[{"dev":"bad;if"}]'),
            ):
                with patch.object(restore_data.subprocess, "run", return_value=bad_result):
                    restore_data.apply_data(staged, "asf", "asf", root=Path("/"))
                self.assertEqual(captured["data"]["interface"], "eth0")


if __name__ == "__main__":
    unittest.main()
