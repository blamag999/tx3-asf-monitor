#!/usr/bin/env python3
"""Narrow Cockpit 337 helper for TX3 System Optimization."""
from __future__ import annotations

import importlib.util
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

OPT_DIR = Path(os.environ.get("TX3_OPT_DIR", "/usr/local/libexec/tx3-optimization"))
if not OPT_DIR.is_dir():
    OPT_DIR = HELPER_DIR.parent.parent / "optimization"

OPT_LOCK = common.LOCK_DIR / "tx3-optimization.lock"

ITEMS: dict[str, dict[str, Any]] = {
    "cpufreq": {
        "label": "CPU frequency",
        "purpose": "Faster boot; adjusts CPU speed to demand.",
        "script": "tx3-cpufreq.sh",
        "apply": "apply",
        "rollback": "rollback",
        "radio": False,
    },
    "journal-persistent": {
        "label": "Persistent journal",
        "purpose": "Keeps logs after reboot; limits storage use.",
        "script": "tx3-journal-persistent.sh",
        "apply": "apply",
        "rollback": "rollback",
        "radio": False,
    },
    "journal-nocow": {
        "label": "Journal NoCoW",
        "purpose": "Prevents unsupported journal warnings.",
        "script": "tx3-journal-nocow.sh",
        "apply": "apply",
        "rollback": "rollback",
        "radio": False,
    },
    "wifi": {
        "label": "Disable unused Wi-Fi",
        "purpose": "Avoids unused Wi-Fi startup delays.",
        "script": "tx3-radio.sh",
        "status_cmd": "status-wifi",
        "apply": "wifi-off",
        "rollback": "wifi-on",
        "radio": True,
    },
    "bluetooth": {
        "label": "Disable unused Bluetooth",
        "purpose": "Disables unused Bluetooth radio.",
        "script": "tx3-radio.sh",
        "status_cmd": "status-bluetooth",
        "apply": "bluetooth-off",
        "rollback": "bluetooth-on",
        "radio": True,
    },
    "pcp": {
        "label": "PCP history",
        "purpose": "Keeps local performance history for 7 days.",
        "script": "tx3-pcp.sh",
        "apply": "apply",
        "rollback": "rollback",
        "radio": False,
    },
}


def _parse_kv_status(stdout: str, rc: int) -> dict[str, str]:
    if rc != 0:
        return {"state": "error"}
    parsed: dict[str, str] = {}
    for line in stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            parsed[k.strip()] = v.strip()
    if "state" not in parsed:
        parsed["state"] = "not_applied"
    return parsed


def cmd_status() -> None:
    results = []
    for opt_id, meta in ITEMS.items():
        script = OPT_DIR / meta["script"]
        if not script.is_file():
            kv = {"state": "unsupported"}
        else:
            status_arg = meta.get("status_cmd", "status")
            res = common.run_cmd(["/bin/sh", str(script), status_arg], timeout=5.0)
            kv = _parse_kv_status(res.stdout, res.returncode)
        state = kv.get("state", "not_applied")
        actual_radio = kv.get("actual_radio") if meta["radio"] else None
        results.append(
            {
                "id": opt_id,
                "label": meta["label"],
                "purpose": meta["purpose"],
                "radio": meta["radio"],
                "state": state,
                "actual_radio": actual_radio,
                "optimization_enabled": state in ("applied", "unmanaged"),
                "source": kv.get("source"),
                "ramlog_enabled": kv.get("ramlog_enabled"),
                "can_apply": state == "not_applied",
                "can_rollback": state == "applied",
            }
        )
    common.emit_json({"ok": True, "collected_at": common.now_iso(), "items": results})


def cmd_mutate(action: str) -> None:
    common.require_root()
    payload = common.read_json_stdin()
    opt_id = payload.get("id", "")
    if payload.get("confirm") is not True or opt_id not in ITEMS:
        raise ValueError("Expected single valid optimization 'id' and 'confirm': true")
    fp = common.acquire_lock(OPT_LOCK)
    if fp is None:
        raise RuntimeError("Optimization lock is busy")
    try:
        meta = ITEMS[opt_id]
        script = OPT_DIR / meta["script"]
        subcmd = meta[action]
        res = common.run_cmd(["/bin/sh", str(script), subcmd], timeout=20.0)
        if res.returncode != 0:
            raise RuntimeError(common.redact_secrets(res.stderr.strip() or res.stdout.strip() or "Optimization failed"))
        common.emit_json({"ok": True, "id": opt_id, "action": action})
    finally:
        common.release_lock(fp)


def main() -> None:
    if len(sys.argv) != 2:
        common.emit_error("usage", "Usage: tx3-cockpit-optimization.py status|apply|rollback", exit_code=2)
    cmd = sys.argv[1]
    try:
        if cmd == "status":
            cmd_status()
        elif cmd in ("apply", "rollback"):
            cmd_mutate(cmd)
        else:
            common.emit_error("usage", f"Unknown subcommand: {cmd}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
