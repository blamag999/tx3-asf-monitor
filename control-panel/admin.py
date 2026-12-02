"""Fixed TX3 administration operations and bounded read-only inventory."""
import json
import re
import subprocess
import time
from pathlib import Path

from update import key_ready, version

SYSTEMCTL = "/usr/bin/systemctl"
RUN = "/usr/bin/systemd-run"
APT = "/usr/bin/apt-get"
DPKG = "/usr/bin/dpkg"
MANAGED = ("asf.service", "tx3-asf-monitor.timer")
OPERATIONS = ("start", "stop", "restart", "enable", "disable")
ARCHIVE = re.compile(r"tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz")
PACKAGES = ("htop", "tree", "ncdu")
CONFIRMED = {"service", "hostname", "timezone", "ntp", "package-install",
             "package-remove", "backup", "backup-sync", "journal-clean", "update-install"}


def query(command, limit=200, fallback=None):
    if fallback is None:
        fallback = []
    try:
        result = subprocess.run(command, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=4, env={"LC_ALL": "C"})
        return result.stdout.decode(errors="replace").splitlines()[:limit] if result.returncode == 0 else fallback
    except (OSError, subprocess.SubprocessError):
        return fallback


def systemd_clock(unit, kind, *names):
    path = "/org/freedesktop/systemd1/unit/" + unit.replace("-", "_2d").replace(".", "_2e")
    values = query(["/usr/bin/busctl", "get-property", "org.freedesktop.systemd1", path,
                    f"org.freedesktop.systemd1.{kind}", *names], len(names))
    result = {}
    for name, value in zip(names, values):
        match = re.fullmatch(r"t ([0-9]+)", value)
        if match:
            result[name] = int(match[1]) / 1_000_000
    return result


def timer_next(fields, now, monotonic):
    realtime = fields.get("NextElapseUSecRealtime", 0)
    relative = fields.get("NextElapseUSecMonotonic", 0)
    candidates = [value for value in (realtime, now + relative - monotonic)
                  if now <= value < 253402300800]
    return round(min(candidates)) if candidates else None


def backup_run(fields, finished):
    if fields.get("ActiveState") in ("activating", "active", "deactivating"):
        return {"state": "running", "at": None}
    if fields.get("Result") == "success" and fields.get("ExecMainStatus") == "0" and finished:
        return {"state": "saved", "at": round(finished)}
    if fields.get("Result") not in (None, "", "success") or fields.get("ExecMainStatus") not in (None, "", "0"):
        return {"state": "failed", "at": round(finished) if finished else None}
    return {"state": "unknown", "at": None}


def dashboard_activity(states):
    now = time.time()
    monotonic = time.monotonic()
    schedules = {}
    for unit in ("tx3-asf-monitor.timer", "tx3-backup.timer"):
        if states.get(unit) == "active":
            fields = systemd_clock(unit, "Timer", "NextElapseUSecRealtime", "NextElapseUSecMonotonic")
            schedules[unit] = timer_next(fields, now, monotonic)
    unit = "tx3-backup.service"
    lines = query([SYSTEMCTL, "show", unit, "-p", "ActiveState", "-p", "Result", "-p", "ExecMainStatus"])
    fields = dict(line.split("=", 1) for line in lines if "=" in line)
    finished = (systemd_clock(unit, "Service", "ExecMainExitTimestamp").get("ExecMainExitTimestamp")
                if fields else None)
    # /etc/localtime is authoritative on the host; the same timezone is used by systemd.
    zone = Path("/etc/localtime").resolve().as_posix().partition("/zoneinfo/")[2]
    return {"schedules": schedules, "backup": backup_run(fields, finished), "timezone": zone or None}


def inventory():
    units = query([SYSTEMCTL, "list-unit-files", "--type=service,timer", "--no-legend", "--no-pager"])
    loaded = query([SYSTEMCTL, "list-units", "--all", "--type=service,timer", "--no-legend",
                    "--no-pager", "--plain"])
    unit_state = {row.split()[0]: row.split()[2] for row in loaded if len(row.split()) >= 3}
    enabled = {row.split()[0]: row.split()[1] for row in units if len(row.split()) >= 2}
    for unit in MANAGED:
        if unit not in enabled or unit not in unit_state:
            fields = dict(item.split("=", 1) for item in query(
                [SYSTEMCTL, "show", unit, "-p", "UnitFileState", "-p", "ActiveState"]) if "=" in item)
            enabled[unit] = fields.get("UnitFileState", "unknown")
            unit_state[unit] = fields.get("ActiveState", "unknown")
    time_fields = query(["/usr/bin/timedatectl", "show", "-p", "Timezone", "-p", "NTP", "-p", "NTPSynchronized"])
    tailscale = query([SYSTEMCTL, "show", "-p", "ActiveState", "--value", "tailscaled.service"], 1)
    policy = Path("/sys/devices/system/cpu/cpufreq")
    hardware = []
    for item in sorted(policy.glob("policy*")):
        try:
            governor = (item / "scaling_governor").read_text().strip()
            frequency = int((item / "scaling_cur_freq").read_text()) // 1000
            hardware.append({"policy": item.name, "governor": governor, "mhz": frequency})
        except (OSError, ValueError):
            continue
    packages = {}
    for package in PACKAGES:
        info = query(["/usr/bin/dpkg-query", "-W", "-f=${db:Status-Abbrev} ${Version}", package], 1)
        packages[package] = info[0][3:].strip() if info and info[0].startswith("ii ") else None
    return {
        "units": [{"unit": unit, "enabled": state, "active": unit_state.get(unit),
                   "managed": unit in MANAGED} for unit, state in sorted(enabled.items())],
        "time": dict(line.split("=", 1) for line in time_fields if "=" in line),
        "tailscale": tailscale[0] if tailscale else None,
        "hardware": hardware, "packages": packages,
        "failed": query([SYSTEMCTL, "list-units", "--state=failed", "--no-pager", "--no-legend", "--plain"], 25, fallback=False),
    }


def validate(payload):
    action = payload.get("action")
    if not isinstance(action, str):
        raise ValueError("invalid action")
    fields = {"action"}
    if action in CONFIRMED:
        fields.add("confirm")
        if payload.get("confirm") is not True:
            raise ValueError("confirmation required")
    args = payload.get("args", {})
    if action in {"service", "hostname", "timezone", "ntp", "package-plan", "package-install", "package-remove", "update-install"}:
        fields.add("args")
    if set(payload) != fields or not isinstance(args, dict):
        raise ValueError("unexpected fields")
    if action == "update-install":
        if set(args) != {"tag"}:
            raise ValueError("invalid update request")
        version(args["tag"])
        return [RUN, "--quiet", "--collect", "--on-active=3s", "--unit=tx3-panel-online-update",
                "--property=RuntimeMaxSec=5min", "/usr/bin/python3", "-B",
                "/opt/tx3-panel/update.py", args["tag"]], 12
    if action == "service":
        if set(args) != {"unit", "operation"} or args["unit"] not in MANAGED or args["operation"] not in OPERATIONS:
            raise ValueError("unsupported service operation")
        return [SYSTEMCTL, args["operation"], args["unit"]], 90
    if action == "hostname":
        value = args.get("value")
        if set(args) != {"value"} or not isinstance(value, str) or not re.fullmatch(
            r"[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?", value
        ):
            raise ValueError("invalid hostname")
        return ["/usr/bin/hostnamectl", "set-hostname", value], 12
    if action == "timezone":
        value = args.get("value")
        if set(args) != {"value"} or not isinstance(value, str) or not re.fullmatch(
            r"(?:[A-Za-z0-9_+-]+/)*[A-Za-z0-9_+-]+", value
        ) or not (Path("/usr/share/zoneinfo") / value).is_file():
            raise ValueError("invalid timezone")
        return ["/usr/bin/timedatectl", "set-timezone", value], 12
    if action == "ntp":
        if set(args) != {"value"} or type(args["value"]) is not bool:
            raise ValueError("invalid NTP setting")
        return ["/usr/bin/timedatectl", "set-ntp", "true" if args["value"] else "false"], 12
    if action.startswith("package-"):
        operation = args.get("operation")
        package = args.get("package")
        required = {"package", "operation"} if action == "package-plan" else {"package"}
        if set(args) != required or package not in PACKAGES or (
            action == "package-plan" and operation not in ("install", "remove")
        ) or action not in ("package-plan", "package-install", "package-remove"):
            raise ValueError("unsupported package operation")
        operation = operation if action == "package-plan" else action.removeprefix("package-")
        return [APT, "-s", "--no-install-recommends", operation, package], 60
    if action == "journal-usage":
        return ["/usr/bin/journalctl", "--disk-usage", "--no-pager"], 8
    if action == "journal-clean":
        return [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-journal-clean",
                "--property=RuntimeMaxSec=80s", "/usr/bin/journalctl", "--vacuum-time=30d"], 90
    if action == "backup-inventory":
        return [], 0
    if action == "backup":
        return [SYSTEMCTL, "start", "tx3-backup.service"], 1850
    if action in ("backup-sync", "backup-verify"):
        mode = action.removeprefix("backup-")
        return [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-backup-" + mode,
                "--property=RuntimeMaxSec=30min", "/opt/tx3-backup/backup.sh", mode], 1850
    raise ValueError("unknown action")


def execute(payload):
    action = payload["action"]
    command, timeout = validate(payload)
    if action == "update-install" and not key_ready():
        raise ValueError("missing release verification key")
    if action == "journal-usage":
        result = subprocess.run(command, env={"LC_ALL": "C"}, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=timeout, check=True)
        usage = re.fullmatch(rb"Archived and active journals take up ([0-9.]+[BKMGTPE]?) in the file system\.\n",
                             result.stdout)
        if not usage:
            raise ValueError("unexpected response")
        return {"usage": usage[1].decode("ascii")}
    if action == "backup-inventory":
        backup_dir = Path("/var/backups/tx3")
        local = sorted(item.name for item in backup_dir.glob("tx3-*.tar.gz")
                       if ARCHIVE.fullmatch(item.name) and item.is_file() and not item.is_symlink())
        rclone_state = "unconfigured"
        try:
            result = json.loads((backup_dir / "rclone-recovery.json").read_text())
            if result["state"] in ("unconfigured", "verified", "failed"):
                rclone_state = result["state"]
        except (OSError, ValueError, KeyError, TypeError):
            pass
        try:
            with (backup_dir / "status.json").open(encoding="utf-8") as report:
                status = json.loads(report.read(65536))
        except FileNotFoundError:
            return {"local": local[-30:], "cloud": [], "cloud_known": False, "rclone_recovery": rclone_state}
        cloud = status["cloud"]
        if not isinstance(cloud, list) or not all(
            isinstance(name, str) and ARCHIVE.fullmatch(name) for name in cloud
        ):
            raise ValueError("invalid cached backup inventory")
        return {"local": local[-30:], "cloud": sorted(cloud)[-30:], "cloud_known": True, "rclone_recovery": rclone_state}
    if action.startswith("package-"):
        result = subprocess.run(command, env={"LC_ALL": "C"}, stdout=subprocess.PIPE,
                                stderr=subprocess.DEVNULL, timeout=timeout, check=True)
        changes = re.findall(r"^(Inst|Remv) ([A-Za-z0-9.+:-]+)([^\n]*)", result.stdout.decode(), re.M)
        operation, package = command[-2:]
        allowed = (all(kind == "Inst" and not details.lstrip().startswith("[")
                       for kind, _, details in changes) if operation == "install" else
                   all(kind == "Remv" and name == package for kind, name, _ in changes))
        if action == "package-plan":
            return {"changes": [kind + " " + name for kind, name, _ in changes[:40]], "allowed": allowed}
        if not allowed:
            raise ValueError("package changes outside allowlist")
        if not changes:
            return {}
        package_command = ([APT, "--no-install-recommends", "--no-remove", "--no-upgrade", "-y", "install", package]
                           if operation == "install" else [DPKG, "--remove", package])
        command = [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-packages",
                   "--property=RuntimeMaxSec=5min", "--setenv=DEBIAN_FRONTEND=noninteractive", *package_command]
        timeout = 330
    subprocess.run(command, env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=timeout, check=True)
    return {}


def decode(line):
    payload = json.loads(line)
    if not isinstance(payload, dict):
        raise ValueError("expected object")
    return payload
