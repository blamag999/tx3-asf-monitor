"""Apply explicitly managed data from private, verified staging."""

import argparse
import json
import os
from pathlib import Path
import shutil
import stat
import subprocess
import tempfile

try:
    import grp
    import pwd
except ImportError:  # Windows test environments
    grp = None
    pwd = None

DATA = {
    "opt/asf/config": (0o700, 0o600),
    "etc/tx3-asf-monitor": (0o700, 0o600),
    "var/lib/private/tx3-asf-monitor": (0o700, 0o600),
    "etc/tx3-panel": (0o700, 0o600),
    "etc/tx3-panel-lan": (0o750, 0o640),
    "etc/tx3-panel-adguard": (0o750, 0o640),
    "var/lib/vnstat": (0o755, 0o644),
    "opt/tx3-home-server": (0o755, 0o644),
    "etc/ssh/sshd_config.d": (0o755, 0o644),
    "etc/systemd/resolved.conf.d": (0o755, 0o644),
}
SINGLE_FILES = {
    "usr/local/sbin/tx3-adguard-firewall": 0o755,
    "etc/tx3-panel-release.pub": 0o644,
    "var/lib/tx3-panel-update/status.json": 0o644,
    "etc/hostname": 0o644,
    "etc/hosts": 0o644,
}
PUBLIC_LAN = {"config.json", "server.key", "server.crt"}
PANEL_ADGUARD = {"adguard.json"}
UNITS = {
    "asf.service", "tx3-asf-monitor.timer", "tx3-asf-monitor.service",
    "tx3-panel.service", "tx3-panel-helper.socket", "tx3-panel-helper@.service",
    "tx3-backup.service", "tx3-backup.timer", "tx3-backup-queue.service", "tx3-backup-queue.timer",
    "AdGuardHome.service", "tx3-adguard-firewall.service", "vnstat.service",
}
MANAGED_STARTUP = {
    "asf.service", "tx3-panel.service", "tx3-asf-monitor.timer",
    "tx3-backup.timer", "tx3-backup-queue.timer", "vnstat.service",
}


def _resolve_uid(name, default=0):
    if pwd is None:
        return default
    try:
        return pwd.getpwnam(name).pw_uid
    except KeyError:
        return default


def _resolve_gid(name, default=0):
    if grp is None:
        return default
    try:
        return grp.getgrnam(name).gr_gid
    except KeyError:
        return default


def _chown_if_supported(path_or_fd, uid, gid):
    if hasattr(os, "chown"):
        try:
            if isinstance(path_or_fd, int):
                os.fchown(path_or_fd, uid, gid)
            else:
                os.chown(path_or_fd, uid, gid)
        except OSError:
            pass


def ensure_directory(path, mode=0o755, root=Path("/")):
    if path == root or path == path.parent:
        return
    ensure_directory(path.parent, mode=mode, root=root)
    try:
        path.mkdir(mode=mode)
    except FileExistsError:
        if not stat.S_ISDIR(path.lstat().st_mode):
            raise ValueError(f"Expected a real directory: {path}")


def put(source, target, mode, uid=0, gid=0, root=Path("/")):
    ensure_directory(target.parent, mode=0o755, root=root)
    if target.is_symlink() or (target.exists() and not target.is_file()):
        raise ValueError(f"Unexpected restore target: {target}")
    with tempfile.NamedTemporaryFile(dir=target.parent, delete=False) as stream:
        temporary = Path(stream.name)
        closed = False
        try:
            with source.open("rb") as data:
                shutil.copyfileobj(data, stream)
            _chown_if_supported(stream.fileno(), uid, gid)
            if hasattr(os, "fchmod"):
                os.fchmod(stream.fileno(), mode)
            stream.flush()
            os.fsync(stream.fileno())
            stream.close()
            closed = True
            if not hasattr(os, "fchmod"):
                temporary.chmod(mode)
            temporary.replace(target)
        finally:
            if not closed:
                stream.close()
            temporary.unlink(missing_ok=True)


def apply_data(stage, user, group, root=Path("/")):
    for name, (directory_mode, file_mode) in DATA.items():
        source = stage / name
        if not source.is_dir():
            continue
        uid, gid = 0, 0
        if name == "opt/asf/config":
            uid = _resolve_uid(user, 0)
            gid = _resolve_gid(group, 0) if uid else 0
        elif name in ("etc/tx3-panel-lan", "etc/tx3-panel-adguard"):
            gid = _resolve_gid("tx3-panel", 0)
        elif name == "var/lib/vnstat":
            uid = _resolve_uid("vnstat", 0)
            gid = _resolve_gid("vnstat", 0)

        for directory in [source, *(path for path in source.rglob("*") if path.is_dir())]:
            target = root / directory.relative_to(stage)
            ensure_directory(target, mode=directory_mode, root=root)
            _chown_if_supported(target, uid, gid)
            target.chmod(directory_mode)
        for path in source.rglob("*"):
            if path.is_file() and not path.is_symlink():
                mode = file_mode
                file_gid = gid
                if name == "etc/tx3-panel-lan" and path.name not in PUBLIC_LAN:
                    mode, file_gid = 0o600, 0
                elif name == "etc/tx3-panel-adguard" and path.name not in PANEL_ADGUARD:
                    mode, file_gid = 0o600, 0
                elif name == "opt/tx3-home-server":
                    if path.stat().st_mode & 0o111:
                        mode = 0o755
                put(path, root / path.relative_to(stage), mode, uid, file_gid, root=root)

    for rel, mode in SINGLE_FILES.items():
        src = stage / rel
        if src.is_file() and not src.is_symlink():
            put(src, root / rel, mode, 0, 0, root=root)

    auth_keys = stage / "home/hung/.ssh/authorized_keys"
    if auth_keys.is_file() and not auth_keys.is_symlink():
        hung_uid = _resolve_uid("hung", 0)
        hung_gid = _resolve_gid("hung", 0)
        ssh_dir = root / "home/hung/.ssh"
        ensure_directory(ssh_dir, mode=0o700, root=root)
        _chown_if_supported(ssh_dir, hung_uid, hung_gid)
        ssh_dir.chmod(0o700)
        put(auth_keys, root / "home/hung/.ssh/authorized_keys", 0o600, hung_uid, hung_gid, root=root)

    for name in ("collector.py", "asf.py", "metrics.py"):
        path = stage / "opt/tx3-asf-monitor" / name
        if path.is_file():
            put(path, root / path.relative_to(stage), 0o644, root=root)

    asf_unit = Path("etc/systemd/system/asf.service")
    if (stage / asf_unit).is_file():
        put(stage / asf_unit, root / asf_unit, 0o644, root=root)

    for unit in ("tx3-asf-monitor.timer", "tx3-backup.timer"):
        path = Path("etc/systemd/system") / unit
        if (stage / path).is_file():
            put(stage / path, root / path, 0o644, root=root)

    for unit in UNITS:
        for path in (stage / "etc/systemd/system" / (unit + ".d")).glob("*.conf"):
            if path.is_file() and not path.is_symlink():
                put(path, root / path.relative_to(stage), 0o644, root=root)


def restore_enablement(stage):
    manifest_path = stage / ".tx3/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    units = manifest.get("units", {})
    for unit in sorted(MANAGED_STARTUP):
        unit_file = Path("/etc/systemd/system") / unit
        lib_unit_file = Path("/lib/systemd/system") / unit
        if not unit_file.exists() and not lib_unit_file.exists() and unit not in units:
            continue
        state = units.get(unit, {}).get("UnitFileState")
        if state in ("masked", "masked-runtime"):
            subprocess.run(["systemctl", "stop", unit], check=True)
            flags = ["--runtime"] if state.endswith("-runtime") else []
            if not flags and unit_file.is_file() and not unit_file.is_symlink():
                # A persistent mask must take the place of the local unit.
                unit_file.rename(unit_file.with_suffix(unit_file.suffix + ".recovery-unmasked"))
            subprocess.run(["systemctl", *flags, "mask", unit], check=True)
        elif state in ("disabled", "static", "indirect"):
            if unit.endswith(".timer"):
                subprocess.run(["systemctl", "stop", unit], check=True)
            if state == "disabled":
                subprocess.run(["systemctl", "disable", unit], check=True)
        elif state == "enabled-runtime":
            subprocess.run(["systemctl", "--runtime", "enable", unit], check=True)
        else:
            if unit_file.exists() or lib_unit_file.exists():
                flags = ["--now"] if unit.endswith(".timer") else []
                subprocess.run(["systemctl", *flags, "enable", unit], check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("stage", type=Path)
    parser.add_argument("user")
    parser.add_argument("group")
    parser.add_argument("--enablement", action="store_true")
    parser.add_argument("--root", type=Path, default=Path("/"))
    args = parser.parse_args()
    if args.enablement:
        restore_enablement(args.stage)
    else:
        apply_data(args.stage, args.user, args.group, root=args.root)


if __name__ == "__main__":
    main()
