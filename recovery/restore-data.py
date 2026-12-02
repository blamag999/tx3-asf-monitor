"""Apply explicitly managed data from private, verified staging."""

import argparse
import grp
import json
import os
from pathlib import Path
import pwd
import shutil
import stat
import subprocess
import tempfile

DATA = {
    "opt/asf/config": (0o700, 0o600),
    "etc/tx3-asf-monitor": (0o700, 0o600),
    "var/lib/private/tx3-asf-monitor": (0o700, 0o600),
    "etc/tx3-panel": (0o700, 0o600),
    "etc/tx3-panel-lan": (0o750, 0o640),
    "etc/tx3-panel-adguard": (0o750, 0o640),
}
PUBLIC_LAN = {"config.json", "server.key", "server.crt"}
PANEL_ADGUARD = {"adguard.json"}
UNITS = {
    "asf.service", "tx3-asf-monitor.timer", "tx3-asf-monitor.service",
    "tx3-panel.service", "tx3-panel-helper.socket", "tx3-panel-helper@.service",
    "tx3-backup.service", "tx3-backup.timer", "tx3-backup-queue.service", "tx3-backup-queue.timer",
}
MANAGED_STARTUP = {"asf.service", "tx3-panel.service", "tx3-asf-monitor.timer",
                   "tx3-backup.timer", "tx3-backup-queue.timer"}


def ensure_directory(path):
    if path == Path("/"):
        return
    ensure_directory(path.parent)
    try:
        path.mkdir(mode=0o700)
    except FileExistsError:
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError(f"Expected a real directory: {path}")


def put(source, target, mode, uid=0, gid=0):
    ensure_directory(target.parent)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"Unexpected restore target: {target}")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        try:
            with source.open("rb") as data:
                shutil.copyfileobj(data, stream)
            os.fchown(stream.fileno(), uid, gid)
            os.fchmod(stream.fileno(), mode)
            stream.flush()
            os.fsync(stream.fileno())
            temporary.replace(target)
        finally:
            temporary.unlink(missing_ok=True)


def apply_data(stage, user, group):
    for name, (directory_mode, file_mode) in DATA.items():
        source = stage / name
        if not source.is_dir():
            continue
        uid = pwd.getpwnam(user).pw_uid if name == "opt/asf/config" else 0
        gid = grp.getgrnam(group).gr_gid if uid else 0
        if name in ("etc/tx3-panel-lan", "etc/tx3-panel-adguard"):
            gid = grp.getgrnam("tx3-panel").gr_gid
        for directory in [source, *(path for path in source.rglob("*") if path.is_dir())]:
            target = Path("/") / directory.relative_to(stage)
            ensure_directory(target)
            os.chown(target, uid, gid)
            target.chmod(directory_mode)
        for path in source.rglob("*"):
            if path.is_file():
                mode = file_mode
                file_gid = gid
                if name == "etc/tx3-panel-lan" and path.name not in PUBLIC_LAN:
                    mode, file_gid = 0o600, 0
                elif name == "etc/tx3-panel-adguard" and path.name not in PANEL_ADGUARD:
                    mode, file_gid = 0o600, 0
                put(path, Path("/") / path.relative_to(stage), mode, uid, file_gid)
    for name in ("collector.py", "asf.py", "metrics.py"):
        path = stage / "opt/tx3-asf-monitor" / name
        if path.is_file():
            put(path, Path("/") / path.relative_to(stage), 0o644)
    asf_unit = Path("etc/systemd/system/asf.service")
    put(stage / asf_unit, Path("/") / asf_unit, 0o644)
    for unit in ("tx3-asf-monitor.timer", "tx3-backup.timer"):
        path = Path("etc/systemd/system") / unit
        if (stage / path).is_file():
            put(stage / path, Path("/") / path, 0o644)
    for unit in UNITS:
        for path in (stage / "etc/systemd/system" / (unit + ".d")).glob("*.conf"):
            put(path, Path("/") / path.relative_to(stage), 0o644)


def restore_enablement(stage):
    manifest_path = stage / ".tx3/manifest.json"
    manifest = json.loads(manifest_path.read_text()) if manifest_path.is_file() else {}
    units = manifest.get("units", {})
    for unit in sorted(MANAGED_STARTUP):
        state = units.get(unit, {}).get("UnitFileState")
        if state in ("masked", "masked-runtime"):
            subprocess.run(["systemctl", "stop", unit], check=True)
            flags = ["--runtime"] if state.endswith("-runtime") else []
            path = Path("/etc/systemd/system") / unit
            if not flags and path.is_file() and not path.is_symlink():
                # A persistent mask must take the place of the local unit.
                path.rename(path.with_suffix(path.suffix + ".recovery-unmasked"))
            subprocess.run(["systemctl", *flags, "mask", unit], check=True)
        elif state in ("disabled", "static", "indirect"):
            if unit.endswith(".timer"):
                subprocess.run(["systemctl", "stop", unit], check=True)
            if state == "disabled":
                subprocess.run(["systemctl", "disable", unit], check=True)
        elif state == "enabled-runtime":
            subprocess.run(["systemctl", "--runtime", "enable", unit], check=True)
        else:
            flags = ["--now"] if unit.endswith(".timer") else []
            subprocess.run(["systemctl", *flags, "enable", unit], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("user")
    parser.add_argument("group")
    parser.add_argument("--enablement", action="store_true")
    args = parser.parse_args()
    if args.enablement:
        restore_enablement(args.stage)
    else:
        apply_data(args.stage, args.user, args.group)


if __name__ == "__main__":
    main()
