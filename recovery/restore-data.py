"""Apply explicitly managed data from private, verified staging."""

import argparse
import json
import os
import re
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
    "etc/tx3-panel-adguard": (0o750, 0o640),
    "var/lib/vnstat": (0o755, 0o644),
}
SINGLE_FILES = {
    "var/lib/tx3-panel-update/status.json": 0o644,
    "var/lib/tx3-panel/modules.json": 0o600,
    "etc/tx3-backup/baseline.env": 0o600,
    "etc/tx3-backup/encryption.json": 0o600,
    "etc/tx3-backup/recovery-key.meta.json": 0o600,
    "etc/systemd/journald.conf.d/99-tx3-persistent.conf": 0o644,
    "etc/systemd/journald.conf.d/99-tx3-logging.conf": 0o644,
    "etc/tmpfiles.d/journal-nocow.conf": 0o644,
    "etc/hostname": 0o644,
    "etc/hosts": 0o644,
}
PANEL_ADGUARD = {"adguard.json"}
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
        elif name == "etc/tx3-panel-adguard":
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
                if name == "etc/tx3-panel-adguard" and path.name not in PANEL_ADGUARD:
                    continue
                if name == "etc/tx3-asf-monitor" and path.name == "config.json" and root == Path("/"):
                    config = json.loads(path.read_text())
                    try:
                        route = subprocess.run(["ip", "-j", "-4", "route", "get", "1.1.1.1"],
                                               capture_output=True, text=True)
                        if route.returncode == 0:
                            dev = json.loads(route.stdout)[0]["dev"]
                            if isinstance(dev, str) and re.fullmatch(r"[A-Za-z0-9_.-]+", dev):
                                config["interface"] = dev
                    except (OSError, ValueError, IndexError, KeyError, TypeError):
                        pass
                    with tempfile.NamedTemporaryFile(mode="w") as adjusted:
                        json.dump(config, adjusted)
                        adjusted.flush()
                        put(Path(adjusted.name), root / path.relative_to(stage), mode, uid, file_gid, root=root)
                else:
                    put(path, root / path.relative_to(stage), mode, uid, file_gid, root=root)

    for rel, mode in SINGLE_FILES.items():
        src = stage / rel
        if src.is_file() and not src.is_symlink():
            if rel == "var/lib/tx3-panel/modules.json":
                if src.stat().st_size > 65536:
                    raise ValueError("Oversized module preferences")
                config = json.loads(src.read_text())
                if not isinstance(config, dict) or config.get("schema") != 1:
                    raise ValueError("Unsupported module preferences")
                put(src, root / rel, mode, _resolve_uid("tx3-panel", 0),
                    _resolve_gid("tx3-panel", 0), root=root)
            else:
                put(src, root / rel, mode, 0, 0, root=root)


def validate_data(stage):
    """Inspect managed config and identity before changing any services."""
    config = stage / "etc/tx3-asf-monitor/config.json"
    if not config.is_file() or config.stat().st_size > 1024 * 1024:
        raise ValueError("Monitor configuration is missing or oversized")
    monitor = json.loads(config.read_text())
    if not isinstance(monitor, dict) or any(
        name in monitor and not isinstance(monitor[name], str)
        for name in ("device", "interface", "url", "secret", "ipc_password")
    ):
        raise ValueError("Invalid Monitor configuration")
    asf = stage / "opt/asf/config"
    if not asf.is_dir():
        raise ValueError("ASF configuration directory is missing")
    for path in asf.glob("*.json"):
        if path.stat().st_size > 1024 * 1024 or not isinstance(json.loads(path.read_text(encoding="utf-8-sig")), dict):
            raise ValueError("Invalid ASF configuration")
    panel = stage / "etc/tx3-panel-adguard/adguard.json"
    if panel.is_file() and (panel.stat().st_size > 1024 * 1024 or not isinstance(json.loads(panel.read_text()), dict)):
        raise ValueError("Invalid Panel AdGuard configuration")
    hostname = stage / "etc/hostname"
    if hostname.is_file() and (
        hostname.stat().st_size > 254
        or not re.fullmatch(r"[A-Za-z0-9](?:[A-Za-z0-9.-]{0,251}[A-Za-z0-9])?\n?", hostname.read_text())
    ):
        raise ValueError("Invalid restored hostname")
    hosts = stage / "etc/hosts"
    if hosts.is_file():
        if hosts.stat().st_size > 1024 * 1024 or "\x00" in hosts.read_text():
            raise ValueError("Invalid restored hosts file")



def restore_enablement(stage, backup_ready=False):
    manifest_path = stage / ".tx3/manifest.json"
    manifest = json.loads(manifest_path.read_text(encoding="utf-8")) if manifest_path.is_file() else {}
    units = manifest.get("units", {})
    for unit in sorted(MANAGED_STARTUP):
        if unit.startswith("tx3-backup") and not backup_ready:
            continue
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
    parser.add_argument("--validate", action="store_true")
    parser.add_argument("--backup-ready", action="store_true")
    parser.add_argument("--root", type=Path, default=Path("/"))
    args = parser.parse_args()
    if args.validate:
        try:
            validate_data(args.stage)
        except (ValueError, OSError, TypeError, UnicodeError):
            parser.exit(1, "Restored data or host identity failed preflight validation\n")
    elif args.enablement:
        restore_enablement(args.stage, args.backup_ready)
    else:
        apply_data(args.stage, args.user, args.group, root=args.root)


if __name__ == "__main__":
    main()
