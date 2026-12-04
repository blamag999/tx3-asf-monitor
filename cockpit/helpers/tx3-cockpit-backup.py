#!/usr/bin/env python3
"""Narrow Cockpit 337 helper for TX3 Backup, Baseline Protection, Restore & Rclone."""
from __future__ import annotations

import hashlib
import importlib.util
import json
import os
import re
import sys
from pathlib import Path
from typing import Any

HELPER_DIR = Path(__file__).resolve().parent
_common_spec = importlib.util.spec_from_file_location(
    "tx3_cockpit_common", HELPER_DIR / "tx3-cockpit-common.py"
)
common = importlib.util.module_from_spec(_common_spec)  # type: ignore[arg-type]
_common_spec.loader.exec_module(common)  # type: ignore[union-attr]

PANEL_DIR = Path(os.environ.get("TX3_PANEL_DIR", "/opt/tx3-panel"))
if not PANEL_DIR.is_dir():
    PANEL_DIR = HELPER_DIR.parent.parent / "control-panel"

RECOVERY_DIR = Path(os.environ.get("TX3_RECOVERY_DIR", "/opt/tx3-recovery"))
if not RECOVERY_DIR.is_dir():
    RECOVERY_DIR = HELPER_DIR.parent.parent / "recovery"

BACKUP_DIR = Path(os.environ.get("TX3_BACKUP_DIR", "/var/backups/tx3"))
BACKUP_SCRIPT = Path(os.environ.get("TX3_BACKUP_SCRIPT", "/opt/tx3-backup/backup.sh"))
BACKUP_LIB_DIR = Path(os.environ.get("TX3_BACKUP_LIB_DIR", "/opt/tx3-backup"))
if not BACKUP_LIB_DIR.is_dir():
    BACKUP_LIB_DIR = HELPER_DIR.parent.parent / "backup"
AES_PYTHON = Path(os.environ.get("TX3_BACKUP_PYTHON", "/opt/tx3-backup-aes/pyzipper-0.4.0-pycryptodomex-3.24.2/bin/python"))
AES_SCRIPT = Path(os.environ.get("TX3_AES_SCRIPT", "/opt/tx3-backup/aes_archive.py"))
KEYS_PATH = Path(os.environ.get("TX3_PASSWORD_REGISTRY", "/etc/tx3-backup/passwords.json"))
ENCRYPTION_CFG = Path(os.environ.get("TX3_ENCRYPTION_CONFIG", "/etc/tx3-backup/encryption.json"))
RECOVERY_META = Path(os.environ.get("TX3_RECOVERY_META", "/etc/tx3-backup/recovery-key.meta.json"))
BASELINE_ENV = Path(os.environ.get("TX3_BASELINE_ENV", "/etc/tx3-backup/baseline.env"))
RESTORE_STAGE_DIR = Path(os.environ.get("TX3_RESTORE_STAGE_DIR", "/var/lib/tx3-cockpit/restore-stage"))
BACKUP_LOCK = common.LOCK_DIR / "tx3-backup.lock"
RCLONE_CONF = Path(os.environ.get("TX3_RCLONE_CONF", "/etc/tx3-backup/rclone.conf"))
ARCHIVE_RE = re.compile(r"^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(?:zip|tar\.gz)$")
SHA256_RE = re.compile(r"^[0-9a-f]{64}$")


def _sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as fp:
        for chunk in iter(lambda: fp.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _read_baseline() -> dict[str, Any]:
    name = os.environ.get("TX3_BASELINE", "")
    sha = os.environ.get("TX3_BASELINE_SHA256", "")
    if not name and BASELINE_ENV.is_file() and not BASELINE_ENV.is_symlink():
        try:
            for line in BASELINE_ENV.read_text(encoding="utf-8").splitlines():
                if line.startswith("TX3_BASELINE="):
                    name = line.split("=", 1)[1].strip()
                elif line.startswith("TX3_BASELINE_SHA256="):
                    sha = line.split("=", 1)[1].strip()
        except OSError:
            pass
    if name and not ARCHIVE_RE.fullmatch(name):
        name = ""
    if sha and not SHA256_RE.fullmatch(sha):
        sha = ""
    return {"name": name or None, "sha256": sha or None}


def _is_baseline(name: str, baseline: dict[str, Any], local_path: Path | None = None) -> bool:
    if baseline.get("name") and name == baseline["name"]:
        return True
    if baseline.get("sha256") and local_path and local_path.is_file():
        try:
            if _sha256_file(local_path) == baseline["sha256"]:
                return True
        except OSError:
            pass
    return False


def _detect_drive_remote() -> str | None:
    if not RCLONE_CONF.is_file():
        return None
    res = common.run_cmd(["/usr/bin/rclone", "--config", str(RCLONE_CONF), "config", "dump"], timeout=5.0)
    if res.returncode != 0:
        return None
    try:
        cfg = json.loads(res.stdout or "{}")
    except ValueError:
        return None
    if "backupdrive" in cfg and isinstance(cfg["backupdrive"], dict) and cfg["backupdrive"].get("type") == "drive":
        return "backupdrive"
    for name, item in cfg.items():
        if name != "tx3recovery" and isinstance(item, dict) and item.get("type") == "drive":
            return name
    return None


def _list_cloud_archives(drive_remote: str | None) -> tuple[dict[str, dict[str, Any]], str]:
    cloud: dict[str, dict[str, Any]] = {}
    if drive_remote:
        res = common.run_cmd(
            ["/usr/bin/rclone", "--config", str(RCLONE_CONF), "lsjson", f"{drive_remote}:"],
            timeout=15.0,
        )
        if res.returncode == 0:
            try:
                for item in json.loads(res.stdout or "[]"):
                    name = item.get("Name", "")
                    if ARCHIVE_RE.fullmatch(name) and not item.get("IsDir"):
                        cloud[name] = {"size": item.get("Size"), "mtime": item.get("ModTime")}
                return cloud, "live"
            except ValueError:
                pass
    status_file = BACKUP_DIR / "status.json"
    if status_file.is_file():
        try:
            data = json.loads(status_file.read_text(encoding="utf-8"))
            for name in data.get("cloud", []) or []:
                if isinstance(name, str) and ARCHIVE_RE.fullmatch(name):
                    cloud[name] = {"size": None, "mtime": None}
            return cloud, "cached"
        except (OSError, ValueError):
            pass
    return cloud, "unavailable"


def _list_archives(baseline: dict[str, Any], drive_remote: str | None) -> tuple[list[dict[str, Any]], str]:
    by_name: dict[str, dict[str, Any]] = {}
    if BACKUP_DIR.is_dir():
        for p in sorted(BACKUP_DIR.iterdir(), reverse=True):
            if not ARCHIVE_RE.fullmatch(p.name) or not p.is_file() or p.is_symlink():
                continue
            st = p.stat()
            by_name[p.name] = {
                "name": p.name,
                "local": True,
                "cloud": False,
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "baseline": _is_baseline(p.name, baseline, p),
            }
    cloud_map, cloud_status = _list_cloud_archives(drive_remote)
    for name, meta in cloud_map.items():
        if name in by_name:
            by_name[name]["cloud"] = True
        else:
            by_name[name] = {
                "name": name,
                "local": False,
                "cloud": True,
                "size": meta.get("size"),
                "mtime": None,
                "baseline": _is_baseline(name, baseline, None),
            }
    items = sorted(by_name.values(), key=lambda x: x["name"], reverse=True)
    return items, cloud_status


def _rclone_remotes() -> list[dict[str, Any]]:
    if not RCLONE_CONF.is_file():
        return []
    try:
        res = common.run_cmd(["/usr/bin/rclone", "--config", str(RCLONE_CONF), "config", "dump"], timeout=5.0)
        if res.returncode != 0:
            return []
        cfg = json.loads(res.stdout or "{}")
        remotes = []
        for name, item in sorted(cfg.items()):
            if not isinstance(item, dict):
                continue
            remotes.append(
                {
                    "name": name,
                    "type": item.get("type", "unknown"),
                    "root_folder_id": item.get("root_folder_id") or None,
                }
            )
        return remotes
    except Exception:
        return []


def cmd_status() -> None:
    baseline = _read_baseline()
    drive_remote = _detect_drive_remote()
    archives, cloud_status = _list_archives(baseline, drive_remote)
    timer_res = common.run_cmd(
        ["/usr/bin/systemctl", "show", "tx3-backup.timer", "-p", "ActiveState", "-p", "NextElapseUSecRealtime"],
        timeout=2.0,
    )
    timer_info = dict(line.split("=", 1) for line in timer_res.stdout.splitlines() if "=" in line)
    if str(BACKUP_LIB_DIR) not in sys.path:
        sys.path.insert(0, str(BACKUP_LIB_DIR))
    import password_lifecycle  # type: ignore
    import recovery_envelope  # type: ignore

    lifecycle = password_lifecycle.lifecycle_status(
        config_path=ENCRYPTION_CFG,
        registry_path=KEYS_PATH,
        backup_dir=BACKUP_DIR,
        baseline_name=baseline.get("name"),
        cloud_generations={},
        cloud_inventory_complete=(cloud_status == "live"),
        job_running=common.is_lock_held(BACKUP_LOCK),
    )
    rec_status = recovery_envelope.envelope_status(RECOVERY_META)
    common.emit_json(
        {
            "ok": True,
            "collected_at": common.now_iso(),
            "baseline": baseline,
            "archives": archives,
            "local_count": sum(1 for a in archives if a.get("local")),
            "cloud_count": sum(1 for a in archives if a.get("cloud")),
            "cloud_remote": drive_remote,
            "cloud_status": cloud_status,
            "encryption": lifecycle,
            "recovery_key": rec_status,
            "timer": {
                "active": timer_info.get("ActiveState", "unknown"),
                "next": timer_info.get("NextElapseUSecRealtime") or None,
            },
            "remotes": _rclone_remotes(),
            "job": common.read_job_status("backup"),
            "check_job": common.read_job_status("backup-check"),
            "restore_job": common.read_job_status("restore"),
        }
    )


def _run_check_job_wrapper() -> int:
    job_file = common.JOB_DIR / "backup-check.json"
    sync_res = common.run_cmd(["/bin/bash", str(BACKUP_SCRIPT), "sync"], timeout=1700.0)
    verify_res = common.run_cmd(["/bin/bash", str(BACKUP_SCRIPT), "verify"], timeout=1700.0)
    overall_ok = sync_res.returncode == 0 and verify_res.returncode == 0
    record = {
        "job_id": "backup-check",
        "unit": "tx3-cockpit-backup-check",
        "state": "succeeded" if overall_ok else "failed",
        "finished_at": common.now_iso(),
        "exit_code": 0 if overall_ok else 1,
        "sync": {
            "ok": sync_res.returncode == 0,
            "exit_code": sync_res.returncode,
            "output": common.redact_secrets((sync_res.stdout or sync_res.stderr or "")[-1500:]),
        },
        "verify": {
            "ok": verify_res.returncode == 0,
            "exit_code": verify_res.returncode,
            "output": common.redact_secrets((verify_res.stdout or verify_res.stderr or "")[-1500:]),
        },
    }
    common.atomic_write_json(job_file, record, mode=0o644)
    return 0 if overall_ok else 1


def cmd_run() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    mode = payload.get("mode")
    if payload.get("confirm") is not True or mode not in ("backup", "check"):
        raise ValueError("Expected {'mode': 'backup'|'check', 'confirm': true}")
    if common.is_lock_held(BACKUP_LOCK):
        raise RuntimeError("Backup lock is currently held by another job")
    if mode == "backup":
        rec = common.launch_systemd_job(
            "backup",
            ["/bin/bash", str(BACKUP_SCRIPT), "backup"],
            runtime_max_sec=1800,
            meta={"mode": "backup"},
        )
    else:
        rec = common.launch_systemd_job(
            "backup-check",
            ["/usr/bin/python3", "-B", str(Path(__file__).resolve()), "--run-check-job"],
            runtime_max_sec=1800,
            meta={"mode": "check"},
        )
    common.emit_json({"ok": True, "job": rec})


def cmd_baseline_set() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    if payload.get("confirm") is not True or not isinstance(name, str) or not ARCHIVE_RE.fullmatch(name):
        raise ValueError("Invalid archive name or missing confirmation")
    target = BACKUP_DIR / name
    if not target.is_file() or target.is_symlink():
        raise ValueError("Archive not found locally")
    sha = _sha256_file(target)
    BASELINE_ENV.parent.mkdir(parents=True, exist_ok=True)
    tmp = BASELINE_ENV.with_suffix(".tmp")
    tmp.write_text(f"TX3_BASELINE={name}\nTX3_BASELINE_SHA256={sha}\n", encoding="utf-8")
    if hasattr(os, "chmod"):
        os.chmod(tmp, 0o600)
    tmp.replace(BASELINE_ENV)
    if hasattr(os, "chmod"):
        os.chmod(BASELINE_ENV, 0o600)
    common.emit_json({"ok": True, "baseline": {"name": name, "sha256": sha}})


def cmd_baseline_clear() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    BASELINE_ENV.unlink(missing_ok=True)
    common.emit_json({"ok": True, "baseline": {"name": None, "sha256": None}})


def cmd_archive_delete() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    tier = payload.get("tier", "local")
    if payload.get("confirm") is not True or not isinstance(name, str) or not ARCHIVE_RE.fullmatch(name):
        raise ValueError("Invalid archive name or missing confirmation")
    if tier not in ("local", "cloud", "both"):
        raise ValueError("Invalid tier")
    fp = common.acquire_lock(BACKUP_LOCK)
    if fp is None:
        raise RuntimeError("Backup lock is busy")
    try:
        baseline = _read_baseline()
        target = BACKUP_DIR / name
        if _is_baseline(name, baseline, target if target.exists() else None):
            raise PermissionError("Cannot delete protected baseline archive")

        deleted_local = False
        deleted_cloud = False

        if tier in ("local", "both"):
            if target.is_file() and not target.is_symlink():
                target.unlink()
                deleted_local = True
            elif tier == "local":
                raise FileNotFoundError(f"Local archive not found: {name}")

        if tier in ("cloud", "both"):
            remote = _detect_drive_remote()
            if not remote:
                raise RuntimeError("No cloud drive remote configured")
            res = common.run_cmd(
                ["/usr/bin/rclone", "--config", str(RCLONE_CONF), "deletefile", f"{remote}:{name}"],
                timeout=30.0,
            )
            if res.returncode != 0:
                raise RuntimeError(common.redact_secrets(res.stderr.strip() or f"rclone deletefile failed for {name}"))
            deleted_cloud = True

        common.emit_json(
            {
                "ok": True,
                "deleted": name,
                "deleted_local": deleted_local,
                "deleted_cloud": deleted_cloud,
                "tier": tier,
            }
        )
    finally:
        common.release_lock(fp)


def _recovery_script(name: str) -> Path:
    nested = RECOVERY_DIR / "recovery" / name
    return nested if nested.is_file() else RECOVERY_DIR / name


def cmd_restore_stage() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    if payload.get("confirm") is not True or not isinstance(name, str) or not ARCHIVE_RE.fullmatch(name):
        raise ValueError("Invalid archive name or missing confirmation")
    target = BACKUP_DIR / name
    if not target.is_file() or target.is_symlink():
        raise FileNotFoundError("Archive must be present locally to stage restore")
    if name.endswith(".zip"):
        vres = common.run_cmd([str(AES_PYTHON), str(AES_SCRIPT), "verify", str(target), "--registry", str(KEYS_PATH)], timeout=60.0)
        if vres.returncode != 0:
            raise RuntimeError("Archive integrity verification failed")
    stage_target = RESTORE_STAGE_DIR / name
    stage_target.mkdir(parents=True, exist_ok=True)
    sres = common.run_cmd(
        ["/usr/bin/python3", "-B", str(_recovery_script("stage.py")), str(target), str(stage_target)],
        timeout=120.0,
    )
    if sres.returncode != 0:
        raise RuntimeError(common.redact_secrets(sres.stderr.strip() or "Restore staging failed"))
    common.emit_json({"ok": True, "archive": name, "verified": True, "staging_dir": str(stage_target)})


def cmd_restore_apply() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    if payload.get("confirm") is not True or not isinstance(name, str) or not ARCHIVE_RE.fullmatch(name):
        raise ValueError("Invalid archive name or missing confirmation")
    if common.is_lock_held(BACKUP_LOCK):
        raise RuntimeError("Backup lock is busy")
    stage_target = RESTORE_STAGE_DIR / name
    if not stage_target.is_dir():
        raise FileNotFoundError("Archive must be staged before applying restore")
    rec = common.launch_systemd_job(
        "restore",
        ["/usr/bin/python3", "-B", str(_recovery_script("restore-data.py")), str(stage_target)],
        runtime_max_sec=900,
        meta={"archive": name},
    )
    common.emit_json({"ok": True, "job": rec})


def cmd_schedule_set() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    cal = payload.get("on_calendar", "")
    if payload.get("confirm") is not True or not isinstance(cal, str) or not cal.strip():
        raise ValueError("Invalid OnCalendar expression")
    res = common.run_cmd(["/usr/bin/systemd-analyze", "calendar", cal.strip()], timeout=3.0)
    if res.returncode != 0:
        raise ValueError("Invalid systemd OnCalendar syntax")
    dropin = Path("/etc/systemd/system/tx3-backup.timer.d/99-tx3-schedule.conf")
    dropin.parent.mkdir(parents=True, exist_ok=True)
    dropin.write_text(f"[Timer]\nOnCalendar=\nOnCalendar={cal.strip()}\n", encoding="utf-8")
    common.run_cmd(["/usr/bin/systemctl", "daemon-reload"], timeout=5.0)
    common.emit_json({"ok": True, "on_calendar": cal.strip()})


def cmd_rclone_test() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
        raise ValueError("Invalid remote name")
    res = common.run_cmd(
        ["/usr/bin/rclone", "--config", str(RCLONE_CONF), "lsjson", f"{name}:", "--max-depth", "1"],
        timeout=20.0,
    )
    if res.returncode != 0:
        raise RuntimeError(common.redact_secrets(res.stderr.strip() or "rclone test failed"))
    common.emit_json({"ok": True, "name": name, "accessible": True})


def cmd_rclone_save() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import admin as panel_admin  # type: ignore

    args = {k: v for k, v in payload.items() if k != "confirm"}
    panel_admin.validate({"action": "rclone-save", "confirm": True, "args": args})
    panel_admin.rclone_save(args)
    common.emit_json({"ok": True, "remotes": _rclone_remotes()})


def cmd_rclone_delete() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    name = payload.get("name", "")
    if payload.get("confirm") is not True or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
        raise ValueError("Invalid remote name or missing confirmation")
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import admin as panel_admin  # type: ignore

    panel_admin.rclone_delete({"name": name})
    common.emit_json({"ok": True, "remotes": _rclone_remotes()})


def _backup_libs():
    if str(BACKUP_LIB_DIR) not in sys.path:
        sys.path.insert(0, str(BACKUP_LIB_DIR))
    import password_lifecycle  # type: ignore
    import recovery_envelope  # type: ignore
    return password_lifecycle, recovery_envelope


def cmd_encryption_enable() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    pl, _ = _backup_libs()
    res = pl.enable_encryption(ENCRYPTION_CFG, KEYS_PATH, password=payload.get("password"))
    common.emit_json({"ok": True, **res})


def cmd_encryption_disable() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    pl, _ = _backup_libs()
    res = pl.disable_encryption(ENCRYPTION_CFG)
    common.emit_json({"ok": True, **res})


def cmd_password_rotate() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True or not isinstance(payload.get("password"), str):
        raise ValueError("Expected {'password': str, 'confirm': true}")
    pl, _ = _backup_libs()
    res = pl.rotate_password(KEYS_PATH, payload["password"])
    common.emit_json({"ok": True, **res})


def cmd_password_delete() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    gen_id = payload.get("id", "")
    if payload.get("confirm") is not True or not isinstance(gen_id, str):
        raise ValueError("Expected {'id': str, 'confirm': true}")
    pl, _ = _backup_libs()
    baseline = _read_baseline()
    drive_remote = _detect_drive_remote()
    _, cloud_status = _list_archives(baseline, drive_remote)
    res = pl.delete_generation(
        KEYS_PATH,
        gen_id,
        config_path=ENCRYPTION_CFG,
        backup_dir=BACKUP_DIR,
        baseline_name=baseline.get("name"),
        cloud_generations={},
        cloud_inventory_complete=(cloud_status == "live"),
        job_running=common.is_lock_held(BACKUP_LOCK),
    )
    common.emit_json({"ok": True, **res})


def cmd_recovery_export() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    rp = payload.get("recovery_password", "")
    if payload.get("confirm") is not True or not isinstance(rp, str):
        raise ValueError("Expected {'recovery_password': str, 'confirm': true}")
    _, re_mod = _backup_libs()
    out = re_mod.export_envelope(KEYS_PATH, rp)
    common.emit_json(
        {
            "ok": True,
            "filename": out["filename"],
            "sha256": out["sha256"],
            "active_id": out["active_id"],
            "generation_count": out["generation_count"],
            "envelope": out["content_bytes"].decode("utf-8"),
        }
    )


def cmd_recovery_import() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    rp = payload.get("recovery_password", "")
    env_text = payload.get("envelope", "")
    if payload.get("confirm") is not True or not isinstance(rp, str) or not isinstance(env_text, str):
        raise ValueError("Expected {'envelope': str, 'recovery_password': str, 'confirm': true}")
    _, re_mod = _backup_libs()
    res = re_mod.import_envelope(env_text.encode("utf-8"), rp, KEYS_PATH)
    common.emit_json({"ok": True, **res})


def cmd_recovery_sync() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    rp = payload.get("recovery_password", "")
    if payload.get("confirm") is not True or not isinstance(rp, str):
        raise ValueError("Expected {'recovery_password': str, 'confirm': true}")
    remote = _detect_drive_remote()
    if not remote:
        raise RuntimeError("No cloud drive remote configured")
    _, re_mod = _backup_libs()
    res = re_mod.sync_envelope_cloud(RCLONE_CONF, remote, KEYS_PATH, rp, RECOVERY_META)
    common.emit_json({"ok": True, "synced": res})


def main() -> None:
    if len(sys.argv) == 2 and sys.argv[1] == "--run-check-job":
        raise SystemExit(_run_check_job_wrapper())
    if len(sys.argv) != 2:
        common.emit_error("usage", "Usage: tx3-cockpit-backup.py <subcommand>", exit_code=2)
    cmd = sys.argv[1]
    try:
        if cmd == "status":
            cmd_status()
        elif cmd == "run":
            cmd_run()
        elif cmd == "baseline-set":
            cmd_baseline_set()
        elif cmd == "baseline-clear":
            cmd_baseline_clear()
        elif cmd == "archive-delete":
            cmd_archive_delete()
        elif cmd == "restore-stage":
            cmd_restore_stage()
        elif cmd == "restore-apply":
            cmd_restore_apply()
        elif cmd == "schedule-set":
            cmd_schedule_set()
        elif cmd == "rclone-test":
            cmd_rclone_test()
        elif cmd == "rclone-save":
            cmd_rclone_save()
        elif cmd == "rclone-delete":
            cmd_rclone_delete()
        elif cmd == "encryption-enable":
            cmd_encryption_enable()
        elif cmd == "encryption-disable":
            cmd_encryption_disable()
        elif cmd == "password-rotate":
            cmd_password_rotate()
        elif cmd == "password-delete":
            cmd_password_delete()
        elif cmd == "recovery-export":
            cmd_recovery_export()
        elif cmd == "recovery-import":
            cmd_recovery_import()
        elif cmd == "recovery-sync":
            cmd_recovery_sync()
        else:
            common.emit_error("usage", f"Unknown subcommand: {cmd}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
