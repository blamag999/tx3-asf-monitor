"""Rotate backup credentials through verified encrypted Drive recovery bundles."""

import argparse
import datetime
import fcntl
import hashlib
import io
import json
import os
from pathlib import Path
import re
import secrets
import subprocess
import tempfile
import urllib.request
import zipfile

from aes_archive import (
    KEY_FILE, MAX_METADATA, atomic_private, decode_registry, key_bytes,
    prompt_password, protected_read, reader, writer, zip_generation,
)

REMOTE = "tx3recovery"
BUNDLE = re.compile(r"tx3-recovery-[0-9]{8}T[0-9]{6}Z-([0-9a-f]{64})\.zip")
BUNDLE_MEMBERS = {"passwords.json", "rclone.conf"}
BUNDLE_LIMIT = MAX_METADATA + 1024 * 1024
DRIVE = "https://www.googleapis.com/drive/v3/files/"


def run_rclone(conf, *args):
    return subprocess.run(
        ["rclone", "--config", str(conf), "--contimeout", "15s", "--timeout", "60s", *args],
        stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
        check=True, timeout=180,
    ).stdout


def private_folder(conf):
    settings = json.loads(run_rclone(conf, "config", "dump"))
    remote = settings.get(REMOTE)
    if remote is None:
        return None
    folder = remote.get("root_folder_id", "")
    crypt = settings.get("backupcrypt", {})
    if (remote.get("type") != "drive" or remote.get("team_drive")
            or remote.get("service_account_file") or remote.get("service_account_credentials")
            or not re.fullmatch(r"[A-Za-z0-9_-]{10,}", folder)
            or crypt.get("remote", "").split(":")[0] == REMOTE
            or any(name != REMOTE and item.get("type") == "drive" and item.get("root_folder_id") == folder
                   for name, item in settings.items())):
        raise ValueError("Dedicated Drive folder configuration required")
    # Refresh through rclone before reading its token, which is never printed.
    run_rclone(conf, "about", REMOTE + ":")
    refreshed = json.loads(run_rclone(conf, "config", "dump"))
    token = json.loads(refreshed[REMOTE]["token"])["access_token"]
    return folder, token


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


def check_permissions(folder, token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", folder):
        raise ValueError("Invalid Drive identifier")
    request = urllib.request.Request(
        DRIVE + folder + "/permissions?fields=nextPageToken,permissions(type,role,deleted)",
        headers={"Authorization": "Bearer " + token},
    )
    with urllib.request.build_opener(NoRedirect).open(request, timeout=15) as response:
        data = json.loads(response.read(256 * 1024))
    permissions = data["permissions"]
    if (data.get("nextPageToken") or len(permissions) != 1
            or permissions[0].get("type") != "user"
            or permissions[0].get("role") != "owner"
            or permissions[0].get("deleted")):
        raise ValueError("Drive folder or file has additional permissions")


def immutable_object_private(conf, remote, folder, token, name):
    check_permissions(folder, token)
    matches = [item for item in json.loads(run_rclone(conf, "lsjson", remote))
               if item["Name"] == name]
    if len(matches) != 1 or matches[0]["IsDir"] or matches[0]["Path"] != name:
        return False
    check_permissions(matches[0]["ID"], token)
    return True


def registry_bytes(registry):
    return json.dumps(registry, sort_keys=True).encode() + b"\n"


def unpack_bundle(content, password=None):
    credentials = (lambda _: password) if password else None
    with reader(io.BytesIO(content), credentials) as (archive, generation):
        members = archive.infolist()
        if (
            not generation or len(members) != len(BUNDLE_MEMBERS)
            or {entry.filename for entry in members} != BUNDLE_MEMBERS
            or any(entry.file_size > MAX_METADATA for entry in members)
        ):
            raise ValueError("Invalid recovery bundle inventory")
        keys = archive.read("passwords.json")
        config = archive.read("rclone.conf")
    if decode_registry(keys)["active"] != generation:
        raise ValueError("Recovery bundle generation mismatch")
    return keys, config


def read_remote_bundle(conf, name):
    content = run_rclone(conf, "cat", "--count", str(BUNDLE_LIMIT + 1), REMOTE + ":" + name)
    if len(content) > BUNDLE_LIMIT or hashlib.sha256(content).hexdigest() != BUNDLE.fullmatch(name)[1]:
        raise ValueError("Recovery bundle ciphertext mismatch")
    return content


def publish_bundle(conf, registry_path, *, rotate=False, pin=None):
    # This transaction runs under the backup lock. All old objects and keys
    # remain available until reference completeness can be established.
    location = private_folder(conf)
    if location is None:
        raise ValueError("Configure a dedicated owner-only tx3recovery Drive folder")
    folder, token = location
    check_permissions(folder, token)
    pending = registry_path.with_name(registry_path.name + ".pending")
    current = registry_path.with_name(registry_path.name + ".bundle")
    active_bytes = protected_read(registry_path) if registry_path.exists() else None
    if pending.exists():
        if pin:
            raise ValueError("Reconcile the pending rotation before pinning a generation")
        candidate_bytes = protected_read(pending)
        candidate = decode_registry(candidate_bytes)
    else:
        candidate = decode_registry(active_bytes) if active_bytes else None
        if rotate:
            password = prompt_password("New backup password: ")
            if password != prompt_password("Confirm new backup password: "):
                raise ValueError("Passwords differ")
            if candidate is None:
                candidate = {"passwords": {}, "pins": [], "fingerprint_key": secrets.token_hex(32)}
            if password.decode() in candidate["passwords"].values():
                raise ValueError("Use a new backup password")
            generation = secrets.token_hex(16)
            candidate["active"] = generation
            candidate["passwords"][generation] = password.decode()
        if candidate is None:
            raise ValueError("Initialize backup passwords with --rotate")
        if pin:
            if pin not in candidate["passwords"]:
                raise ValueError("Unknown offline password generation")
            candidate["pins"] = sorted(set(candidate["pins"]) | {pin})
        candidate_bytes = registry_bytes(candidate)
        if candidate_bytes != active_bytes:
            atomic_private(pending, candidate_bytes)

    generation = candidate["active"]
    password = key_bytes(candidate["passwords"][generation])
    config = protected_read(conf)
    if current.exists():
        name = protected_read(current, limit=256).decode().strip()
        if not BUNDLE.fullmatch(name):
            raise ValueError("Invalid last verified recovery bundle")
        if not immutable_object_private(conf, REMOTE + ":", folder, token, name):
            raise ValueError("Previously verified recovery bundle is missing")
        prior = read_remote_bundle(conf, name)
        with zipfile.ZipFile(io.BytesIO(prior)) as snapshot:
            prior_password = key_bytes(candidate["passwords"][zip_generation(snapshot)])
        if unpack_bundle(prior, prior_password) == (candidate_bytes, config):
            if candidate_bytes != active_bytes:
                atomic_private(registry_path, candidate_bytes)
            pending.unlink(missing_ok=True)
            return name

    # Only the AES ZIP is stored in this temporary directory. The private
    # registry remains pending until the ciphertext and ACL are verified.
    with tempfile.TemporaryDirectory(prefix=".tx3-bundle-", dir=registry_path.parent) as directory:
        archive = Path(directory) / "recovery.zip"
        with writer(archive, generation, password) as snapshot:
            snapshot.writestr("passwords.json", candidate_bytes)
            snapshot.writestr("rclone.conf", config)
        ciphertext = archive.read_bytes()
        if len(ciphertext) > BUNDLE_LIMIT:
            raise ValueError("Recovery bundle exceeds its size limit")
        timestamp = datetime.datetime.now(datetime.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        name = f"tx3-recovery-{timestamp}-{hashlib.sha256(ciphertext).hexdigest()}.zip"
        run_rclone(conf, "copyto", "--immutable", str(archive), REMOTE + ":" + name)
        if not immutable_object_private(conf, REMOTE + ":", folder, token, name):
            raise ValueError("Uploaded recovery bundle is missing")
        uploaded = read_remote_bundle(conf, name)
        if uploaded != ciphertext or unpack_bundle(uploaded, password) != (candidate_bytes, config):
            raise ValueError("Uploaded recovery bundle did not decrypt to the intended contents")
    # The new pointer can survive an interruption before activation. Pending
    # credential history includes both the old and candidate generations.
    atomic_private(current, (name + "\n").encode())
    atomic_private(registry_path, candidate_bytes)
    pending.unlink(missing_ok=True)
    return name


def audit_download(conf, path):
    """Verify an independently downloaded bundle without publishing or extracting it."""
    name = path.name
    match = BUNDLE.fullmatch(name)
    if match is None:
        raise ValueError("Use the original verified bundle filename")
    content = protected_read(path, limit=BUNDLE_LIMIT)
    if hashlib.sha256(content).hexdigest() != match[1]:
        raise ValueError("Recovery bundle ciphertext mismatch")
    protected_read(conf)
    location = private_folder(conf)
    if location is None or not immutable_object_private(conf, REMOTE + ":", *location, name):
        raise ValueError("Owner-only recovery bundle is missing")
    if read_remote_bundle(conf, name) != content:
        raise ValueError("Independent download differs from the Drive object")
    unpack_bundle(content)


def restore_bundle(path, destination):
    if path.stat().st_size > BUNDLE_LIMIT:
        raise ValueError("Recovery bundle exceeds its size limit")
    with path.open("rb") as source:
        content = source.read(BUNDLE_LIMIT + 1)
    if len(content) > BUNDLE_LIMIT:
        raise ValueError("Recovery bundle exceeds its size limit")
    name = BUNDLE.fullmatch(path.name)
    if name is not None and hashlib.sha256(content).hexdigest() != name[1]:
        raise ValueError("Recovery bundle ciphertext mismatch")
    keys, config = unpack_bundle(content)
    # Publish both files together only into a new operator-controlled directory.
    if os.path.lexists(destination):
        raise ValueError("Recovery destination already exists")
    with tempfile.TemporaryDirectory(prefix=".tx3-recovery-", dir=destination.parent) as parent:
        temporary = Path(parent) / "ready"
        temporary.mkdir(mode=0o700)
        atomic_private(temporary / "passwords.json", keys)
        atomic_private(temporary / "rclone.conf", config)
        temporary.rename(destination)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conf", type=Path, help="rclone config, or downloaded ZIP with --unpack")
    parser.add_argument("backup_dir", type=Path, help="backup status directory, destination with --unpack, or downloaded ZIP with --audit-download")
    parser.add_argument("--registry", type=Path, default=KEY_FILE)
    parser.add_argument("--lock", type=Path, default=Path("/run/lock/tx3-backup.lock"))
    parser.add_argument("--lock-held", action="store_true", help=argparse.SUPPRESS)
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--rotate", action="store_true")
    mode.add_argument("--pin")
    mode.add_argument("--unpack", action="store_true")
    mode.add_argument("--audit-download", action="store_true")
    args = parser.parse_args()
    os.umask(0o077)
    try:
        if args.unpack:
            restore_bundle(args.conf, args.backup_dir)
            return 0
        if args.audit_download:
            audit_download(args.conf, args.backup_dir)
            print("PASS: owner-only Drive folder and object, identical ciphertext, authenticated bundle")
            return 0
        if os.geteuid() != 0:
            raise ValueError("Root is required")
        protected_read(args.conf)
        args.registry.parent.mkdir(mode=0o700, exist_ok=True)
        if args.registry.parent.is_symlink() or args.registry.parent.stat().st_uid != 0:
            raise ValueError("Credential registry directory must be owned by root")
        if args.registry.parent.stat().st_mode & 0o077:
            raise ValueError("Credential registry directory must be owner-only")
        if args.lock_held:
            lock = os.fdopen(os.dup(9), "w")
        else:
            lock = args.lock.open("a")
        with lock:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            name = publish_bundle(args.conf, args.registry, rotate=args.rotate, pin=args.pin)
            atomic_private(
                args.backup_dir / "rclone-recovery.json",
                (json.dumps({"state": "verified", "bundle": name}) + "\n").encode(),
            )
    except (ValueError, OSError, RuntimeError, KeyError, TypeError, ImportError, AttributeError,
            zipfile.BadZipFile, subprocess.SubprocessError):
        parser.exit(1, "TX3 encrypted recovery bundle operation failed\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
