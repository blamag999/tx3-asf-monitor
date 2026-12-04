#!/usr/bin/env python3
"""Narrow Cockpit 337 helper for TX3 Maintenance, Extension Updates & Migration."""
from __future__ import annotations

import importlib.util
import json
import os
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

INSTALLED_JSON = Path(os.environ.get("TX3_COCKPIT_INSTALLED", "/var/lib/tx3-cockpit/installed.json"))
INSTALLER_PATH = Path(os.environ.get("TX3_COCKPIT_INSTALLER", "/usr/local/libexec/tx3-cockpit/install-extensions.sh"))


def _installed_extensions() -> dict[str, Any]:
    if INSTALLED_JSON.is_file():
        try:
            return json.loads(INSTALLED_JSON.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            pass
    return {"packages": {}}


def _unit_active(unit: str) -> str:
    res = common.run_cmd(
        ["/usr/bin/systemctl", "show", "--no-pager", "-p", "ActiveState", "--value", unit],
        timeout=2.0,
    )
    return res.stdout.strip() or "unknown"


def cmd_status() -> None:
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import maintenance as maint  # type: ignore

    maint_status = maint.status() if hasattr(maint, "status") else {}
    common.emit_json(
        {
            "ok": True,
            "collected_at": common.now_iso(),
            "maintenance": maint_status,
            "extensions": _installed_extensions(),
            "migration": {
                "cockpit_socket": _unit_active("cockpit.socket"),
                "legacy_cp": _unit_active("tx3-panel.service"),
                "hold_deploy": True,
            },
            "job": common.read_job_status("maintenance"),
        }
    )


def cmd_run() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    rec = common.launch_systemd_job(
        "maintenance",
        ["/usr/bin/python3", "-B", str(PANEL_DIR / "maintenance.py"), "--run"],
        runtime_max_sec=300,
        meta={"action": "maintenance-run"},
    )
    common.emit_json({"ok": True, "job": rec})


def cmd_schedule_set() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    enabled = payload.get("enabled")
    if payload.get("confirm") is not True or type(enabled) is not bool:
        raise ValueError("Expected {'enabled': bool, 'confirm': true}")
    op = "enable" if enabled else "disable"
    res = common.run_cmd(["/usr/bin/systemctl", op, "--now", "tx3-maintenance.timer"], timeout=10.0)
    if res.returncode != 0:
        raise RuntimeError(common.redact_secrets(res.stderr.strip() or "Failed to update timer"))
    common.emit_json({"ok": True, "enabled": enabled})


def cmd_update_check() -> None:
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import update as upd  # type: ignore

    info = upd.update_info(check_github=True)
    common.emit_json({"ok": True, "update": info})


def cmd_update_apply() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    tag = payload.get("tag", "")
    if payload.get("confirm") is not True or not isinstance(tag, str) or not tag.strip():
        raise ValueError("Expected {'tag': str, 'confirm': true}")
    if common.is_lock_held(common.LOCK_DIR / "tx3-panel-install.lock") or common.is_lock_held(
        common.LOCK_DIR / "tx3-suite-install.lock"
    ):
        raise RuntimeError("Install lock is currently held")
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import update as upd  # type: ignore

    if not upd.key_ready():
        raise RuntimeError("Release signing public key is not configured")
    if upd.version(tag) <= upd.version(upd.installed()):
        raise ValueError(f"Target tag {tag} is not newer than installed {upd.installed()}")
    rec = common.launch_systemd_job(
        "update-apply",
        ["/usr/bin/python3", "-B", str(PANEL_DIR / "update.py"), tag],
        runtime_max_sec=300,
        meta={"tag": tag},
    )
    common.emit_json({"ok": True, "job": rec})


def cmd_logs() -> None:
    entries = []
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    try:
        import cmdlog  # type: ignore

        if hasattr(cmdlog, "recent"):
            entries = cmdlog.recent(limit=25)
    except Exception:
        entries = []
    common.emit_json({"ok": True, "logs": entries, "update_job": common.read_job_status("update-apply")})


def cmd_rollback() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True:
        raise ValueError("Confirmation required")
    res = common.run_cmd(["/bin/bash", str(INSTALLER_PATH), "--rollback"], timeout=60.0)
    if res.returncode != 0:
        raise RuntimeError(common.redact_secrets(res.stderr.strip() or "Rollback failed"))
    common.emit_json({"ok": True, "rolled_back": True})


def main() -> None:
    if len(sys.argv) != 2:
        common.emit_error("usage", "Usage: tx3-cockpit-maintenance.py <subcommand>", exit_code=2)
    cmd = sys.argv[1]
    try:
        if cmd == "status":
            cmd_status()
        elif cmd == "run":
            cmd_run()
        elif cmd == "schedule-set":
            cmd_schedule_set()
        elif cmd == "update-check":
            cmd_update_check()
        elif cmd == "update-apply":
            cmd_update_apply()
        elif cmd == "logs":
            cmd_logs()
        elif cmd == "rollback":
            cmd_rollback()
        else:
            common.emit_error("usage", f"Unknown subcommand: {cmd}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
