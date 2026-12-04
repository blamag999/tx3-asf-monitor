"""System optimization and wireless radio status/control for Control Panel."""
from __future__ import annotations

import os
import subprocess
from pathlib import Path
from typing import Any

OPT_DIR = Path(os.environ.get("TX3_OPT_DIR", "/usr/local/libexec/tx3-optimization"))
if not OPT_DIR.is_dir():
    OPT_DIR = Path(__file__).resolve().parent.parent / "optimization"

OPTIMIZATIONS = {
    "cpufreq": {
        "script": "tx3-cpufreq.sh",
        "label_vi": "Tần số CPU",
        "label_en": "CPU Frequency",
        "desc_vi": "Giảm thời gian khởi động; tự động điều chỉnh xung nhịp theo tải.",
        "desc_en": "Faster boot; scales CPU frequency dynamically to workload.",
    },
    "journal-persistent": {
        "script": "tx3-journal-persistent.sh",
        "label_vi": "Lưu nhật ký hệ thống",
        "label_en": "Persistent Journal",
        "desc_vi": "Giữ lại log sau khi khởi động lại và giới hạn dung lượng lưu trữ.",
        "desc_en": "Keeps system logs across reboots with bounded disk usage.",
    },
    "journal-nocow": {
        "script": "tx3-journal-nocow.sh",
        "label_vi": "Tắt cảnh báo Journal NoCoW",
        "label_en": "Journal NoCoW",
        "desc_vi": "Loại bỏ cảnh báo NoCoW không cần thiết trên phân vùng ext4.",
        "desc_en": "Prevents unsupported NoCoW warnings on ext4 journal storage.",
    },
}


def _run_script(script_name: str, *args: str, timeout: float = 5.0) -> tuple[int, str, str]:
    script = OPT_DIR / script_name
    if not script.is_file():
        return 127, "", "Script not found"
    try:
        res = subprocess.run(
            ["/bin/sh", str(script), *args],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            text=True,
            timeout=timeout,
            check=False,
        )
        return res.returncode, res.stdout, res.stderr
    except (OSError, subprocess.SubprocessError) as exc:
        return 1, "", str(exc)


def _parse_kv(stdout: str) -> dict[str, str]:
    parsed: dict[str, str] = {}
    for line in stdout.splitlines():
        if "=" in line:
            k, v = line.split("=", 1)
            parsed[k.strip()] = v.strip()
    return parsed


def optimization_status() -> dict[str, Any]:
    opt_items = []
    for opt_id, meta in OPTIMIZATIONS.items():
        rc, out, _ = _run_script(meta["script"], "status")
        kv = _parse_kv(out) if rc == 0 else {"state": "unsupported"}
        raw_state = kv.get("state", "not_applied")
        active = raw_state in ("applied", "unmanaged")
        managed = raw_state == "applied"
        unsupported = raw_state == "unsupported"
        item: dict[str, Any] = {
            "id": opt_id,
            "label_vi": meta["label_vi"],
            "label_en": meta["label_en"],
            "desc_vi": meta["desc_vi"],
            "desc_en": meta["desc_en"],
            "active": active,
            "managed": managed,
            "can_apply": raw_state == "not_applied",
            "can_rollback": managed,
            "unsupported": unsupported,
        }
        if opt_id == "journal-persistent":
            rl = kv.get("ramlog_enabled")
            if rl in ("true", "false", "absent"):
                item["ramlog_enabled"] = rl
        opt_items.append(item)

    wireless = []
    for radio_id, status_cmd in (("wifi", "status-wifi"), ("bluetooth", "status-bluetooth")):
        rc, out, _ = _run_script("tx3-radio.sh", status_cmd)
        kv = _parse_kv(out) if rc == 0 else {"actual_radio": "unavailable"}
        actual = kv.get("actual_radio", "unavailable")
        wireless.append({
            "id": radio_id,
            "available": actual in ("on", "off"),
            "enabled": actual == "on",
            "active_connection": kv.get("wifi_active") == "true" if radio_id == "wifi" else kv.get("bt_connected") == "true",
            "ethernet_connected": kv.get("ethernet_connected") == "true" if radio_id == "wifi" else None,
        })

    return {"optimizations": opt_items, "wireless": wireless}
