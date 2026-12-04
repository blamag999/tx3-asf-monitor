"""Backup, encryption lifecycle, baseline, and recovery key operations for Control Panel."""
from __future__ import annotations

import base64
import hashlib
import json
import os
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

BACKUP_DIR = Path(os.environ.get("TX3_BACKUP_DIR", "/var/backups/tx3"))


def _load_libs():
    lib_dir = Path(os.environ.get("TX3_BACKUP_LIB_DIR", "/opt/tx3-backup"))
    if not (lib_dir / "password_lifecycle.py").is_file():
        lib_dir = Path(__file__).resolve().parent.parent / "backup"
    if str(lib_dir) not in sys.path:
        sys.path.insert(0, str(lib_dir))
    import password_lifecycle as pl  # type: ignore
    import recovery_envelope as re_env  # type: ignore
    return pl, re_env

ENCRYPTION_CONFIG = Path(os.environ.get("TX3_ENCRYPTION_CONFIG", "/etc/tx3-backup/encryption.json"))
KEYS_PATH = Path(os.environ.get("TX3_PASSWORD_REGISTRY", "/etc/tx3-backup/passwords.json"))
BASELINE_ENV = Path(os.environ.get("TX3_BASELINE_ENV", "/etc/tx3-backup/baseline.env"))
RCLONE_CONF = Path(os.environ.get("TX3_RCLONE_CONF", "/etc/tx3-backup/rclone.conf"))
RECOVERY_META = Path(os.environ.get("TX3_RECOVERY_META", "/etc/tx3-backup/recovery-key.meta.json"))
ARCHIVE_RE = re.compile(r"^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(?:zip|tar\.gz)$")


def _read_baseline() -> dict[str, str | None]:
    name = None
    sha = None
    if BASELINE_ENV.is_file() and not BASELINE_ENV.is_symlink():
        try:
            for line in BASELINE_ENV.read_text(encoding="utf-8").splitlines():
                if line.startswith("TX3_BASELINE="):
                    name = line.split("=", 1)[1].strip() or None
                elif line.startswith("TX3_BASELINE_SHA256="):
                    sha = line.split("=", 1)[1].strip() or None
        except OSError:
            pass
    return {"name": name, "sha256": sha}


def _backup_timer_status() -> dict[str, Any]:
    enabled = "unknown"
    active = "unknown"
    try:
        r1 = subprocess.run(
            ["/usr/bin/systemctl", "is-enabled", "tx3-backup.timer"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3, check=False,
        )
        enabled = r1.stdout.strip() or "unknown"
        r2 = subprocess.run(
            ["/usr/bin/systemctl", "show", "-p", "ActiveState", "--value", "tx3-backup.timer"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3, check=False,
        )
        active = r2.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        pass
    return {"enabled": enabled == "enabled", "state": active}


def _backup_job_running() -> bool:
    try:
        res = subprocess.run(
            ["/usr/bin/systemctl", "show", "-p", "ActiveState", "--value", "tx3-backup.service"],
            stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, timeout=3, check=False,
        )
        return res.stdout.strip() in ("activating", "active", "deactivating")
    except (OSError, subprocess.SubprocessError):
        return False


def _read_cached_status() -> dict[str, Any]:
    local = []
    if BACKUP_DIR.is_dir():
        local = sorted(
            p.name for p in BACKUP_DIR.iterdir()
            if p.is_file() and not p.is_symlink() and ARCHIVE_RE.fullmatch(p.name)
        )
    rclone_state = "unconfigured"
    try:
        rr = json.loads((BACKUP_DIR / "rclone-recovery.json").read_text(encoding="utf-8"))
        if rr.get("state") in ("unconfigured", "verified", "failed"):
            rclone_state = rr["state"]
    except (OSError, ValueError, TypeError):
        pass
    cloud: list[str] = []
    cloud_known = False
    cloud_generations: dict[str, list[str]] | None = None
    try:
        st = json.loads((BACKUP_DIR / "status.json").read_text(encoding="utf-8"))
        if isinstance(st, dict) and isinstance(st.get("cloud"), list):
            cloud = sorted(n for n in st["cloud"] if isinstance(n, str) and ARCHIVE_RE.fullmatch(n))
            cloud_known = True
        if isinstance(st, dict) and isinstance(st.get("cloud_generations"), dict):
            cloud_generations = st["cloud_generations"]
    except (OSError, ValueError, TypeError):
        pass
    return {
        "local": local[-30:],
        "cloud": cloud[-30:],
        "cloud_known": cloud_known,
        "cloud_generations": cloud_generations,
        "rclone_recovery": rclone_state,
    }


def backup_status() -> dict[str, Any]:
    pl, re_env = _load_libs()
    inv = _read_cached_status()
    baseline = _read_baseline()
    job_running = _backup_job_running()
    lifecycle = pl.lifecycle_status(
        config_path=ENCRYPTION_CONFIG,
        registry_path=KEYS_PATH,
        backup_dir=BACKUP_DIR,
        baseline_name=baseline["name"],
        cloud_generations=inv["cloud_generations"],
        cloud_inventory_complete=bool(inv["cloud_known"] and inv["cloud_generations"] is not None),
        job_running=job_running,
    )
    envelope = re_env.envelope_status(RECOVERY_META, KEYS_PATH)
    return {
        "local": inv["local"],
        "cloud": inv["cloud"],
        "cloud_known": inv["cloud_known"],
        "rclone_recovery": inv["rclone_recovery"],
        "baseline": baseline,
        "schedule": _backup_timer_status(),
        "job_running": job_running,
        "lifecycle": lifecycle,
        "recovery_key": envelope,
    }


def enable_encryption(password: str | None = None) -> dict[str, Any]:
    pl, _ = _load_libs()
    return pl.enable_encryption(ENCRYPTION_CONFIG, KEYS_PATH, password)


def disable_encryption() -> dict[str, Any]:
    pl, _ = _load_libs()
    return pl.disable_encryption(ENCRYPTION_CONFIG)


def rotate_password(new_password: str) -> dict[str, Any]:
    pl, _ = _load_libs()
    return pl.rotate_password(KEYS_PATH, new_password)


def delete_generation(generation_id: str) -> dict[str, Any]:
    pl, _ = _load_libs()
    inv = _read_cached_status()
    baseline = _read_baseline()
    return pl.delete_generation(
        KEYS_PATH,
        generation_id,
        config_path=ENCRYPTION_CONFIG,
        backup_dir=BACKUP_DIR,
        baseline_name=baseline["name"],
        cloud_generations=inv["cloud_generations"],
        cloud_inventory_complete=bool(inv["cloud_known"] and inv["cloud_generations"] is not None),
        job_running=_backup_job_running(),
    )


def set_baseline(archive_name: str) -> dict[str, Any]:
    _load_libs()
    from aes_archive import atomic_private  # type: ignore
    if not archive_name:
        if BASELINE_ENV.exists():
            BASELINE_ENV.unlink()
        return {"name": None, "sha256": None}
    if not ARCHIVE_RE.fullmatch(archive_name):
        raise ValueError("Invalid archive name")
    target = BACKUP_DIR / archive_name
    if not target.is_file() or target.is_symlink():
        raise FileNotFoundError("Archive not found locally")
    h = hashlib.sha256()
    with target.open("rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    sha = h.hexdigest()
    BASELINE_ENV.parent.mkdir(parents=True, exist_ok=True)
    content = f"TX3_BASELINE={archive_name}\nTX3_BASELINE_SHA256={sha}\n".encode("utf-8")
    atomic_private(BASELINE_ENV, content) if hasattr(os, "O_DIRECTORY") else BASELINE_ENV.write_bytes(content)
    if hasattr(os, "chmod"):
        os.chmod(BASELINE_ENV, 0o600)
    return {"name": archive_name, "sha256": sha}


def export_recovery_key(recovery_password: str) -> dict[str, Any]:
    _, re_env = _load_libs()
    res = re_env.export_envelope(KEYS_PATH, recovery_password)
    return {
        "filename": res["filename"],
        "sha256": res["sha256"],
        "active_id": res["active_id"],
        "generation_count": res["generation_count"],
        "content_b64": base64.b64encode(res["content_bytes"]).decode("ascii"),
    }


def import_recovery_key(envelope_b64: str, recovery_password: str) -> dict[str, Any]:
    _, re_env = _load_libs()
    raw = base64.b64decode(envelope_b64.encode("ascii"), validate=True)
    return re_env.import_envelope(raw, recovery_password, KEYS_PATH)


def sync_recovery_key(remote: str, recovery_password: str) -> dict[str, Any]:
    _, re_env = _load_libs()
    return re_env.sync_envelope_cloud(RCLONE_CONF, remote, KEYS_PATH, recovery_password, RECOVERY_META)
