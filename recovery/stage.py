#!/usr/bin/env python3
"""Verify an archive (.zip or .tar.gz) against a trusted digest and optionally extract to a new directory."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import tarfile
import tempfile
import zipfile

REGISTRY = Path(__file__).resolve().parents[1] / "backup" / "registry.json"
REQUIRED_METADATA = {".tx3", ".tx3/manifest.json", ".tx3/registry.json"}
OPTIONAL_METADATA = {".tx3/inventory.sha256"}
ALL_METADATA = REQUIRED_METADATA | OPTIONAL_METADATA


def _validate_rel_path(raw_name: str, is_dir: bool) -> str:
    if "\\" in raw_name or "\x00" in raw_name:
        raise ValueError(f"Invalid archive path characters: {raw_name!r}")
    stripped = raw_name.rstrip("/") if is_dir and raw_name != "/" else raw_name
    path = PurePosixPath(stripped)
    name = path.as_posix()
    if (
        not name
        or name == "."
        or path.is_absolute()
        or ".." in path.parts
        or "." in path.parts
        or name != stripped
    ):
        raise ValueError(f"Invalid archive path: {raw_name!r}")
    return name


def _load_registry_sets(registry):
    services = registry["services"].values()
    roots = {path for service in services for key in ("required", "optional") for path in service[key]}
    required = {path for service in services for path in service["required"]}
    return roots, required


def _validate_manifest_and_parents(members, roots, required, read_bytes_fn):
    for name in members:
        for parent in PurePosixPath(name).parents:
            parent_str = str(parent)
            if parent_str != "." and parent_str in members and not members[parent_str]["is_dir"]:
                raise ValueError(f"Archive parent is a file: {parent_str!r}")

    missing = []
    for req in sorted(required):
        if req not in members and not any(m.startswith(req + "/") for m in members):
            missing.append(req)
    if missing:
        raise ValueError(f"Required entries missing: {', '.join(missing)}")

    if ALL_METADATA.intersection(members):
        if not REQUIRED_METADATA.issubset(members) or not members[".tx3"]["is_dir"]:
            raise ValueError("Snapshot metadata is incomplete")
        meta = members[".tx3/manifest.json"]
        reg_meta = members[".tx3/registry.json"]
        if meta["is_dir"] or meta["size"] > 1024 * 1024 or reg_meta["is_dir"]:
            raise ValueError("Invalid snapshot metadata")
        manifest = json.loads(read_bytes_fn(".tx3/manifest.json").decode("utf-8"))
        if manifest.get("schema") != 1 or not isinstance(manifest.get("paths"), list):
            raise ValueError("Invalid snapshot manifest")
        for path in manifest["paths"]:
            if not isinstance(path, str) or path not in roots:
                raise ValueError("Snapshot manifest lists invalid path")
            if path not in members and not any(m.startswith(path + "/") for m in members):
                raise ValueError(f"Snapshot manifest lists missing path: {path}")

        if ".tx3/inventory.sha256" in members:
            inv = members[".tx3/inventory.sha256"]
            if inv["is_dir"] or inv["size"] > 16 * 1024 * 1024:
                raise ValueError("Invalid inventory.sha256 metadata")
            inv_text = read_bytes_fn(".tx3/inventory.sha256").decode("utf-8")
            for line in inv_text.splitlines():
                if not line.strip():
                    continue
                match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
                if not match:
                    raise ValueError("Malformed line in inventory.sha256")
                expected_sha, file_path = match.groups()
                if file_path not in members or members[file_path]["is_dir"]:
                    raise ValueError(f"Inventory references missing file: {file_path}")
                actual_sha = hashlib.sha256(read_bytes_fn(file_path)).hexdigest()
                if not hmac.compare_digest(actual_sha, expected_sha):
                    raise ValueError(f"Inventory SHA-256 mismatch for {file_path}")


def _tar_members(archive, registry):
    roots, required = _load_registry_sets(registry)
    members = {}
    raw_members = {}
    for member in archive:
        is_dir = member.isdir()
        if not (member.isfile() or is_dir):
            raise ValueError(f"Unsupported archive entry (symlink/special): {member.name!r}")
        name = _validate_rel_path(member.name, is_dir=is_dir)
        if name in members:
            raise ValueError(f"Duplicate archive path: {member.name!r}")
        if name not in ALL_METADATA and not any(
            name == root or name.startswith(root + "/") for root in roots
        ):
            raise ValueError(f"Archive entry is outside the registry: {name!r}")
        members[name] = {"is_dir": is_dir, "size": member.size, "mode": member.mode}
        raw_members[name] = member

    def read_bytes(name):
        with archive.extractfile(raw_members[name]) as src:
            return src.read()

    _validate_manifest_and_parents(members, roots, required, read_bytes)
    return list(raw_members.values())


def _zip_members(zf, registry):
    roots, required = _load_registry_sets(registry)
    bad = zf.testzip()
    if bad is not None:
        raise ValueError(f"Corrupt ZIP entry: {bad}")

    members = {}
    raw_infos = {}
    for info in zf.infolist():
        unix_mode = info.external_attr >> 16
        file_type = stat.S_IFMT(unix_mode)
        if file_type:
            if stat.S_ISLNK(unix_mode):
                raise ValueError(f"Symlink not allowed in archive: {info.filename!r}")
            if (
                stat.S_ISFIFO(unix_mode)
                or stat.S_ISCHR(unix_mode)
                or stat.S_ISBLK(unix_mode)
                or stat.S_ISSOCK(unix_mode)
            ):
                raise ValueError(f"Special file not allowed in archive: {info.filename!r}")
            if not (stat.S_ISREG(unix_mode) or stat.S_ISDIR(unix_mode)):
                raise ValueError(f"Unsupported file type in archive: {info.filename!r}")

        is_dir = info.is_dir() or (unix_mode != 0 and stat.S_ISDIR(unix_mode))
        name = _validate_rel_path(info.filename, is_dir=is_dir)
        if name in members:
            raise ValueError(f"Duplicate archive path: {info.filename!r}")
        if name not in ALL_METADATA and not any(
            name == root or name.startswith(root + "/") for root in roots
        ):
            raise ValueError(f"Archive entry is outside the registry: {name!r}")
        members[name] = {
            "is_dir": is_dir,
            "size": info.file_size,
            "mode": unix_mode & 0o777 if unix_mode else (0o700 if is_dir else 0o600),
        }
        raw_infos[name] = (name, info, is_dir)

    def read_bytes(name):
        return zf.read(raw_infos[name][1])

    _validate_manifest_and_parents(members, roots, required, read_bytes)
    return list(raw_infos.values()), members


def stage(archive_path, digest, destination, registry_path=None):
    reg_file = Path(registry_path) if registry_path else REGISTRY
    registry = json.loads(reg_file.read_text(encoding="utf-8"))
    with archive_path.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
        if not hmac.compare_digest(checksum.hexdigest(), digest):
            raise ValueError("Snapshot checksum mismatch")
        stream.seek(0)

        is_zip = archive_path.suffix == ".zip" or zipfile.is_zipfile(stream)
        stream.seek(0)

        if is_zip:
            with zipfile.ZipFile(stream, "r") as zf:
                entries, members = _zip_members(zf, registry)
                if destination is None:
                    return
                if os.path.lexists(destination):
                    raise ValueError("Staging destination already exists")
                total_size = sum(m["size"] for m in members.values())
                if total_size > shutil.disk_usage(destination.parent).free:
                    raise ValueError("Insufficient staging disk space")
                temporary = Path(tempfile.mkdtemp(prefix=".tx3-stage-", dir=destination.parent))
                try:
                    for name, info, is_dir in entries:
                        output = temporary / name
                        if is_dir:
                            output.mkdir(mode=0o700, parents=True, exist_ok=True)
                        else:
                            output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                            with zf.open(info, "r") as source, output.open("xb") as target:
                                shutil.copyfileobj(source, target)
                            mode = members[name]["mode"] or 0o600
                            try:
                                output.chmod(mode)
                            except OSError:
                                output.chmod(0o600)
                    temporary.rename(destination)
                finally:
                    if temporary.exists():
                        shutil.rmtree(temporary)
        else:
            with tarfile.open(fileobj=stream, mode="r:gz") as archive:
                members = _tar_members(archive, registry)
                if destination is None:
                    return
                if os.path.lexists(destination):
                    raise ValueError("Staging destination already exists")
                if sum(member.size for member in members) > shutil.disk_usage(destination.parent).free:
                    raise ValueError("Insufficient staging disk space")
                temporary = Path(tempfile.mkdtemp(prefix=".tx3-stage-", dir=destination.parent))
                try:
                    for member in members:
                        output = temporary / member.name
                        if member.isdir():
                            output.mkdir(mode=0o700, parents=True, exist_ok=True)
                        else:
                            output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
                            with archive.extractfile(member) as source, output.open("xb") as target:
                                shutil.copyfileobj(source, target)
                            output.chmod(0o600)
                    temporary.rename(destination)
                finally:
                    if temporary.exists():
                        shutil.rmtree(temporary)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--registry", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        parser.error("--sha256 must be a lowercase SHA-256 digest")
    os.umask(0o077)
    try:
        stage(args.archive, args.sha256, args.stage, registry_path=args.registry)
    except (OSError, ValueError, TypeError, KeyError, EOFError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Snapshot verification failed: {error}\n")
    print("Snapshot verified" if args.stage is None else "Snapshot verified and staged")


if __name__ == "__main__":
    main()
