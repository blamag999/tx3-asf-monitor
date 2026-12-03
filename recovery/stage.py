#!/usr/bin/env python3
"""Verify a trusted snapshot digest and optionally extract into private staging."""

import argparse
import hashlib
import hmac
import json
import os
from pathlib import Path, PurePosixPath
import re
import shutil
import stat
import sys
import tarfile
import tempfile
import zipfile

BACKUP = Path(__file__).resolve().parents[1] / "backup"
sys.path.insert(0, str(BACKUP))
from aes_archive import (
    CHUNK, MAX_EXPANDED, MAX_MEMBERS, MAX_METADATA, key_bytes, protected_read,
    read_registry, reader,
)

REGISTRY = BACKUP / "registry.json"
REQUIRED_METADATA = {".tx3", ".tx3/manifest.json", ".tx3/registry.json"}
INVENTORY = ".tx3/inventory.sha256"
ALL_METADATA = REQUIRED_METADATA | {INVENTORY}
LEGACY_SSH = re.compile(r"home/[a-z_][a-z0-9_-]*/\.ssh/authorized_keys")


def validate_path(raw_name, is_dir):
    if "\\" in raw_name or any(ord(character) < 32 for character in raw_name):
        raise ValueError("Invalid archive path characters")
    name = raw_name.removesuffix("/") if is_dir else raw_name
    path = PurePosixPath(name)
    if path.is_absolute() or ".." in path.parts or path.as_posix() != name or name == "." or len(name) > 4096:
        raise ValueError("Invalid archive path")
    return name


class BoundedTarInfo(tarfile.TarInfo):
    def _limit_extended_metadata(self, archive):
        seen = getattr(archive, "_tx3_extended_size", 0) + self.size + 512
        if self.size < 0 or self.size > CHUNK or seen > MAX_METADATA:
            raise ValueError("TAR extended metadata exceeds its size limit")
        archive._tx3_extended_size = seen

    def _proc_pax(self, archive):
        self._limit_extended_metadata(archive)
        return super()._proc_pax(archive)

    def _proc_gnulong(self, archive):
        self._limit_extended_metadata(archive)
        return super()._proc_gnulong(archive)

    def _proc_sparse(self, archive):
        raise ValueError("Sparse TAR members are unsupported")

    def _proc_gnusparse_00(self, *args):
        raise ValueError("Sparse TAR members are unsupported")

    def _proc_gnusparse_01(self, *args):
        raise ValueError("Sparse TAR members are unsupported")

    def _proc_gnusparse_10(self, *args):
        raise ValueError("Sparse TAR members are unsupported")


def tar_entries(archive):
    for member in archive:
        if not (member.isfile() or member.isdir()) or member.issparse():
            raise ValueError("Unsupported TAR entry type")
        yield member.name, member.isdir(), member.size, member.mode, member


def zip_entries(archive):
    for member in archive.infolist():
        mode = member.external_attr >> 16
        if stat.S_IFMT(mode) not in (0, stat.S_IFREG, stat.S_IFDIR):
            raise ValueError("Symlink or Special file is unsupported in ZIP")
        directory = member.is_dir() or stat.S_ISDIR(mode)
        yield member.orig_filename, directory, member.file_size, mode, member


def inventory(entries, registry, encrypted, free_bytes):
    roots = {path for service in registry["services"].values() for key in ("required", "optional")
             for path in service[key]}
    required = {path for service in registry["services"].values() for path in service["required"]}
    total_size = 0
    members = {}
    directories = set()
    covered = set()
    for raw_name, directory, size, mode, handle in entries:
        name = validate_path(raw_name, directory)
        if name in members:
            raise ValueError("Duplicate archive path")
        parents = {str(parent) for parent in PurePosixPath(name).parents}
        covered.update(parents)
        covered.add(name)
        if not ((roots & (parents | {name})) or name in ALL_METADATA
                or (not encrypted and LEGACY_SSH.fullmatch(name))):
            raise ValueError(f"Archive entry is outside the registry: {name}")
        if size < 0 or directory and size != 0:
            raise ValueError("Invalid archive entry size")
        if name in ALL_METADATA and size > MAX_METADATA:
            raise ValueError("Snapshot metadata exceeds its size limit")
        total_size += size
        if len(members) >= MAX_MEMBERS or total_size > min(MAX_EXPANDED, free_bytes):
            raise ValueError("Snapshot exceeds entry, expanded-size, or free-space limit")
        members[name] = (directory, size, mode, handle)
        if directory:
            directories.add(name)
    # Every present ancestor must be a directory. Implicit directories are valid.
    for name in members:
        for parent in PurePosixPath(name).parents:
            if str(parent) in members and str(parent) not in directories:
                raise ValueError("Archive parent is a file")
    if required - covered:
        raise ValueError("Required entries missing: " + ", ".join(sorted(required - covered)))
    if encrypted and not ALL_METADATA <= members.keys():
        raise ValueError("Encrypted snapshot metadata is incomplete")
    return members, roots, covered


def read_manifest(members, roots, covered, open_entry):
    if not ALL_METADATA.intersection(members):
        return {}
    if not REQUIRED_METADATA <= members.keys() or not members[".tx3"][0]:
        raise ValueError("Snapshot metadata is incomplete")
    metadata = {}
    for name in ALL_METADATA - {".tx3"}:
        if name not in members:
            continue
        directory, size, _, handle = members[name]
        if directory:
            raise ValueError("Snapshot metadata must be a file")
        with open_entry(handle) as stream:
            metadata[name] = stream.read(size + 1)
        if len(metadata[name]) != size:
            raise ValueError("Snapshot metadata size mismatch")
    manifest = json.loads(metadata[".tx3/manifest.json"])
    if manifest.get("schema") != 1 or not isinstance(manifest.get("paths"), list):
        raise ValueError("Invalid snapshot manifest")
    if any(path not in roots or path not in covered for path in manifest["paths"]):
        raise ValueError("Snapshot manifest lists an invalid or missing path")
    registry = json.loads(metadata[".tx3/registry.json"])
    if registry.get("schema") != 1:
        raise ValueError("Invalid snapshot registry")
    expected = {}
    if INVENTORY in metadata:
        for line in metadata[INVENTORY].decode().splitlines():
            if not line.strip():
                continue
            match = re.fullmatch(r"([0-9a-f]{64})  (.+)", line)
            if match is None:
                raise ValueError("Malformed snapshot inventory")
            digest, name = match.groups()
            if name in expected or name not in members or name in ALL_METADATA or members[name][0]:
                raise ValueError("Invalid snapshot inventory entry")
            expected[name] = digest
        data_members = {name for name, entry in members.items() if name not in ALL_METADATA and not entry[0]}
        if set(expected) != data_members:
            raise ValueError("Inventory SHA-256 mismatch or missing archive entries")
    return expected


def process(entries, open_entry, registry, destination, encrypted, free_bytes):
    members, roots, covered = inventory(entries, registry, encrypted, free_bytes)
    expected = read_manifest(members, roots, covered, open_entry)
    parent = destination.parent if destination else None
    with tempfile.TemporaryDirectory(prefix=".tx3-stage-", dir=parent) as directory:
        staging = Path(directory)
        for name, (is_dir, size, _, handle) in members.items():
            output = staging / name
            if is_dir:
                if encrypted:
                    # Authenticate the empty directory entry as well.
                    with open_entry(handle) as source:
                        if source.read(1):
                            raise ValueError("Directory entry has unexpected contents")
                if destination:
                    output.mkdir(mode=0o700, parents=True, exist_ok=True)
                continue
            if destination:
                output.parent.mkdir(mode=0o700, parents=True, exist_ok=True)
            digest = hashlib.sha256()
            actual_size = 0
            with open_entry(handle) as source, (output.open("xb") if destination else open(os.devnull, "wb")) as target:
                if destination:
                    os.fchmod(target.fileno(), 0o600)
                for block in iter(lambda: source.read(CHUNK), b""):
                    actual_size += len(block)
                    if actual_size > size:
                        raise ValueError("Archive entry exceeds declared size")
                    digest.update(block)
                    target.write(block)
            if actual_size != size or (name in expected and not hmac.compare_digest(digest.hexdigest(), expected[name])):
                raise ValueError(f"Archive entry failed size or inventory SHA-256 verification: {name}")
        if destination:
            if os.path.lexists(destination):
                raise ValueError("Staging destination already exists")
            staging.rename(destination)


def stage(archive_path, digest, destination, registry_path=None, credentials=None):
    reg_file = Path(registry_path) if registry_path else REGISTRY
    registry = json.loads(reg_file.read_text(encoding="utf-8"))
    if destination and os.path.lexists(destination):
        raise ValueError("Staging destination already exists")
    free_bytes = shutil.disk_usage(destination.parent).free if destination else MAX_EXPANDED
    with archive_path.open("rb") as stream:
        if os.fstat(stream.fileno()).st_size > MAX_EXPANDED:
            raise ValueError("Archive exceeds the maximum input size")
        checksum = hashlib.sha256()
        for chunk in iter(lambda: stream.read(CHUNK), b""):
            checksum.update(chunk)
        if not hmac.compare_digest(checksum.hexdigest(), digest):
            raise ValueError("Snapshot checksum mismatch")
        stream.seek(0)
        is_zip = archive_path.suffix == ".zip" or zipfile.is_zipfile(stream)
        stream.seek(0)
        if is_zip:
            with reader(stream, credentials) as (archive, generation):
                process(zip_entries(archive), archive.open, registry, destination, bool(generation), free_bytes)
        else:
            with tarfile.open(fileobj=stream, mode="r:gz", tarinfo=BoundedTarInfo) as archive:
                process(tar_entries(archive), archive.extractfile, registry, destination, False, free_bytes)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("archive", type=Path)
    parser.add_argument("--sha256", required=True)
    parser.add_argument("--stage", type=Path)
    parser.add_argument("--registry", type=Path)
    password = parser.add_mutually_exclusive_group()
    password.add_argument("--password-registry", type=Path)
    password.add_argument("--password-file", type=Path)
    args = parser.parse_args()
    if not re.fullmatch(r"[0-9a-f]{64}", args.sha256):
        parser.error("--sha256 must be a lowercase SHA-256 digest")
    os.umask(0o077)

    def credentials(generation):
        if args.password_registry:
            return key_bytes(read_registry(args.password_registry)["passwords"][generation])
        return key_bytes(protected_read(args.password_file, limit=257).decode().removesuffix("\n"))

    try:
        stage(
            args.archive, args.sha256, args.stage, registry_path=args.registry,
            credentials=credentials if args.password_registry or args.password_file else None,
        )
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, AttributeError, EOFError,
            ImportError, tarfile.TarError, zipfile.BadZipFile) as error:
        parser.exit(1, f"Snapshot verification failed: {error}\n")
    print("Snapshot verified" if args.stage is None else "Snapshot verified and staged")


if __name__ == "__main__":
    main()
