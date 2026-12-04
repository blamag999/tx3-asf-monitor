"""Encryption ON/OFF and password generation lifecycle for TX3 backups."""
from __future__ import annotations

import json
import os
import re
import secrets
from pathlib import Path
from typing import Any
import zipfile

from aes_archive import atomic_private, decode_registry, key_bytes, protected_read, read_registry, zip_generation

DEFAULT_ENCRYPTION_CONFIG = Path("/etc/tx3-backup/encryption.json")
DEFAULT_KEYS_PATH = Path("/etc/tx3-backup/passwords.json")
GEN_RE = re.compile(r"^[0-9a-f]{32}$")
ARCHIVE_RE = re.compile(r"^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(?:zip|tar\.gz)$")


def _read_reg(path: Path) -> dict[str, Any]:
    if hasattr(os, "O_NOFOLLOW"):
        return read_registry(path)
    return decode_registry(path.read_bytes())


def _write_private_json(path: Path, data: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    raw = (json.dumps(data, indent=2, sort_keys=True) + "\n").encode("utf-8")
    if hasattr(os, "O_DIRECTORY"):
        atomic_private(path, raw)
    else:
        path.write_bytes(raw)
    if hasattr(os, "chmod"):
        os.chmod(path, 0o600)


def get_encryption_enabled(
    config_path: Path = DEFAULT_ENCRYPTION_CONFIG,
    registry_path: Path = DEFAULT_KEYS_PATH,
) -> bool:
    if config_path.is_file() and not config_path.is_symlink():
        data = json.loads(config_path.read_text(encoding="utf-8"))
        if isinstance(data, dict) and isinstance(data.get("enabled"), bool):
            return data["enabled"]
    return registry_path.is_file()


def enable_encryption(
    config_path: Path = DEFAULT_ENCRYPTION_CONFIG,
    registry_path: Path = DEFAULT_KEYS_PATH,
    password: str | None = None,
) -> dict[str, Any]:
    if registry_path.is_file():
        reg = _read_reg(registry_path)
        _write_private_json(config_path, {"schema": 1, "enabled": True})
        return {"enabled": True, "active_id": reg["active"], "initialized": False}

    if not password:
        raise ValueError("Initial encryption password is required")
    key_bytes(password)
    gen = secrets.token_hex(16)
    reg = {
        "active": gen,
        "passwords": {gen: password},
        "pins": [],
        "fingerprint_key": secrets.token_hex(32),
    }
    _write_private_json(registry_path, reg)
    _write_private_json(config_path, {"schema": 1, "enabled": True})
    return {"enabled": True, "active_id": gen, "initialized": True}


def disable_encryption(config_path: Path = DEFAULT_ENCRYPTION_CONFIG) -> dict[str, Any]:
    _write_private_json(config_path, {"schema": 1, "enabled": False})
    return {"enabled": False}


def rotate_password(registry_path: Path = DEFAULT_KEYS_PATH, new_password: str = "") -> dict[str, Any]:
    key_bytes(new_password)
    if registry_path.is_file():
        reg = _read_reg(registry_path)
        if new_password in reg["passwords"].values():
            raise ValueError("New password must differ from existing generations")
    else:
        reg = {"passwords": {}, "pins": [], "fingerprint_key": secrets.token_hex(32)}
    gen = secrets.token_hex(16)
    reg["active"] = gen
    reg["passwords"][gen] = new_password
    _write_private_json(registry_path, reg)
    return {"active_id": gen, "generation_count": len(reg["passwords"])}


def inspect_archive_generation(path: Path) -> str:
    if path.name.endswith(".tar.gz"):
        return "legacy"
    if not path.name.endswith(".zip"):
        return "unknown"
    try:
        with zipfile.ZipFile(path, "r") as zf:
            gen = zip_generation(zf)
            return gen if gen else "plain"
    except Exception:
        return "unknown"


def lifecycle_status(
    *,
    config_path: Path = DEFAULT_ENCRYPTION_CONFIG,
    registry_path: Path = DEFAULT_KEYS_PATH,
    backup_dir: Path = Path("/var/backups/tx3"),
    baseline_name: str | None = None,
    cloud_generations: dict[str, list[str]] | None = None,
    cloud_inventory_complete: bool = False,
    job_running: bool = False,
) -> dict[str, Any]:
    enabled = get_encryption_enabled(config_path, registry_path)
    if not registry_path.is_file():
        return {
            "encryption_enabled": enabled,
            "has_registry": False,
            "active_id": None,
            "generation_count": 0,
            "generations": [],
            "cloud_inventory_complete": cloud_inventory_complete,
        }
    reg = _read_reg(registry_path)
    active = reg["active"]
    pins = set(reg.get("pins", []))

    local_refs: dict[str, list[str]] = {}
    if backup_dir.is_dir():
        for p in sorted(backup_dir.iterdir()):
            if p.is_file() and not p.is_symlink() and ARCHIVE_RE.fullmatch(p.name):
                gen = inspect_archive_generation(p)
                if GEN_RE.fullmatch(gen):
                    local_refs.setdefault(gen, []).append(p.name)

    cloud_refs = cloud_generations or {}
    generations = []
    for gen in sorted(reg["passwords"].keys()):
        lrefs = local_refs.get(gen, [])
        crefs = cloud_refs.get(gen, [])
        is_active = gen == active
        is_pinned = gen in pins
        has_baseline = bool(baseline_name and (baseline_name in lrefs or baseline_name in crefs))
        ref_count = len(set(lrefs) | set(crefs))
        reason = None
        if is_active:
            reason = "active"
        elif is_pinned:
            reason = "pinned"
        elif job_running:
            reason = "job_running"
        elif not cloud_inventory_complete:
            reason = "cloud_inventory_incomplete"
        elif has_baseline:
            reason = "baseline_referenced"
        elif ref_count > 0:
            reason = "archive_referenced"
        generations.append(
            {
                "id": gen,
                "active": is_active,
                "pinned": is_pinned,
                "local_refs": len(lrefs),
                "cloud_refs": len(crefs),
                "ref_count": ref_count,
                "deletable": reason is None,
                "reason": reason,
            }
        )
    return {
        "encryption_enabled": enabled,
        "has_registry": True,
        "active_id": active,
        "generation_count": len(generations),
        "generations": generations,
        "cloud_inventory_complete": cloud_inventory_complete,
    }


def delete_generation(
    registry_path: Path,
    generation_id: str,
    *,
    config_path: Path = DEFAULT_ENCRYPTION_CONFIG,
    backup_dir: Path = Path("/var/backups/tx3"),
    baseline_name: str | None = None,
    cloud_generations: dict[str, list[str]] | None = None,
    cloud_inventory_complete: bool = False,
    job_running: bool = False,
) -> dict[str, Any]:
    if not GEN_RE.fullmatch(generation_id):
        raise ValueError("Invalid generation ID")
    status = lifecycle_status(
        config_path=config_path,
        registry_path=registry_path,
        backup_dir=backup_dir,
        baseline_name=baseline_name,
        cloud_generations=cloud_generations,
        cloud_inventory_complete=cloud_inventory_complete,
        job_running=job_running,
    )
    entry = next((g for g in status["generations"] if g["id"] == generation_id), None)
    if entry is None:
        raise KeyError("Unknown password generation")
    if not entry["deletable"]:
        raise PermissionError(f"Cannot delete generation {generation_id}: {entry['reason']}")
    reg = _read_reg(registry_path)
    del reg["passwords"][generation_id]
    _write_private_json(registry_path, reg)
    return {"deleted": generation_id, "generation_count": len(reg["passwords"])}
