"""Streaming TX3 AES ZIPs and protected local archive credentials."""

import contextlib
from getpass import GetPassWarning, getpass
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import tempfile
import warnings
import zipfile

CHUNK = 1024 * 1024
MAX_MEMBERS = 50_000
MAX_EXPANDED = 16 * 1024**3
MAX_METADATA = 16 * CHUNK
KEY_FILE = Path("/etc/tx3-backup/passwords.json")
GENERATION = re.compile(rb"TX3-AES1:([0-9a-f]{32})")


def protected_read(path, limit=MAX_METADATA):
    """Open before checking permissions to avoid a check/use race."""
    fd = os.open(path, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
    with os.fdopen(fd, "rb") as source:
        info = os.fstat(source.fileno())
        if not stat.S_ISREG(info.st_mode) or info.st_uid != os.geteuid() or info.st_mode & 0o077:
            raise ValueError("Credential must be an owner-only regular file")
        data = source.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Credential exceeds its size limit")
    return data


def atomic_private(path, content):
    with tempfile.NamedTemporaryFile(dir=path.parent, prefix=".tx3-", delete=False) as stream:
        temporary = Path(stream.name)
        try:
            stream.write(content)
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(path)
            fd = os.open(path.parent, os.O_DIRECTORY)
            try:
                os.fsync(fd)
            finally:
                os.close(fd)
        finally:
            temporary.unlink(missing_ok=True)


def key_bytes(password):
    if not isinstance(password, str):
        raise ValueError("Invalid backup password")
    value = password.encode()
    if not 24 <= len(value) <= 256 or any(c in value for c in (b"\0", b"\n", b"\r")):
        raise ValueError("Backup password must be 24–256 UTF-8 bytes without line breaks")
    return value


def decode_registry(content):
    registry = json.loads(content)
    if set(registry) != {"active", "passwords", "pins", "fingerprint_key"}:
        raise ValueError("Invalid backup password registry")
    passwords = registry["passwords"]
    if not isinstance(passwords, dict) or registry["active"] not in passwords:
        raise ValueError("Invalid active password generation")
    if len(passwords) > MAX_MEMBERS:
        raise ValueError("Too many password generations")
    for generation, password in passwords.items():
        if not re.fullmatch("[0-9a-f]{32}", generation):
            raise ValueError("Invalid password generation")
        key_bytes(password)
    pins = registry["pins"]
    if not isinstance(pins, list) or any(pin not in passwords for pin in pins):
        raise ValueError("Invalid offline password pin")
    if not re.fullmatch("[0-9a-f]{64}", registry["fingerprint_key"]):
        raise ValueError("Invalid backup fingerprint key")
    return registry


def read_registry(path=KEY_FILE):
    return decode_registry(protected_read(path))


def prompt_password(prompt):
    with open("/dev/tty", "r+") as terminal, warnings.catch_warnings():
        warnings.simplefilter("error", GetPassWarning)
        try:
            return key_bytes(getpass(prompt, stream=terminal))
        except GetPassWarning:
            raise ValueError("A no-echo terminal is required") from None


def writer(path, generation, password):
    import pyzipper

    output = pyzipper.AESZipFile(
        path, "w", compression=pyzipper.ZIP_DEFLATED, compresslevel=3,
        encryption=pyzipper.WZ_AES,
    )
    output.setpassword(password)
    output.setencryption(pyzipper.WZ_AES, nbits=256, force_wz_aes_version=2)
    output.comment = b"TX3-AES1:" + generation.encode("ascii")
    return output


def add_file(archive, source, name):
    info = archive.zipinfo_cls.from_file(source, name)
    info.compress_type = archive.compression
    info._compresslevel = archive.compresslevel
    digest = hashlib.sha256()
    with source.open("rb") as stream, archive.open(info, "w") as target:
        for block in iter(lambda: stream.read(CHUNK), b""):
            digest.update(block)
            target.write(block)
    return digest.hexdigest()


def limit_members(members):
    if len(members) > MAX_MEMBERS or sum(m.file_size for m in members) > MAX_EXPANDED:
        raise ValueError("ZIP exceeds entry or expanded-size limits")


def zip_generation(archive):
    comment = archive.comment
    match = GENERATION.fullmatch(comment)
    if match is None and comment.startswith(b"TX3-AES"):
        raise ValueError("Invalid TX3 AES archive format")
    return match[1].decode("ascii") if match else None


@contextlib.contextmanager
def reader(stream, credentials=None):
    """Use stdlib for unencrypted legacy ZIPs and require AE-2 AES-256 for TX3."""
    # Bound central directory allocation before either parser reads it.
    try:
        end = zipfile._EndRecData(stream)
    except OSError as error:
        raise ValueError("ZIP end record is unreadable") from error
    if not end or end[zipfile._ECD_ENTRIES_TOTAL] > MAX_MEMBERS or end[zipfile._ECD_SIZE] > MAX_METADATA:
        raise ValueError("ZIP central directory is missing or exceeds limits")
    stream.seek(0)
    with zipfile.ZipFile(stream) as legacy:
        generation = zip_generation(legacy)
        common = legacy.infolist()
        limit_members(common)
        if generation is None:
            if any(m.flag_bits & 1 for m in common):
                raise ValueError("Unsupported legacy ZIP encryption")
            yield legacy, None
            return
    import pyzipper

    stream.seek(0)
    try:
        with pyzipper.AESZipFile(stream) as archive:
            entries = archive.infolist()
            if not entries or any(
                m.wz_aes_strength != 3 or m.wz_aes_version != 2 or m.compress_type != zipfile.ZIP_DEFLATED
                or not m.flag_bits & 1 for m in entries
            ):
                raise ValueError("TX3 archive contains a non-AES-256 Deflate entry")
            archive.setpassword(credentials(generation) if credentials else prompt_password("Snapshot password: "))
            yield archive, generation
    except pyzipper.zipfile.BadZipFile as error:
        raise zipfile.BadZipFile("AES ZIP authentication or integrity failed") from error


def verify(path, registry_path=KEY_FILE):
    def lookup(generation):
        return key_bytes(read_registry(registry_path)["passwords"][generation])

    with path.open("rb") as stream, reader(stream, lookup) as (archive, generation):
        for member in archive.infolist():
            with archive.open(member) as source:
                while source.read(CHUNK):
                    pass
    return generation


def main():
    import argparse

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", choices=("verify", "check"))
    parser.add_argument("path", type=Path)
    parser.add_argument("--registry", type=Path, default=KEY_FILE)
    args = parser.parse_args()
    try:
        if args.command == "verify":
            print(verify(args.path, args.registry) or "legacy")
        else:
            read_registry(args.path)
    except (OSError, RuntimeError, ValueError, TypeError, KeyError, ImportError, zipfile.BadZipFile):
        parser.exit(1, "Backup archive or credential verification failed\n")


if __name__ == "__main__":
    main()
