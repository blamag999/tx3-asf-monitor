"""Authenticated encrypted recovery-key envelope for TX3 backup passwords."""
from __future__ import annotations

import base64
import datetime
import hashlib
import hmac
import json
import os
import re
import secrets
import shutil
import subprocess
import tempfile
from pathlib import Path
from typing import Any

from aes_archive import atomic_private, decode_registry, key_bytes, read_registry

ENVELOPE_FORMAT = "tx3-recovery-envelope-v1"
SCRYPT_N = 32768
SCRYPT_R = 8
SCRYPT_P = 1
DEFAULT_META_PATH = Path("/etc/tx3-backup/recovery-key.meta.json")
ENVELOPE_NAME_RE = re.compile(r"^tx3-recovery-key-[0-9]{8}T[0-9]{6}Z-[0-9a-f]{64}\.tx3key\.json$")


def _derive_keys(password: str, salt: bytes) -> tuple[bytes, bytes]:
    key_bytes(password)
    derived = hashlib.scrypt(
        password.encode("utf-8"),
        salt=salt,
        n=SCRYPT_N,
        r=SCRYPT_R,
        p=SCRYPT_P,
        maxmem=64 * 1024 * 1024,
        dklen=64,
    )
    return derived[:32], derived[32:]


def _aes_ctr_crypt(key: bytes, iv: bytes, data: bytes, encrypt: bool) -> bytes:
    try:
        from Cryptodome.Cipher import AES  # type: ignore

        cipher = AES.new(key, AES.MODE_CTR, nonce=b"", initial_value=iv)
        return cipher.encrypt(data) if encrypt else cipher.decrypt(data)
    except ImportError:
        import shutil
        openssl_bin = shutil.which("openssl") or (
            r"C:\Program Files\Git\usr\bin\openssl.exe"
            if os.name == "nt" and Path(r"C:\Program Files\Git\usr\bin\openssl.exe").is_file()
            else "openssl"
        )
        op = "-e" if encrypt else "-d"
        res = subprocess.run(
            [openssl_bin, "enc", "-aes-256-ctr", op, "-K", key.hex(), "-iv", iv.hex(), "-nopad"],
            input=data,
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            check=False,
            timeout=10,
        )
        if res.returncode != 0:
            raise RuntimeError("AES-256-CTR operation failed")
        return res.stdout


def _mac_payload(mac_key: bytes, header: dict[str, Any], salt: bytes, iv: bytes, ciphertext: bytes) -> bytes:
    canonical = json.dumps(header, sort_keys=True, separators=(",", ":")).encode("utf-8")
    return hmac.new(mac_key, canonical + b"|" + salt + b"|" + iv + b"|" + ciphertext, hashlib.sha256).digest()


def export_envelope(registry_path: Path, recovery_password: str) -> dict[str, Any]:
    reg = read_registry(registry_path) if hasattr(os, "O_NOFOLLOW") else decode_registry(registry_path.read_bytes())
    plaintext = (json.dumps(reg, sort_keys=True, separators=(",", ":")) + "\n").encode("utf-8")
    salt = secrets.token_bytes(16)
    iv = secrets.token_bytes(16)
    enc_key, mac_key = _derive_keys(recovery_password, salt)
    ciphertext = _aes_ctr_crypt(enc_key, iv, plaintext, encrypt=True)
    header = {
        "format": ENVELOPE_FORMAT,
        "kdf": "scrypt",
        "kdf_params": {"n": SCRYPT_N, "r": SCRYPT_R, "p": SCRYPT_P},
        "cipher": "aes-256-ctr",
        "mac": "hmac-sha256",
        "active_id": reg["active"],
        "generation_count": len(reg["passwords"]),
        "created_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    tag = _mac_payload(mac_key, header, salt, iv, ciphertext)
    envelope = {
        **header,
        "salt": base64.b64encode(salt).decode("ascii"),
        "iv": base64.b64encode(iv).decode("ascii"),
        "ciphertext": base64.b64encode(ciphertext).decode("ascii"),
        "hmac": base64.b64encode(tag).decode("ascii"),
    }
    raw = (json.dumps(envelope, indent=2, sort_keys=True) + "\n").encode("utf-8")
    sha256 = hashlib.sha256(raw).hexdigest()
    ts = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
    filename = f"tx3-recovery-key-{ts}-{sha256}.tx3key.json"
    return {
        "filename": filename,
        "sha256": sha256,
        "active_id": reg["active"],
        "generation_count": len(reg["passwords"]),
        "content_bytes": raw,
    }


def decrypt_envelope(envelope_bytes: bytes, recovery_password: str) -> dict[str, Any]:
    try:
        env = json.loads(envelope_bytes.decode("utf-8"))
    except Exception as exc:
        raise ValueError("Invalid recovery envelope JSON") from exc
    if not isinstance(env, dict) or env.get("format") != ENVELOPE_FORMAT:
        raise ValueError("Unsupported recovery envelope format")
    try:
        salt = base64.b64decode(env["salt"], validate=True)
        iv = base64.b64decode(env["iv"], validate=True)
        ciphertext = base64.b64decode(env["ciphertext"], validate=True)
        tag = base64.b64decode(env["hmac"], validate=True)
    except Exception as exc:
        raise ValueError("Malformed recovery envelope encoding") from exc
    header = {
        k: env[k]
        for k in ("format", "kdf", "kdf_params", "cipher", "mac", "active_id", "generation_count", "created_at")
        if k in env
    }
    enc_key, mac_key = _derive_keys(recovery_password, salt)
    expected_tag = _mac_payload(mac_key, header, salt, iv, ciphertext)
    if not hmac.compare_digest(tag, expected_tag):
        raise PermissionError("Recovery envelope authentication failed")
    plaintext = _aes_ctr_crypt(enc_key, iv, ciphertext, encrypt=False)
    return decode_registry(plaintext)


def import_envelope(envelope_bytes: bytes, recovery_password: str, registry_path: Path) -> dict[str, Any]:
    reg = decrypt_envelope(envelope_bytes, recovery_password)
    raw = (json.dumps(reg, indent=2, sort_keys=True) + "\n").encode("utf-8")
    registry_path.parent.mkdir(parents=True, exist_ok=True)
    if hasattr(os, "O_DIRECTORY"):
        atomic_private(registry_path, raw)
    else:
        registry_path.write_bytes(raw)
    if hasattr(os, "chmod"):
        os.chmod(registry_path, 0o600)
    return {"active_id": reg["active"], "generation_count": len(reg["passwords"])}


def envelope_status(
    meta_path: Path = DEFAULT_META_PATH,
    registry_path: Path = Path("/etc/tx3-backup/passwords.json"),
) -> dict[str, Any]:
    meta: dict[str, Any] = {}
    if meta_path.is_file() and not meta_path.is_symlink():
        try:
            loaded = json.loads(meta_path.read_text(encoding="utf-8"))
            if isinstance(loaded, dict):
                meta = loaded
        except (OSError, ValueError):
            meta = {}
    reg_active = None
    reg_count = 0
    if registry_path.is_file() and not registry_path.is_symlink():
        try:
            reg = read_registry(registry_path) if hasattr(os, "O_NOFOLLOW") else decode_registry(registry_path.read_bytes())
            reg_active = reg.get("active")
            reg_count = len(reg.get("passwords", {}))
        except Exception:
            pass
    synced = bool(meta.get("filename") and meta.get("sha256"))
    needs_sync = bool(
        reg_count > 0
        and (
            not synced
            or (meta.get("active_id") and meta.get("active_id") != reg_active)
            or (meta.get("generation_count") is not None and meta.get("generation_count") != reg_count)
        )
    )
    return {
        "synced": synced,
        "needs_sync": needs_sync,
        "filename": meta.get("filename"),
        "sha256": meta.get("sha256"),
        "synced_at": meta.get("synced_at"),
        "remote": meta.get("remote"),
        "sync_state": "locked",
        "unattended_sync": False,
        "note": "Recovery password required to export or sync; keep an offline copy.",
    }


def sync_envelope_cloud(
    rclone_conf: Path,
    remote: str,
    registry_path: Path,
    recovery_password: str,
    meta_path: Path = DEFAULT_META_PATH,
) -> dict[str, Any]:
    if not rclone_conf.is_file():
        raise FileNotFoundError("rclone.conf not found")
    exported = export_envelope(registry_path, recovery_password)
    filename = exported["filename"]
    raw = exported["content_bytes"]
    sha = exported["sha256"]

    with tempfile.TemporaryDirectory(prefix=".tx3-rec-env-") as td:
        local_file = Path(td) / filename
        local_file.write_bytes(raw)
        rclone_bin = shutil.which("rclone") or "/usr/bin/rclone"
        up = subprocess.run(
            [rclone_bin, "--config", str(rclone_conf), "copyto", "--immutable", str(local_file), f"{remote}:{filename}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        if up.returncode != 0:
            raise RuntimeError("Failed to upload recovery envelope to cloud")
        dl = subprocess.run(
            [rclone_bin, "--config", str(rclone_conf), "cat", f"{remote}:{filename}"],
            stdout=subprocess.PIPE,
            stderr=subprocess.PIPE,
            timeout=60,
            check=False,
        )
        if dl.returncode != 0 or hashlib.sha256(dl.stdout).hexdigest() != sha:
            raise RuntimeError("Uploaded recovery envelope verification failed")
        decrypt_envelope(dl.stdout, recovery_password)

    meta_payload = {
        "schema": 1,
        "filename": filename,
        "sha256": sha,
        "remote": remote,
        "active_id": exported["active_id"],
        "generation_count": exported["generation_count"],
        "synced_at": datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
    }
    meta_path.parent.mkdir(parents=True, exist_ok=True)
    meta_raw = (json.dumps(meta_payload, indent=2) + "\n").encode("utf-8")
    if hasattr(os, "O_DIRECTORY"):
        atomic_private(meta_path, meta_raw)
    else:
        meta_path.write_bytes(meta_raw)
    if hasattr(os, "chmod"):
        os.chmod(meta_path, 0o600)
    return meta_payload
