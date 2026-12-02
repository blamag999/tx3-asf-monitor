"""Maintain two verified copies of rclone.conf in an owner-only Drive folder."""

import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import subprocess
import tempfile
import urllib.request

REMOTE = "tx3recovery"
INDEX = "recovery.json"
OBJECT = re.compile(r"rclone-[0-9a-f]{64}\.conf")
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


def check_permissions(folder, token):
    if not re.fullmatch(r"[A-Za-z0-9_-]{10,}", folder):
        raise ValueError("Invalid Drive identifier")
    request = urllib.request.Request(
        DRIVE + folder + "/permissions?fields=nextPageToken,permissions(type,role,deleted)",
        headers={"Authorization": "Bearer " + token},
    )
    with urllib.request.urlopen(request, timeout=15) as response:
        data = json.loads(response.read(256 * 1024))
    permissions = data["permissions"]
    if (data.get("nextPageToken") or len(permissions) != 1
            or permissions[0].get("type") != "user"
            or permissions[0].get("role") != "owner"
            or permissions[0].get("deleted")):
        raise ValueError("Drive folder or file has additional permissions")


def synchronize(conf, work):
    location = private_folder(conf)
    if location is None:
        return "unconfigured"
    folder, token = location
    check_permissions(folder, token)
    remote = REMOTE + ":"
    entries = {}
    for item in json.loads(run_rclone(conf, "lsjson", remote)):
        name = item["Name"]
        if name != INDEX and not OBJECT.fullmatch(name):
            continue
        if item["IsDir"] or item["Path"] != name or name in entries:
            raise ValueError("Ambiguous recovery object")
        check_permissions(item["ID"], token)
        entries[name] = item["ID"]

    def read(name):
        return run_rclone(conf, "cat", remote + name)

    def write(path, name, immutable):
        option = "--immutable" if immutable else "--ignore-times"
        run_rclone(conf, "copyto", option, str(path), remote + name)
        if read(name) != path.read_bytes():
            raise ValueError("Uploaded recovery data differs from source")

    index = json.loads(read(INDEX)) if INDEX in entries else {}
    if set(index) - {"current", "previous"}:
        raise ValueError("Unexpected recovery index")
    for name in index.values():
        if not isinstance(name, str) or not OBJECT.fullmatch(name) or name not in entries:
            raise ValueError("Missing indexed recovery object")
        if hashlib.sha256(read(name)).hexdigest() != name[7:-5]:
            raise ValueError("Indexed recovery object failed verification")

    content = conf.read_bytes()
    name = "rclone-" + hashlib.sha256(content).hexdigest() + ".conf"
    current = index.get("current")
    if current == name:
        return "verified"
    with tempfile.TemporaryDirectory(prefix=".rclone-recovery-", dir=work) as directory:
        candidate = Path(directory) / "rclone.conf"
        candidate.write_bytes(content)
        write(candidate, name, immutable=True)
        if not immutable_object_private(conf, remote, folder, token, name):
            raise ValueError("Uploaded object could not be checked")
        updated = {"current": name}
        if current:
            updated["previous"] = current
        candidate.write_text(json.dumps(updated) + "\n")
        write(candidate, INDEX, immutable=False)
        if not immutable_object_private(conf, remote, folder, token, INDEX):
            raise ValueError("Recovery index could not be checked")
    previous = index.get("previous")
    if previous and previous not in updated.values():
        run_rclone(conf, "deletefile", remote + previous)
    return "verified"


def immutable_object_private(conf, remote, folder, token, name):
    check_permissions(folder, token)
    matches = [item for item in json.loads(run_rclone(conf, "lsjson", remote))
               if item["Name"] == name]
    if len(matches) != 1 or matches[0]["IsDir"] or matches[0]["Path"] != name:
        return False
    check_permissions(matches[0]["ID"], token)
    return True


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("conf", type=Path)
    parser.add_argument("backup_dir", type=Path)
    args = parser.parse_args()
    os.umask(0o077)
    try:
        state = synchronize(args.conf, args.backup_dir)
    except (ValueError, OSError, KeyError, TypeError, AttributeError, subprocess.SubprocessError):
        state = "failed"
    with tempfile.NamedTemporaryFile(mode="w", dir=args.backup_dir, delete=False) as stream:
        stream.write(json.dumps({"state": state}) + "\n")
    os.replace(stream.name, args.backup_dir / "rclone-recovery.json")
    return 1 if state == "failed" else 0


if __name__ == "__main__":
    raise SystemExit(main())
