"""Validate the source and exact release inventory before exposing the signing key."""
import argparse
import hashlib
import io
from pathlib import Path, PurePosixPath
import re
import subprocess
import tarfile


MANIFEST = Path(__file__).with_name("release-files.txt")
MAX_FILE = 2 * 1024 * 1024
MAX_ARCHIVE = 8 * 1024 * 1024
MAX_EXPANDED = 16 * 1024 * 1024
MAX_ENTRIES = 500
TAG = re.compile(r"(panel|recovery)-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")
SECRET_PATTERNS = {
    "private key": rb"-{5}BEGIN (?:[A-Z0-9 ]+ )?PRIVATE KEY-{5}",
    "GitHub token": rb"\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{60,})\b",
    "AWS access key": rb"\b(?:AKIA|ASIA)[A-Z0-9]{16}\b",
    "Google credential": rb"\b(?:AIza[A-Za-z0-9_-]{35}|GOCSPX-[A-Za-z0-9_-]{20,})\b",
    "OAuth access or refresh token": rb"(?<![\w/-])(?:1//[A-Za-z0-9_-]{25,}|ya29\.[A-Za-z0-9_-]{20,})",
    "Tailscale key": rb"\btskey-(?:auth|api|client|device)-[A-Za-z0-9_-]{20,}\b",
    "Slack token": rb"\bxox[baprs]-[A-Za-z0-9-]{20,}\b",
    "Bearer JWT": rb"\beyJ[A-Za-z0-9_-]{6,}\.eyJ[A-Za-z0-9_-]{6,}\.[A-Za-z0-9_-]{20,}\b",
}
SECRET_NAMES = re.compile(
    r"(?:\.env(?:\..*)?|rclone\.conf|(?:config|state|credentials|secrets)\.json|"
    r"id_(?:rsa|ed25519)|.*\.(?:pem|key|p12|pfx|zip|tgz|tar(?:\.gz)?|7z))",
    re.IGNORECASE,
)


def git(*args):
    return subprocess.check_output(["git", *args])


def tracked_blobs(commit):
    for entry in git("ls-tree", "-rz", commit).split(b"\0"):
        if not entry:
            continue
        metadata, path = entry.split(b"\t", 1)
        mode, kind, oid = metadata.decode("ascii").split()
        if kind != "blob":
            raise ValueError("Release sources contain a non-blob entry")
        yield path.decode("utf-8"), mode, oid


def secret_matches(data):
    return [name for name, pattern in SECRET_PATTERNS.items() if re.search(pattern, data)]


def source_inventory(commit):
    files = {}
    scanned = {}
    for path, mode, oid in tracked_blobs(commit):
        name = PurePosixPath(path).name
        if mode not in {"100644", "100755"}:
            raise ValueError("Release sources contain a symlink or unsupported mode")
        if SECRET_NAMES.fullmatch(name) and name != ".env.example":
            raise ValueError("Release sources contain a sensitive filename")
        if oid not in scanned:
            size = int(git("cat-file", "-s", oid))
            if size > MAX_FILE:
                raise ValueError("Tracked file exceeds scan limit")
            data = git("cat-file", "blob", oid)
            matches = secret_matches(data)
            if matches:
                raise ValueError(f"Credential indicators in object {oid}: {', '.join(matches)}")
            scanned[oid] = (size, hashlib.sha256(data).digest())
        files[path] = (*scanned[oid], int(mode[-3:], 8))
    return files


def package_layout(tag, allowed):
    panel = {path: path for path in allowed if path.startswith("control-panel/")}
    monitor = {path: path for path in allowed if path.startswith("monitor/")}
    recovery = {
        path: path for path in allowed
        if path == "docs/07-RECOVERY.md" or path.startswith(("backup/", "recovery/"))
    }
    if tag.startswith("recovery-"):
        return {f"tx3-{tag}.tar.gz": recovery}
    legacy_suite = panel | monitor | recovery
    if tag == "panel-v1.2.1":
        return {f"tx3-suite-{tag}.tar.gz": legacy_suite}
    if tag == "panel-v1.2.2":
        embedded = {"control-panel/suite/" + path: source for path, source in legacy_suite.items()}
        return {f"tx3-control-{tag}.tar.gz": panel | embedded}
    if tuple(map(int, tag.removeprefix("panel-v").split("."))) >= (1, 4, 8):
        embedded = {"control-panel/suite/" + path: path for path in allowed}
        return {f"tx3-control-{tag}.tar.gz": panel | embedded}
    embedded = {"control-panel/modules/" + path: source for path, source in monitor.items()}
    return {
        f"tx3-control-{tag}.tar.gz": panel | embedded,
        f"tx3-suite-{tag}.tar.gz": {path: path for path in allowed if not path.startswith("armbian/ssh/")},
    }


def verify_archive(archive, expected):
    if archive.stat().st_size > MAX_ARCHIVE:
        raise ValueError("Release archive exceeds download limit")
    directories = {
        str(parent) for path in expected for parent in PurePosixPath(path).parents if str(parent) != "."
    }
    seen = set()
    found = set()
    expanded = 0
    with tarfile.open(archive, "r:gz") as bundle:
        for index, member in enumerate(bundle):
            path = member.name
            if index >= MAX_ENTRIES or path in seen:
                raise ValueError("Too many or duplicate archive entries")
            seen.add(path)
            if member.isdir() and path in directories and member.mode & ~0o775 == 0:
                continue
            if not member.isfile() or path not in expected:
                raise ValueError("Archive contains an entry outside its allowlist")
            expanded += member.size
            size, digest, mode = expected[path]
            if member.size != size or expanded > MAX_EXPANDED or member.mode != mode:
                raise ValueError("Archive file size or mode differs from its Git blob")
            with bundle.extractfile(member) as source:
                if hashlib.sha256(source.read(MAX_FILE + 1)).digest() != digest:
                    raise ValueError("Archive file content differs from its Git blob")
            found.add(path)
    if found != expected.keys():
        raise ValueError("Archive is missing required files")


def panel_patch_base(commit, tag, base):
    if not TAG.fullmatch(base) or not base.startswith("panel-v") or not tag.startswith("panel-v"):
        raise ValueError("Invalid base for Panel patch")
    base_version = tuple(map(int, base.removeprefix("panel-v").split(".")))
    target_version = tuple(map(int, tag.removeprefix("panel-v").split(".")))
    if not (1, 4, 8) <= base_version < target_version:
        return None
    ref = f"refs/tags/{base}"
    if git("show", f"{ref}:control-panel/VERSION").decode("ascii").strip() != base:
        raise ValueError("Patch base does not match its tag")
    if subprocess.run(["git", "merge-base", "--is-ancestor", ref, commit]).returncode != 0:
        return None
    changed = git("diff", "--no-renames", "--name-only", "-z", ref, commit).split(b"\0")
    if any(path and not path.startswith(b"control-panel/") for path in changed):
        return None
    return ref


def write_panel_patch(commit, tag, base, destination):
    if not panel_patch_base(commit, tag, base):
        return None
    name = f"tx3-patch-{base}-to-{tag}.tar.gz"
    marker = (base + "\n").encode("ascii")
    panel = git("-c", "tar.umask=0022", "archive", "--format=tar", commit, "control-panel/")
    with tarfile.open(fileobj=io.BytesIO(panel)) as source, tarfile.open(destination / name, "w:gz") as output:
        for member in source:
            output.addfile(member, source.extractfile(member) if member.isfile() else None)
        item = tarfile.TarInfo("control-panel/PATCH-BASE")
        item.mode = 0o644
        item.size = len(marker)
        output.addfile(item, io.BytesIO(marker))
    return name, (len(marker), hashlib.sha256(marker).digest(), 0o644)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("commit")
    parser.add_argument("tag")
    parser.add_argument("directory", type=Path)
    parser.add_argument("--patch-base")
    args = parser.parse_args()

    commit = git("rev-parse", "--verify", args.commit + "^{commit}").decode("ascii").strip()
    if not TAG.fullmatch(args.tag):
        raise ValueError("Invalid release tag")
    version_path = "recovery/VERSION" if args.tag.startswith("recovery-") else "control-panel/VERSION"
    if git("show", f"{commit}:{version_path}").decode("ascii").strip() != args.tag:
        raise ValueError("Release tag differs from its source version")
    files = source_inventory(commit)
    required = set()
    optional = set()
    for entry in MANIFEST.read_text().splitlines():
        if entry.startswith("?"):
            optional.add(entry[1:])
        elif entry:
            required.add(entry)
    if not required <= files.keys():
        raise ValueError("Required source files are missing")
    packages = package_layout(args.tag, required | (optional & files.keys()))
    expected = {
        archive: {path: files[source] for path, source in paths.items()}
        for archive, paths in packages.items()
    }
    if args.patch_base:
        patch = write_panel_patch(commit, args.tag, args.patch_base, args.directory)
        if patch:
            name, marker = patch
            expected[name] = {path: info for path, info in files.items() if path.startswith("control-panel/")}
            expected[name]["control-panel/PATCH-BASE"] = marker
    if {path.name for path in args.directory.glob("*.tar.gz")} != expected.keys():
        raise ValueError("Release output contains an unexpected archive set")
    for archive, paths in expected.items():
        verify_archive(args.directory / archive, paths)
        print(f"Validated {archive} ({len(paths)} files)")
    print(f"Scanned {len(files)} tracked files for credential indicators")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, tarfile.TarError, subprocess.CalledProcessError) as error:
        raise SystemExit(f"Release validation failed: {error}") from None
