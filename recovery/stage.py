#!/usr/bin/env python3
"""Verify an archive against a trusted digest and optionally extract to a new directory."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import tarfile
import tempfile

REGISTRY = Path(__file__).resolve().parents[1] / "backup" / "registry.json"
METADATA = {".tx3", ".tx3/manifest.json", ".tx3/registry.json"}


def archive_members(archive, registry):
    services = registry["services"].values()
    roots = {path for service in services for key in ("required", "optional") for path in service[key]}
    members = {}
    for member in archive:
        path = PurePosixPath(member.name)
        name = path.as_posix()
        if path.is_absolute() or ".." in path.parts or name != member.name or name in members:
            raise ValueError(f"Invalid or duplicate archive path: {member.name!r}")
        if not (member.isfile() or member.isdir()):
            raise ValueError(f"Unsupported archive entry: {name!r}")
        if name not in METADATA and not any(
            name == root or name.startswith(root + "/") for root in roots
        ):
            raise ValueError(f"Archive entry is outside the registry: {name!r}")
        members[name] = member
    for name in members:
        for parent in PurePosixPath(name).parents:
            if str(parent) in members and not members[str(parent)].isdir():
                raise ValueError(f"Archive parent is a file: {str(parent)!r}")
    required = {path for service in services for path in service["required"]}
    if not required.issubset(members):
        raise ValueError(f"Required entries missing: {', '.join(sorted(required - members.keys()))}")
    if METADATA.intersection(members):
        if not METADATA.issubset(members) or not members[".tx3"].isdir():
            raise ValueError("Snapshot metadata is incomplete")
        meta = members[".tx3/manifest.json"]
        if not meta.isfile() or meta.size > 1024 * 1024 or not members[".tx3/registry.json"].isfile():
            raise ValueError("Invalid snapshot metadata")
        with archive.extractfile(meta) as source:
            manifest = json.load(source)
        if manifest["schema"] != 1 or not isinstance(manifest["paths"], list):
            raise ValueError("Invalid snapshot manifest")
        if any(not isinstance(path, str) or path not in roots or path not in members
               for path in manifest["paths"]):
            raise ValueError("Snapshot manifest lists invalid or missing paths")
    return list(members.values())


def stage(archive_path, digest, destination):
    registry = json.loads(REGISTRY.read_text(encoding="utf-8"))
    with archive_path.open("rb") as stream:
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            checksum.update(chunk)
        if not hmac.compare_digest(checksum.hexdigest(), digest):
            raise ValueError("Snapshot checksum mismatch")
        stream.seek(0)
        with tarfile.open(fileobj=stream, mode="r:gz") as archive:
            members = archive_members(archive, registry)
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
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        parser.error("--sha256 must be a lowercase SHA-256 digest")
    os.umask(0o077)
    try:
        stage(args.archive, args.sha256, args.stage)
    except (OSError, ValueError, TypeError, KeyError, EOFError, tarfile.TarError) as error:
        parser.exit(1, f"Snapshot verification failed: {error}\n")
    print("Snapshot verified" if args.stage is None else "Snapshot verified and staged")


if __name__ == "__main__":
    main()
