"""GitHub release discovery and owner-authorized signed installation."""
import json
import os
import re
import shutil
import subprocess
import sys
import tarfile
import tempfile
import urllib.error
import urllib.request
from pathlib import Path, PurePosixPath
from urllib.parse import urlsplit

REPO = "blamag999/tx3-asf-monitor"
API = "https://api.github.com/repos/" + REPO + "/releases"
RELEASES = "https://github.com/" + REPO + "/releases"
KEY = Path("/etc/tx3-panel-release.pub")
STATUS = Path("/var/lib/tx3-panel-update/status.json")
ROOT = Path(__file__).parent
TAG = re.compile(r"panel-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})")
BRIDGE = "panel-v1.2.0"
UNIFIED = "panel-v1.4.8"
SUITE = "panel-v1.2.1"
SUITE_ROOTS = {"control-panel", "backup", "monitor", "recovery", "docs"}
LIMIT = 8 * 1024 * 1024
HOSTS = {"api.github.com", "github.com", "release-assets.githubusercontent.com", "objects.githubusercontent.com"}


class GitHubRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        check_url(newurl)
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def check_url(url):
    parsed = urlsplit(url)
    if (parsed.scheme != "https" or parsed.hostname not in HOSTS or parsed.username is not None
            or parsed.password is not None or parsed.port not in (None, 443)):
        raise ValueError("Unexpected GitHub download host")


def fetch(url, max_bytes):
    check_url(url)
    request = urllib.request.Request(url, headers={"User-Agent": "TX3-Control-Panel", "Accept": "*/*"})
    opener = urllib.request.build_opener(GitHubRedirect)
    with opener.open(request, timeout=8) as response:
        data = response.read(max_bytes + 1)
    if len(data) > max_bytes:
        raise ValueError("Release data exceeds limit")
    return data


def version(tag):
    match = TAG.fullmatch(tag) if isinstance(tag, str) else None
    if not match:
        raise ValueError("Invalid panel release tag")
    return tuple(map(int, match.groups()))


def installed():
    current = (ROOT / "VERSION").read_text().strip()
    version(current)
    return current


def key_ready():
    try:
        stat = KEY.lstat()
        return KEY.is_file() and not KEY.is_symlink() and stat.st_uid == 0 and not stat.st_mode & 0o022
    except OSError:
        return False


def release(tag=None, *, patch_from=None):
    path = "/latest" if tag is None else "/tags/" + tag
    data = json.loads(fetch(API + path, 256 * 1024))
    if not isinstance(data, dict) or data.get("draft") or data.get("prerelease"):
        raise ValueError("Expected a published stable release")
    found = data.get("tag_name")
    version(found)
    if tag is not None and found != tag:
        raise ValueError("Unexpected tag")
    filename = ("tx3-suite-" if found == SUITE else "tx3-control-") + found + ".tar.gz"
    assets = data.get("assets")
    if not isinstance(assets, list):
        raise ValueError("Missing release assets")
    names = {item["name"] for item in assets
             if isinstance(item, dict) and isinstance(item.get("name"), str)}
    if filename not in names or filename + ".sig" not in names:
        raise ValueError("Missing signed release package")
    if patch_from and version(found) > version(patch_from) >= version(UNIFIED):
        patch = f"tx3-patch-{patch_from}-to-{found}.tar.gz"
        if {patch, patch + ".sig"} <= names:
            return found, patch
    return found, filename


def last_update():
    try:
        data = json.loads(STATUS.read_text())
        version(data["tag"])
        if data["state"] in ("running", "failed", "installed"):
            return {"tag": data["tag"], "state": data["state"]}
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def rollback_version():
    try:
        previous = (ROOT / "rollback-version").read_text().strip()
        if version(previous) < version(installed()):
            return previous
    except (OSError, ValueError):
        pass
    return None


def rollback():
    previous = rollback_version()
    if os.geteuid() != 0 or previous is None:
        raise ValueError("No previous local installation is available")
    write_status(previous, "running")
    try:
        subprocess.run(["/usr/bin/timeout", "--signal=TERM", "180",
                        "/bin/bash", str(ROOT / "install.sh"), "--rollback"], check=True)
    except (OSError, subprocess.SubprocessError):
        write_status(previous, "failed")
        raise
    write_status(previous, "installed")


def update_info(*, check_github=True):
    state = {"installed": installed(), "latest": None, "enabled": key_ready(),
             "available": False, "rollback": rollback_version(), "release_url": RELEASES,
             "last": last_update(), "check": None}
    if not check_github:
        return state
    try:
        latest, _ = release()
        if version(state["installed"]) >= version(BRIDGE) and version(latest) <= version(SUITE):
            try:
                latest, _ = release(SUITE)
            except urllib.error.HTTPError as error:
                if error.code != 404:
                    raise
    except urllib.error.HTTPError as error:
        state["check"] = "unavailable" if error.code == 404 else "failed"
        return state
    except ValueError:
        state["check"] = "unavailable"
        return state
    except OSError:
        state["check"] = "failed"
        return state
    state["check"] = "ok"
    state["latest"] = latest
    state["available"] = version(latest) > version(state["installed"])
    state["release_url"] += "/tag/" + latest
    return state


def unpack(archive, target, suite=False):
    roots = SUITE_ROOTS if suite else {"control-panel"}
    expanded = 0
    files = set()
    with tarfile.open(archive, "r:gz") as bundle:
        for index, member in enumerate(bundle):
            name = PurePosixPath(member.name)
            if (index >= 500 or not name.parts or name.parts[0] not in roots
                    or ".." in name.parts or member.name.startswith("/")):
                raise ValueError("Unexpected release path")
            if member.isdir():
                continue
            expanded += member.size
            if (not member.isfile() or member.name in files or expanded > 16 * 1024 * 1024):
                raise ValueError("Unexpected release member")
            files.add(member.name)
            destination = target.joinpath(*name.parts)
            destination.parent.mkdir(parents=True, exist_ok=True)
            with bundle.extractfile(member) as source, destination.open("xb") as output:
                shutil.copyfileobj(source, output)
    return target / "control-panel"


def write_status(tag, state):
    STATUS.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=STATUS.parent, mode="w", delete=False) as output:
        json.dump({"tag": tag, "state": state}, output)
        os.fchmod(output.fileno(), 0o644)
    os.replace(output.name, STATUS)


def patch_base():
    try:
        current = installed()
        if (ROOT / "suite-version").read_text().strip() == current:
            return current
    except OSError:
        pass
    return None


def apply(tag):
    if os.geteuid() != 0 or not key_ready() or version(tag) <= version(installed()):
        raise ValueError("Update authorization or version check failed")
    if tag == SUITE and installed() != BRIDGE:
        raise ValueError("Install the bridge release before installing the suite")
    write_status(tag, "running")
    try:
        base = patch_base()
        _, filename = release(tag, patch_from=base) if base else release(tag)
        is_patch = filename.startswith("tx3-patch-")
        asset = RELEASES + "/download/" + tag + "/" + filename
        with tempfile.TemporaryDirectory(prefix="tx3-panel-release-") as temporary:
            target = Path(temporary)
            archive = target / filename
            signature = target / (filename + ".sig")
            archive.write_bytes(fetch(asset, LIMIT))
            signature.write_bytes(fetch(asset + ".sig", 16 * 1024))
            subprocess.run(["/usr/bin/openssl", "dgst", "-sha256", "-verify", str(KEY),
                            "-signature", str(signature), str(archive)], check=True, timeout=10)
            app = unpack(archive, target, suite=True) if tag == SUITE else unpack(archive, target)
            if (app / "VERSION").read_text().strip() != tag:
                raise ValueError("Signed version differs from release")
            if is_patch:
                if ((app / "PATCH-BASE").read_text().strip() != base
                        or patch_base() != base
                        or (app / "suite").exists()
                        or (app / "modules").exists()):
                    raise ValueError("Signed Panel patch does not match the installed suite")
            elif version(tag) >= version(UNIFIED):
                suite = app / "suite"
                if (not (suite / "recovery" / "install-suite.sh").is_file()
                        or (suite / "control-panel" / "VERSION").read_text().strip() != tag):
                    raise ValueError("Signed update is missing the matching TX3 suite")
            installer = target / "recovery" / "install-suite.sh" if tag == SUITE else app / "install.sh"
            subprocess.run(["/usr/bin/timeout", "--signal=TERM", "180",
                            "/bin/bash", str(installer)], check=True)
    except (OSError, ValueError, tarfile.TarError, subprocess.SubprocessError):
        write_status(tag, "failed")
        raise
    write_status(tag, "installed")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit("Expected one release tag")
    if sys.argv[1] == "--rollback":
        rollback()
    else:
        apply(sys.argv[1])
