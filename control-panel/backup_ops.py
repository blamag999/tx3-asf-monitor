"""Backup, encryption lifecycle, baseline, and recovery key operations for Control Panel."""
from __future__ import annotations

import base64
from datetime import datetime
import hashlib
import fcntl
import stat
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
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    cloud: list[str] = []
    cloud_known = False
    verified_at = None
    verified_remote = None
    archive_format = {}
    cloud_generations: dict[str, list[str]] | None = None
    try:
        st = json.loads((BACKUP_DIR / "status.json").read_text(encoding="utf-8"))
        if isinstance(st, dict) and isinstance(st.get("cloud"), list):
            cloud = sorted(n for n in st["cloud"] if isinstance(n, str) and ARCHIVE_RE.fullmatch(n))
            cloud_known = True
            verified_at = st.get("verified_at") if isinstance(st.get("verified_at"), str) else None
            remote = st.get("remote")
            if verified_at and isinstance(remote, str) and re.fullmatch(r"[A-Za-z0-9_-]{1,32}:", remote):
                verified_remote = remote[:-1]
        if isinstance(st, dict) and isinstance(st.get("cloud_generations"), dict):
            cloud_generations = st["cloud_generations"]
        if isinstance(st, dict) and isinstance(st.get("archive_format"), dict):
            archive_format = st["archive_format"]
    except (OSError, ValueError, TypeError, AttributeError):
        pass
    return {
        "local": local[-30:],
        "cloud": cloud[-30:],
        "cloud_known": cloud_known,
        "cloud_generations": cloud_generations,
        "rclone_recovery": rclone_state,
        "verified_at": verified_at,
        "verified_remote": verified_remote,
        "baseline_cloud": cloud,
        "archive_format": archive_format,
    }


def backup_status() -> dict[str, Any]:
    from admin import dashboard_activity

    pl, re_env = _load_libs()
    inv = _read_cached_status()
    baseline = _read_baseline()
    name = baseline["name"]
    if name and ARCHIVE_RE.fullmatch(name):
        path = BACKUP_DIR / name
        local = path.is_file() and not path.is_symlink()
        cloud = name in inv["baseline_cloud"] if inv["cloud_known"] else None
        baseline.update(local=local, cloud=cloud, state=(
            "verified" if cloud and inv["verified_at"] else "available" if local or cloud else
            "missing" if cloud is False else "configured"
        ))
    else:
        baseline.update(local=False, cloud=None, state="unconfigured")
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
    formats = dict(inv["archive_format"])
    for name in inv["local"]:
        kind = pl.inspect_archive_generation(BACKUP_DIR / name)
        formats[name] = "encrypted" if re.fullmatch("[a-f0-9]{32}", kind) else kind
    envelope = re_env.envelope_status(RECOVERY_META, KEYS_PATH)
    return {
        "local": inv["local"],
        "cloud": inv["cloud"],
        "cloud_known": inv["cloud_known"],
        "rclone_recovery": inv["rclone_recovery"],
        "baseline": baseline,
        "verified_remote": inv["verified_remote"],
        "verified_at": inv["verified_at"],
        "last_backup": dashboard_activity({})["backup"],
        "archive_format": {name: formats.get(name) for name in set(inv["local"] + inv["cloud"])},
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


def delete_generation(generation_id: str, *, verified_after: float) -> dict[str, Any]:
    pl, _ = _load_libs()
    fd = os.open("/run/lock/tx3-backup.lock", os.O_RDONLY | os.O_NOFOLLOW)
    with os.fdopen(fd, "rb") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        inv = _read_cached_status()
        verified_at = inv["verified_at"]
        if not verified_at or datetime.fromisoformat(verified_at).timestamp() < verified_after:
            raise ValueError("Fresh cloud verification is required")
        return pl.delete_generation(
            KEYS_PATH, generation_id,
            config_path=ENCRYPTION_CONFIG,
            backup_dir=BACKUP_DIR,
            baseline_name=_read_baseline()["name"],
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


def archive_action(action, name, tier):
    if not ARCHIVE_RE.fullmatch(name):
        raise ValueError("Invalid archive")
    lock = "/run/lock/tx3-backup.lock"
    fd = os.open(lock, os.O_WRONLY | os.O_CREAT | os.O_NOFOLLOW, 0o600)
    with os.fdopen(fd, "wb") as file:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
        source = BACKUP_DIR / name
        if tier == "local":
            info = source.lstat()
            if not stat.S_ISREG(info.st_mode) or info.st_uid != 0:
                raise ValueError("Invalid local archive")
        if action == "backup-archive-delete" and tier == "local":
            if (_read_baseline()["name"] == name or os.environ.get("TX3_BASELINE") == name):
                raise ValueError("Baseline cannot be deleted")
            source.unlink()
        elif action == "backup-archive-stage" and tier in {"local", "cloud"}:
            command = ["/bin/bash", "/opt/tx3-recovery/recovery/recover.sh", "--stage-only"]
            if tier == "local":
                command.extend(("--local", str(source)))
            else:
                command.extend(("--rclone-conf", str(RCLONE_CONF), "--snapshot", name))
            if KEYS_PATH.is_file():
                command.extend(("--password-registry", str(KEYS_PATH)))
            subprocess.run(command, check=True, env=os.environ | {"TX3_RECOVERY_STATE": "/var/lib/tx3-panel-recovery"})
        else:
            raise ValueError("Unknown archive action")


if __name__ == "__main__":
    if os.geteuid() != 0 or len(sys.argv) != 4:
        raise SystemExit(2)
    try:
        archive_action(*sys.argv[1:])
    except (OSError, ValueError, subprocess.SubprocessError):
        raise SystemExit("Archive operation failed") from None
