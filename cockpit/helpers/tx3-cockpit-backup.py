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

BACKUP_DIR = Path(os.environ.get("TX3_BACKUP_DIR", "/var/backups/tx3"))
BACKUP_SCRIPT = Path(os.environ.get("TX3_BACKUP_SCRIPT", "/opt/tx3-backup/backup.sh"))
BASELINE_ENV = Path(os.environ.get("TX3_BASELINE_ENV", "/etc/tx3-backup/baseline.env"))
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


def _list_local_archives(baseline: dict[str, Any]) -> list[dict[str, Any]]:
    if not BACKUP_DIR.is_dir():
        return []
    items = []
    for p in sorted(BACKUP_DIR.iterdir(), reverse=True):
        if not ARCHIVE_RE.fullmatch(p.name) or not p.is_file() or p.is_symlink():
            continue
        st = p.stat()
        items.append(
            {
                "name": p.name,
                "local": True,
                "cloud": False,
                "size": st.st_size,
                "mtime": int(st.st_mtime),
                "baseline": _is_baseline(p.name, baseline, p),
            }
        )
    return items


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
    archives = _list_local_archives(baseline)
    timer_res = common.run_cmd(
        ["/usr/bin/systemctl", "show", "tx3-backup.timer", "-p", "ActiveState", "-p", "NextElapseUSecRealtime"],
        timeout=2.0,
    )
    timer_info = dict(line.split("=", 1) for line in timer_res.stdout.splitlines() if "=" in line)
    common.emit_json(
        {
            "ok": True,
            "collected_at": common.now_iso(),
            "baseline": baseline,
            "archives": archives,
            "local_count": len(archives),
            "cloud_count": sum(1 for a in archives if a.get("cloud")),
            "timer": {
                "active": timer_info.get("ActiveState", "unknown"),
                "next": timer_info.get("NextElapseUSecRealtime") or None,
            },
            "remotes": _rclone_remotes(),
            "job": common.read_job_status("backup"),
            "check_job": common.read_job_status("backup-check"),
        }
    )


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
            [
                "/bin/bash",
                "-c",
                f'"{BACKUP_SCRIPT}" sync && "{BACKUP_SCRIPT}" verify',
            ],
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
        if tier in ("local", "both") and target.is_file() and not target.is_symlink():
            target.unlink()
            deleted_local = True
        common.emit_json({"ok": True, "deleted": name, "deleted_local": deleted_local, "tier": tier})
    finally:
        common.release_lock(fp)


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


def main() -> None:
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
        elif cmd == "schedule-set":
            cmd_schedule_set()
        elif cmd == "rclone-test":
            cmd_rclone_test()
        else:
            common.emit_error("usage", f"Unknown subcommand: {cmd}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
