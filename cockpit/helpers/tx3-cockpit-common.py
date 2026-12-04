"""Shared helpers for TX3 Cockpit 337 narrow CLI backends."""
from __future__ import annotations

import ipaddress
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

try:
    import fcntl
except ImportError:  # Windows unit tests
    fcntl = None  # type: ignore[assignment]

HELPER_DIR = Path(os.environ.get("TX3_COCKPIT_HELPER_DIR", "/usr/local/libexec/tx3-cockpit"))
JOB_DIR = Path(os.environ.get("TX3_COCKPIT_JOB_DIR", "/var/lib/tx3-cockpit/jobs"))
LOCK_DIR = Path(os.environ.get("TX3_LOCK_DIR", "/run/lock"))
MAX_STDIN_BYTES = 16 * 1024
MAX_STDOUT_BYTES = 256 * 1024

_SECRET_PATTERNS = (
    re.compile(r"(?i)(password|token|secret|authorization|api[_-]?key)\s*[:=]\s*\S+"),
    re.compile(r"(?i)Basic\s+[A-Za-z0-9+/=]{8,}"),
    re.compile(r"(?i)Bearer\s+\S+"),
)


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds").replace("+00:00", "Z")


def redact_secrets(text: str) -> str:
    if not isinstance(text, str):
        return ""
    out = text
    for pattern in _SECRET_PATTERNS:
        out = pattern.sub("[REDACTED]", out)
    return out


def read_json_stdin(max_bytes: int = MAX_STDIN_BYTES) -> dict[str, Any]:
    raw = sys.stdin.buffer.read(max_bytes + 1)
    if len(raw) > max_bytes:
        raise ValueError("Input payload too large")
    if not raw.strip():
        return {}
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("Expected JSON object on stdin")
    return data


def emit_json(payload: Any, exit_code: int = 0) -> None:
    encoded = json.dumps(payload, ensure_ascii=False, allow_nan=False)
    if len(encoded.encode("utf-8")) > MAX_STDOUT_BYTES:
        encoded = json.dumps(
            {"error": "response_too_large", "message": "Output exceeded 256 KiB limit"}
        )
        exit_code = 1
    sys.stdout.write(encoded + "\n")
    sys.stdout.flush()
    if exit_code != 0:
        raise SystemExit(exit_code)


def emit_error(code: str, message: str, exit_code: int = 1) -> None:
    emit_json({"ok": False, "error": code, "message": redact_secrets(message)}, exit_code=exit_code)


def require_root() -> None:
    if hasattr(os, "geteuid") and os.geteuid() != 0:
        raise PermissionError("Root privileges required")


def acquire_lock(lock_path: Path):
    lock_path.parent.mkdir(parents=True, exist_ok=True)
    fp = lock_path.open("a+", encoding="utf-8")
    if fcntl is not None:
        try:
            fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            fp.close()
            return None
    return fp


def release_lock(fp) -> None:
    if fp is None:
        return
    try:
        if fcntl is not None:
            try:
                fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
            except OSError:
                pass
    finally:
        try:
            fp.close()
        except OSError:
            pass


def is_lock_held(lock_path: Path) -> bool:
    if not lock_path.exists() or fcntl is None:
        return False
    try:
        with lock_path.open("a+", encoding="utf-8") as fp:
            try:
                fcntl.flock(fp.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB)
            except OSError:
                return True
            fcntl.flock(fp.fileno(), fcntl.LOCK_UN)
            return False
    except OSError:
        return False


def run_cmd(argv: list[str], timeout: float = 10.0) -> subprocess.CompletedProcess[str]:
    return subprocess.run(
        argv,
        stdin=subprocess.DEVNULL,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        timeout=timeout,
        env={**os.environ, "LC_ALL": "C"},
    )


def atomic_write_json(path: Path, data: Any, mode: int = 0o600) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(
        "w", encoding="utf-8", dir=path.parent, prefix=f".{path.name}.", delete=False
    ) as tmp:
        tmp_path = Path(tmp.name)
        try:
            if hasattr(os, "chmod"):
                os.chmod(tmp_path, mode)
            json.dump(data, tmp, indent=2, ensure_ascii=False)
            tmp.write("\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            tmp_path.replace(path)
            if hasattr(os, "chmod"):
                os.chmod(path, mode)
        finally:
            tmp_path.unlink(missing_ok=True)


def launch_systemd_job(
    job_id: str,
    argv: list[str],
    runtime_max_sec: int = 1800,
    meta: dict[str, Any] | None = None,
) -> dict[str, Any]:
    if not re.fullmatch(r"[a-z0-9-]{2,48}", job_id):
        raise ValueError("Invalid job_id")
    unit = f"tx3-cockpit-{job_id}"
    job_file = JOB_DIR / f"{job_id}.json"
    record = {
        "job_id": job_id,
        "unit": unit,
        "state": "running",
        "started_at": now_iso(),
        "finished_at": None,
        "exit_code": None,
        "meta": meta or {},
    }
    atomic_write_json(job_file, record, mode=0o644)
    cmd = [
        "/usr/bin/systemd-run",
        "--quiet",
        "--collect",
        f"--unit={unit}",
        f"--property=RuntimeMaxSec={runtime_max_sec}s",
        *argv,
    ]
    res = run_cmd(cmd, timeout=15.0)
    if res.returncode != 0:
        record["state"] = "failed"
        record["finished_at"] = now_iso()
        record["exit_code"] = res.returncode
        record["error"] = redact_secrets(res.stderr.strip() or "systemd-run failed")
        atomic_write_json(job_file, record, mode=0o644)
        raise RuntimeError(record["error"])
    return record


def read_job_status(job_id: str) -> dict[str, Any]:
    if not re.fullmatch(r"[a-z0-9-]{2,48}", job_id):
        raise ValueError("Invalid job_id")
    job_file = JOB_DIR / f"{job_id}.json"
    if not job_file.is_file():
        return {"job_id": job_id, "state": "idle"}
    return json.loads(job_file.read_text(encoding="utf-8"))


def discover_default_gateway() -> str | None:
    try:
        res = run_cmd(["/usr/sbin/ip", "-j", "route", "show", "default"], timeout=2.0)
        if res.returncode != 0:
            return None
        routes = json.loads(res.stdout or "[]")
        for route in routes:
            gw = route.get("gateway")
            if isinstance(gw, str):
                ipaddress.ip_address(gw)
                return gw
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None


def discover_lan_ip() -> str | None:
    try:
        res = run_cmd(["/usr/sbin/ip", "-j", "-4", "addr", "show", "scope", "global"], timeout=2.0)
        if res.returncode != 0:
            return None
        ifaces = json.loads(res.stdout or "[]")
        for iface in ifaces:
            name = iface.get("ifname", "")
            if name.startswith("tailscale") or name == "lo":
                continue
            for addr in iface.get("addr_info", []):
                local = addr.get("local")
                if isinstance(local, str):
                    ip = ipaddress.ip_address(local)
                    if ip.is_private and not ip.is_loopback:
                        return local
    except (OSError, ValueError, subprocess.SubprocessError):
        pass
    return None
