"""Fixed TX3 administration operations and bounded read-only inventory."""
import configparser
import json
import os
import re
import secrets
import shutil
import socket
import subprocess
import tempfile
import time
from pathlib import Path

from update import key_ready, rollback_version, version
import maintenance as maint
import optimization_ops

SYSTEMCTL = "/usr/bin/systemctl"
RUN = "/usr/bin/systemd-run"
RCLONE = shutil.which("rclone") or "/usr/bin/rclone"
RCLONE_CONF = Path("/etc/tx3-backup/rclone.conf")
BACKUP_KEYS = Path("/etc/tx3-backup/passwords.json")
MANAGED = ("asf.service", "tx3-asf-monitor.timer")
OPERATIONS = ("start", "stop", "restart", "enable", "disable")
ARCHIVE = re.compile(r"tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(?:zip|tar\.gz)")
CONFIRMED = {"service", "hostname", "timezone", "ntp",
             "backup", "backup-sync", "journal-clean", "maintenance-run", "maintenance-toggle",
             "update-install", "update-rollback", "adguard-toggle", "adguard-protection", "rclone-save", "rclone-delete",
             "rclone-setup-recovery", "backup-password",
             "backup-encryption-enable", "backup-encryption-disable", "backup-password-rotate",
             "backup-password-delete", "backup-baseline-set", "backup-schedule-toggle",
             "backup-archive-delete", "backup-archive-stage",
             "recovery-key-export", "recovery-key-import", "recovery-key-sync",
             "optimization-apply", "optimization-rollback", "radio-toggle",
             "system-reboot", "system-shutdown"}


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
    if "tx3-backup.timer" not in states:
        return {"schedules": schedules, "backup": None, "timezone": None}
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
    return {
        "hostname": socket.gethostname(),
        "adguardTelemetry": Path("/etc/systemd/system/tx3-asf-monitor.service.d/adguard.conf").is_file(),
        "units": [{"unit": unit, "enabled": state, "active": unit_state.get(unit),
                   "managed": unit in MANAGED} for unit, state in sorted(enabled.items())],
        "time": dict(line.split("=", 1) for line in time_fields if "=" in line),
        "tailscale": tailscale[0] if tailscale else None,
        "hardware": hardware,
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
    if action in {"service", "hostname", "timezone", "ntp", "maintenance-toggle", "update-install",
                  "adguard-toggle", "adguard-protection", "rclone-save", "rclone-delete", "rclone-setup-recovery", "rclone-test",
                  "backup-password", "backup-encryption-enable", "backup-password-rotate",
                  "backup-password-delete", "backup-baseline-set", "backup-schedule-toggle",
             "backup-archive-delete", "backup-archive-stage",
                  "recovery-key-export", "recovery-key-import", "recovery-key-sync",
                  "optimization-apply", "optimization-rollback", "radio-toggle"}:
        fields.add("args")
    if set(payload) != fields or not isinstance(args, dict):
        raise ValueError("unexpected fields")
    if action == "adguard-toggle":
        if set(args) != {"value"} or type(args["value"]) is not bool:
            raise ValueError("invalid AdGuard toggle")
        return [RUN, "--quiet", "--wait", "--collect", "--property=RuntimeMaxSec=20s",
                "/usr/bin/python3", "-B", "/opt/tx3-panel/adguard_toggle.py",
                "on" if args["value"] else "off"], 25
    if action == "adguard-protection":
        if set(args) != {"value"} or type(args["value"]) is not bool:
            raise ValueError("invalid AdGuard protection setting")
        return [RUN, "--quiet", "--wait", "--collect", "--uid=tx3-panel",
                "--property=RuntimeMaxSec=10s", "--property=NoNewPrivileges=yes",
                "/usr/bin/python3", "-B", "/opt/tx3-panel/adguard.py",
                "on" if args["value"] else "off"], 12
    if action == "update-rollback":
        return [RUN, "--quiet", "--collect", "--on-active=3s", "--unit=tx3-panel-online-update",
                "--property=RuntimeMaxSec=5min", "/usr/bin/python3", "-B",
                "/opt/tx3-panel/update.py", "--rollback"], 12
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
    if action == "journal-usage":
        return ["/usr/bin/journalctl", "--disk-usage", "--no-pager"], 8
    if action == "journal-clean":
        return [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-journal-clean",
                "--property=RuntimeMaxSec=80s", "/usr/bin/journalctl", "--vacuum-time=30d"], 90
    if action == "backup-inventory":
        return [], 0
    if action == "backup-status":
        return [], 15
    if action == "optimization-status":
        return [], 15
    if action == "backup":
        return [SYSTEMCTL, "start", "tx3-backup.service"], 1850
    if action in ("backup-sync", "backup-verify"):
        mode = action.removeprefix("backup-")
        return [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-backup-" + mode,
                "--property=RuntimeMaxSec=30min", "/opt/tx3-backup/backup.sh", mode], 1850
    if action in ("maintenance-check", "maintenance-run"):
        return [], 120
    if action == "maintenance-toggle":
        if set(args) != {"value"} or type(args["value"]) is not bool:
            raise ValueError("invalid maintenance toggle")
        return [], 15
    if action == "rclone-list":
        return [], 5
    if action == "rclone-test":
        name = args.get("name", "")
        if set(args) != {"name"} or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
            raise ValueError("invalid remote name")
        return [RUN, "--quiet", "--wait", "--collect", "--property=RuntimeMaxSec=20s",
                RCLONE, "--config", str(RCLONE_CONF), "lsf", "--max-depth", "1", name + ":"], 25
    if action == "rclone-setup-recovery":
        folder_id = args.get("root_folder_id", "")
        if set(args) - {"root_folder_id"} or not isinstance(folder_id, str) or (
            folder_id and not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", folder_id)
        ):
            raise ValueError("invalid folder id")
        return [], 25
    if action == "rclone-save":
        name = args.get("name", "")
        rtype = args.get("type", "")
        folder_id = args.get("root_folder_id", "")
        target = args.get("remote", "")
        token = args.get("token", "")
        clone_from = args.get("clone_from", "")
        if set(args) - {"name", "type", "root_folder_id", "remote", "token", "clone_from"}:
            raise ValueError("unexpected rclone fields")
        if not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
            raise ValueError("invalid remote name")
        if rtype not in ("drive", "crypt"):
            raise ValueError("invalid remote type")
        if not isinstance(folder_id, str) or (folder_id and not re.fullmatch(r"[A-Za-z0-9_-]{10,128}", folder_id)):
            raise ValueError("invalid folder id")
        if not isinstance(target, str) or (target and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}:[A-Za-z0-9_./-]*", target)):
            raise ValueError("invalid crypt remote target")
        if not isinstance(token, str) or len(token) > 8192:
            raise ValueError("invalid token")
        if token.strip():
            parsed = json.loads(token)
            if not isinstance(parsed, dict):
                raise ValueError("token must be a JSON object")
        if not isinstance(clone_from, str) or (clone_from and not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", clone_from)):
            raise ValueError("invalid source remote")
        return [], 10
    if action == "rclone-delete":
        name = args.get("name", "")
        if set(args) != {"name"} or not isinstance(name, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", name):
            raise ValueError("invalid remote name")
        return [], 10
    if action == "backup-password":
        password = args.get("password", "")
        if set(args) != {"password"} or not isinstance(password, str):
            raise ValueError("invalid backup password")
        encoded = password.encode("utf-8")
        if not 8 <= len(encoded) <= 256 or any(b in encoded for b in (b"\0", b"\n", b"\r")):
            raise ValueError("Backup password must be 8-256 UTF-8 bytes without line breaks")
        return [], 10
    if action == "backup-encryption-enable":
        password = args.get("password")
        if set(args) - {"password"} or (password is not None and not isinstance(password, str)):
            raise ValueError("invalid encryption enable args")
        return [], 10
    if action == "backup-encryption-disable":
        return [], 10
    if action == "backup-password-rotate":
        password = args.get("password", "")
        if set(args) != {"password"} or not isinstance(password, str):
            raise ValueError("invalid backup password")
        return [], 10
    if action == "backup-password-delete":
        gen_id = args.get("generation_id", "")
        if set(args) != {"generation_id"} or not isinstance(gen_id, str) or not re.fullmatch(r"[0-9a-f]{32}", gen_id):
            raise ValueError("invalid generation id")
        return [], 10
    if action in {"backup-archive-delete", "backup-archive-stage"}:
        archive = args.get("archive")
        source = args.get("source", "local")
        expected = {"archive", "source"} if action == "backup-archive-stage" else {"archive"}
        if (set(args) != expected or source not in ("local", "cloud") or
                not isinstance(archive, str) or not ARCHIVE.fullmatch(archive)):
            raise ValueError("invalid archive")
        return [RUN, "--quiet", "--wait", "--collect", "--property=RuntimeMaxSec=15min",
                "/usr/bin/python3", "-B", "/opt/tx3-panel/backup_ops.py", action, archive, source], 910
    if action == "backup-baseline-set":
        archive = args.get("archive", "")
        if set(args) != {"archive"} or not isinstance(archive, str) or (archive and not ARCHIVE.fullmatch(archive)):
            raise ValueError("invalid baseline archive")
        return [], 10
    if action == "backup-schedule-toggle":
        if set(args) != {"value"} or type(args.get("value")) is not bool:
            raise ValueError("invalid backup schedule toggle")
        return [SYSTEMCTL, "enable" if args["value"] else "disable", "--now", "tx3-backup.timer"], 15
    if action == "recovery-key-export":
        rp = args.get("recovery_password", "")
        if set(args) != {"recovery_password"} or not isinstance(rp, str) or len(rp.encode("utf-8")) < 8:
            raise ValueError("Recovery password must be at least 8 bytes")
        return [], 15
    if action == "recovery-key-import":
        rp = args.get("recovery_password", "")
        env_b64 = args.get("envelope_b64", "")
        if set(args) != {"recovery_password", "envelope_b64"} or not isinstance(rp, str) or not isinstance(env_b64, str) or not env_b64:
            raise ValueError("invalid recovery key import")
        return [], 15
    if action == "recovery-key-sync":
        rp = args.get("recovery_password", "")
        remote = args.get("remote", "")
        if set(args) != {"recovery_password", "remote"} or not isinstance(rp, str) or not isinstance(remote, str) or not re.fullmatch(r"[A-Za-z0-9_-]{1,32}", remote):
            raise ValueError("invalid recovery key sync")
        return [], 90
    if action in ("optimization-apply", "optimization-rollback"):
        opt_id = args.get("id", "")
        if set(args) != {"id"} or opt_id not in optimization_ops.OPTIMIZATIONS:
            raise ValueError("invalid optimization id")
        return [], 25
    if action == "radio-toggle":
        radio_id = args.get("id", "")
        enabled = args.get("enabled")
        force = args.get("force", False)
        if set(args) - {"id", "enabled", "force"} or radio_id not in ("wifi", "bluetooth") or type(enabled) is not bool or type(force) is not bool:
            raise ValueError("invalid radio toggle")
        return [], 15
    if action == "system-reboot":
        return [RUN, "--quiet", "--collect", "--on-active=2s", SYSTEMCTL, "reboot"], 10
    if action == "system-shutdown":
        return [RUN, "--quiet", "--collect", "--on-active=2s", SYSTEMCTL, "poweroff"], 10
    raise ValueError("unknown action")


def execute(payload):
    action = payload["action"]
    command, timeout = validate(payload)
    if action == "update-rollback" and rollback_version() is None:
        raise ValueError("no previous local installation")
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
        local = sorted(item.name for item in backup_dir.glob("tx3-*")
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
    if action in ("maintenance-check", "maintenance-run"):
        # The helper is intentionally read-only. Delegate only this fixed command
        # to systemd, with the same privileges as the scheduled maintenance unit.
        mode = "check" if action == "maintenance-check" else "run"
        proc = subprocess.run(
            [RUN, "--quiet", "--wait", "--pipe", "--collect",
             "--property=RuntimeMaxSec=110s", "--property=Nice=19",
             "--property=IOSchedulingClass=idle", "/usr/bin/python3", "-B",
             "/opt/tx3-panel/maintenance.py", mode],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.PIPE,
            text=True, timeout=120)
        if not proc.stdout.strip():
            raise OSError("Maintenance service returned no result")
        result = json.loads(proc.stdout)
        if not isinstance(result, dict):
            raise ValueError("Invalid maintenance result")
        if proc.returncode != 0 or result.get("status") == "failed":
            raise OSError("Maintenance service failed; see system journal")
        return {"maintenance": result}
    if action == "maintenance-toggle":
        return {"maintenance": maint.toggle(payload["args"]["value"])}
    if action == "rclone-list":
        return rclone_summary()
    if action == "rclone-save":
        return rclone_save(payload["args"])
    if action == "rclone-delete":
        return rclone_delete(payload["args"])
    if action == "rclone-setup-recovery":
        return rclone_setup_recovery(payload["args"])
    if action == "backup-password":
        return backup_password_set(payload["args"])
    if action == "backup-status":
        import backup_ops
        return {"backup_status": backup_ops.backup_status()}
    if action == "optimization-status":
        return {"optimization": optimization_ops.optimization_status()}
    if action == "backup-encryption-enable":
        import backup_ops
        return {"encryption": backup_ops.enable_encryption(payload["args"].get("password")), "backup_status": backup_ops.backup_status()}
    if action == "backup-encryption-disable":
        import backup_ops
        return {"encryption": backup_ops.disable_encryption(), "backup_status": backup_ops.backup_status()}
    if action == "backup-password-rotate":
        import backup_ops
        return {"lifecycle": backup_ops.rotate_password(payload["args"]["password"]), "backup_status": backup_ops.backup_status()}
    if action == "backup-password-delete":
        import backup_ops
        generation = payload["args"]["generation_id"]
        eligible = any(item["id"] == generation and item["deletable"]
                       for item in backup_ops.backup_status()["lifecycle"]["generations"])
        if not eligible:
            raise ValueError("Password generation is protected")
        started = time.time()
        subprocess.run(
            [RUN, "--quiet", "--wait", "--collect", "--unit=tx3-panel-backup-key-audit",
             "--property=RuntimeMaxSec=15min", "/opt/tx3-backup/backup.sh", "verify"],
            check=True, timeout=910, stdin=subprocess.DEVNULL,
            stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
        )
        return {"deleted": backup_ops.delete_generation(generation, verified_after=started),
                "backup_status": backup_ops.backup_status()}
    if action == "backup-baseline-set":
        import backup_ops
        return {"baseline": backup_ops.set_baseline(payload["args"]["archive"]), "backup_status": backup_ops.backup_status()}
    if action == "backup-schedule-toggle":
        import backup_ops
        subprocess.run(command, check=True, timeout=timeout)
        return {"schedule": backup_ops._backup_timer_status(), "backup_status": backup_ops.backup_status()}
    if action == "recovery-key-export":
        import backup_ops
        return {"recovery_key": backup_ops.export_recovery_key(payload["args"]["recovery_password"])}
    if action == "recovery-key-import":
        import backup_ops
        return {"imported": backup_ops.import_recovery_key(payload["args"]["envelope_b64"], payload["args"]["recovery_password"]), "backup_status": backup_ops.backup_status()}
    if action == "recovery-key-sync":
        import backup_ops
        remote = payload["args"]["remote"]
        proc = subprocess.run(
            [RUN, "--quiet", "--wait", "--pipe", "--collect", "--property=RuntimeMaxSec=80s",
             "/usr/bin/python3", "-B", "-c",
             "import sys; sys.path.insert(0, '/opt/tx3-panel'); import backup_ops, json; print(json.dumps(backup_ops.sync_recovery_key(sys.argv[1], sys.stdin.read())))",
             remote],
            input=payload["args"]["recovery_password"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, check=False,
        )
        if proc.returncode != 0:
            raise ValueError(proc.stderr.strip() or "Recovery key cloud sync failed")
        return {"synced": json.loads(proc.stdout), "backup_status": backup_ops.backup_status()}
    if action in ("optimization-apply", "optimization-rollback"):
        opt_id = payload["args"]["id"]
        subcmd = "apply" if action == "optimization-apply" else "rollback"
        script = optimization_ops.OPT_DIR / optimization_ops.OPTIMIZATIONS[opt_id]["script"]
        proc = subprocess.run(
            [RUN, "--quiet", "--wait", "--pipe", "--collect", "--property=RuntimeMaxSec=20s",
             "/bin/sh", str(script), subcmd],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, check=False,
        )
        if proc.returncode != 0:
            raise ValueError(proc.stderr.strip() or proc.stdout.strip() or "Optimization failed")
        return {"optimization": optimization_ops.optimization_status()}
    if action == "radio-toggle":
        radio_id = payload["args"]["id"]
        enabled = payload["args"]["enabled"]
        force = payload["args"].get("force", False)
        cmd_args = [
            RUN, "--quiet", "--wait", "--pipe", "--collect", "--property=RuntimeMaxSec=15s",
            "/bin/sh", str(optimization_ops.OPT_DIR / "tx3-radio.sh"), f"{radio_id}-{'on' if enabled else 'off'}",
        ]
        if not enabled and radio_id == "wifi" and force:
            cmd_args.append("--force")
        proc = subprocess.run(cmd_args, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=timeout, check=False)
        if proc.returncode != 0:
            raise ValueError(proc.stderr.strip() or proc.stdout.strip() or "Wireless toggle failed")
        return {"wireless": optimization_ops.optimization_status()}
    if action in ("system-reboot", "system-shutdown"):
        subprocess.run(command, check=True, timeout=timeout)
        return {action.removeprefix("system-"): True}
    subprocess.run(command, env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
                   stderr=subprocess.DEVNULL, timeout=timeout, check=True)
    return {}


def _load_rclone_conf():
    parser = configparser.RawConfigParser()
    parser.optionxform = str
    if RCLONE_CONF.exists():
        if RCLONE_CONF.is_symlink() or not RCLONE_CONF.is_file():
            raise ValueError("rclone.conf must be a regular file")
        parser.read(RCLONE_CONF, encoding="utf-8")
    return parser


def _write_rclone_conf(parser):
    RCLONE_CONF.parent.mkdir(mode=0o700, exist_ok=True)
    os.chmod(RCLONE_CONF.parent, 0o700)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=RCLONE_CONF.parent, prefix=".tx3-rclone-", delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            os.chmod(temp_path, 0o600)
            parser.write(tmp)
            tmp.flush()
            os.fsync(tmp.fileno())
            temp_path.replace(RCLONE_CONF)
            os.chmod(RCLONE_CONF, 0o600)
        finally:
            temp_path.unlink(missing_ok=True)


def rclone_summary():
    parser = _load_rclone_conf()
    remotes = []
    for name in parser.sections():
        item = {
            "name": name,
            "type": parser.get(name, "type", fallback=""),
        }
        folder_id = parser.get(name, "root_folder_id", fallback="")
        if folder_id:
            item["root_folder_id"] = folder_id
        remote_target = parser.get(name, "remote", fallback="")
        if re.fullmatch(r"[A-Za-z0-9_-]{1,32}:[A-Za-z0-9_./-]*", remote_target):
            item["remote"] = remote_target
        remotes.append(item)
    mode = f"{RCLONE_CONF.stat().st_mode & 0o777:03o}" if RCLONE_CONF.exists() else "missing"
    return {"rclone_remotes": remotes, "rclone_mode": mode}


def rclone_save(args):
    parser = _load_rclone_conf()
    name = args["name"]
    rtype = args["type"]
    clone_from = args.get("clone_from", "")
    if clone_from:
        if not parser.has_section(clone_from):
            raise ValueError("Source remote not found")
        if not parser.has_section(name):
            parser.add_section(name)
        for key, value in parser.items(clone_from):
            parser.set(name, key, value)
    elif not parser.has_section(name):
        parser.add_section(name)
    parser.set(name, "type", rtype)
    if rtype == "drive":
        if not parser.has_option(name, "scope"):
            parser.set(name, "scope", "drive")
        folder_id = args.get("root_folder_id", "")
        if folder_id:
            parser.set(name, "root_folder_id", folder_id)
        elif parser.has_option(name, "root_folder_id"):
            parser.remove_option(name, "root_folder_id")
        token = args.get("token", "").strip()
        if token:
            parser.set(name, "token", json.dumps(json.loads(token), separators=(",", ":")))
    elif rtype == "crypt":
        target = args.get("remote", "")
        if target:
            parser.set(name, "remote", target)
    _write_rclone_conf(parser)
    return rclone_summary()


def rclone_setup_recovery(args):
    parser = _load_rclone_conf()
    base = next((s for s in parser.sections() if s != "tx3recovery" and parser.get(s, "type", fallback="") == "drive"), None)
    if not base:
        raise ValueError("No existing Google Drive remote found to clone credentials from")
    folder_id = args.get("root_folder_id", "")
    if not folder_id:
        subprocess.run(
            [RUN, "--quiet", "--wait", "--collect", "--property=RuntimeMaxSec=20s",
             RCLONE, "--config", str(RCLONE_CONF), "mkdir", f"{base}:TX3-Recovery"],
            env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL, timeout=25, check=True)
        listing = subprocess.run(
            [RUN, "--quiet", "--wait", "--pipe", "--collect", "--property=RuntimeMaxSec=20s",
             RCLONE, "--config", str(RCLONE_CONF), "lsjson", f"{base}:", "--dirs-only"],
            env={"LC_ALL": "C"}, stdin=subprocess.DEVNULL, stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL, text=True, timeout=25, check=True)
        folder_id = next((item["ID"] for item in json.loads(listing.stdout) if item.get("Name") == "TX3-Recovery"), "")
        if not folder_id:
            raise ValueError("Could not resolve TX3-Recovery folder ID")
    return rclone_save({"name": "tx3recovery", "type": "drive", "root_folder_id": folder_id, "clone_from": base})


def rclone_delete(args):
    parser = _load_rclone_conf()
    name = args["name"]
    if not parser.has_section(name):
        raise ValueError("Remote not found")
    drives = [remote for remote in parser.sections()
              if remote != "tx3recovery" and parser.get(remote, "type", fallback="") == "drive"]
    default_drive = "backupdrive" if "backupdrive" in drives else next(iter(drives), None)
    recovery_remote = None
    recovery_meta = RCLONE_CONF.with_name("recovery-key.meta.json")
    try:
        recovery_remote = json.loads(recovery_meta.read_text()).get("remote")
    except FileNotFoundError:
        pass
    except (OSError, ValueError, AttributeError):
        raise ValueError("Cannot verify Recovery Key destination") from None
    if (name in {default_drive, recovery_remote, "backupcrypt", "tx3recovery"} or
            any(parser.get(remote, "remote", fallback="").partition(":")[0] == name
                for remote in parser.sections() if remote != name)):
        raise ValueError("Remote is used by backup or another remote")
    parser.remove_section(name)
    _write_rclone_conf(parser)
    return rclone_summary()


def backup_password_set(args):
    BACKUP_KEYS.parent.mkdir(mode=0o700, exist_ok=True)
    os.chmod(BACKUP_KEYS.parent, 0o700)
    registry = {"passwords": {}, "pins": [], "fingerprint_key": secrets.token_hex(32)}
    if BACKUP_KEYS.exists():
        if BACKUP_KEYS.is_symlink() or not BACKUP_KEYS.is_file():
            raise ValueError("Backup password registry must be a regular file")
        try:
            loaded = json.loads(BACKUP_KEYS.read_text(encoding="utf-8"))
            if isinstance(loaded, dict) and isinstance(loaded.get("passwords"), dict):
                registry["passwords"] = dict(loaded["passwords"])
                if isinstance(loaded.get("pins"), list):
                    registry["pins"] = list(loaded["pins"])
                if isinstance(loaded.get("fingerprint_key"), str) and re.fullmatch(r"[0-9a-f]{64}", loaded["fingerprint_key"]):
                    registry["fingerprint_key"] = loaded["fingerprint_key"]
        except ValueError:
            pass
    gen = secrets.token_hex(16)
    registry["active"] = gen
    registry["passwords"][gen] = args["password"]
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=BACKUP_KEYS.parent, prefix=".tx3-keys-", delete=False) as tmp:
        temp_path = Path(tmp.name)
        try:
            os.chmod(temp_path, 0o600)
            tmp.write(json.dumps(registry, sort_keys=True) + "\n")
            tmp.flush()
            os.fsync(tmp.fileno())
            temp_path.replace(BACKUP_KEYS)
            os.chmod(BACKUP_KEYS, 0o600)
        finally:
            temp_path.unlink(missing_ok=True)
    return {}


def decode(line):
    payload = json.loads(line)
    if not isinstance(payload, dict):
        raise ValueError("expected object")
    return payload
