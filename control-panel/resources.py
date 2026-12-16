"""Read-only Linux system metrics for the dashboard."""
import json
import os
import shutil
import socket
import subprocess
from pathlib import Path

from home_server import collect

UNITS = ("asf.service", "tx3-asf-monitor.timer", "tx3-backup.timer")


def cpu_counters(path):
    counters = {}
    for line in path.read_text().splitlines():
        name, *values = line.split()
        if name != "cpu" and not (name.startswith("cpu") and name[3:].isdigit()):
            break
        # Linux includes guest time in user/nice already.
        ticks = list(map(int, values[:8]))
        counters[name] = (sum(ticks), sum(ticks[3:5]))
    return counters


def cpu_usage(previous, current):
    usage = {}
    for name, (total, idle) in current.items():
        old_total, old_idle = previous.get(name, (total, idle))
        elapsed = total - old_total
        busy = elapsed - (idle - old_idle)
        usage[name] = round(100 * busy / elapsed, 1) if elapsed > 0 and 0 <= busy <= elapsed else None
    return usage


def memory_info(path):
    values = {}
    for line in path.read_text().splitlines():
        key, _, value = line.partition(":")
        if key in {"MemTotal", "MemAvailable", "SwapTotal", "SwapFree"}:
            values[key] = int(value.split()[0]) * 1024
    return {
        "ram": {"used": values["MemTotal"] - values["MemAvailable"], "total": values["MemTotal"]},
        "swap": {"used": values["SwapTotal"] - values["SwapFree"], "total": values["SwapTotal"]},
    }


def temperatures(root):
    readings = []
    for zone in sorted(root.glob("thermal_zone*")):
        try:
            reading = int((zone / "temp").read_text()) / 1000
            label = (zone / "type").read_text().strip()
        except (OSError, ValueError):
            continue
        if -50 <= reading <= 150:
            readings.append({"label": label, "celsius": reading})
    return readings


def zram_info(root):
    devices = []
    for block in sorted(root.glob("zram*")):
        try:
            original, compressed, memory, *_ = map(int, (block / "mm_stat").read_text().split())
            devices.append({"name": block.name, "original": original, "compressed": compressed,
                            "memory": memory, "capacity": int((block / "disksize").read_text())})
        except (OSError, ValueError):
            continue
    return devices


def emmc_info(root):
    devices = []
    for device in sorted(root.glob("mmcblk*")):
        if not device.name[6:].isdigit():
            continue
        try:
            if (device / "device/type").read_text().strip() == "MMC":
                devices.append({"name": device.name, "bytes": int((device / "size").read_text()) * 512})
        except (OSError, ValueError):
            continue
    return devices


def addresses():
    try:
        result = subprocess.run(["/usr/sbin/ip", "-j", "address", "show", "up"],
                                capture_output=True, timeout=2, check=True)
        return [{"interface": link["ifname"], "address": entry["local"], "prefix": entry["prefixlen"]}
                for link in json.loads(result.stdout) for entry in link.get("addr_info", ())
                if entry["scope"] == "global"]
    except (OSError, ValueError, subprocess.SubprocessError):
        return []


def unit_states():
    import panel_modules as modules
    units = tuple(u for u in (*UNITS, "vnstat.service") if modules.enabled(modules.UNITS[u]))
    if not units:
        return {}
    try:
        result = subprocess.run(
            ["/usr/bin/systemctl", "show", "--no-pager", "-p", "Id", "-p", "ActiveState", *units],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=2,
        )
        states = {}
        for entry in result.stdout.split("\n\n"):
            fields = dict(line.split("=", 1) for line in entry.splitlines() if "=" in line)
            if fields.get("Id") in units:
                states[fields["Id"]] = fields.get("ActiveState")
    except (OSError, subprocess.SubprocessError):
        states = {}
    return {unit: states.get(unit) for unit in units}


class Resources:
    def __init__(self):
        self.stat = Path("/proc/stat")
        self.previous = {}

    def snapshot(self):
        try:
            current = cpu_counters(self.stat)
            cpu = cpu_usage(self.previous, current)
            self.previous = current
        except (OSError, ValueError):
            cpu = {}
        try:
            memory = memory_info(Path("/proc/meminfo"))
        except (OSError, ValueError, KeyError):
            memory = {"ram": None, "swap": None}
        try:
            uptime = int(float(Path("/proc/uptime").read_text().split()[0]))
        except (OSError, ValueError, IndexError, OverflowError):
            uptime = None
        disk = collect("Disk", lambda: shutil.disk_usage("/"), None)
        return {
            "hostname": socket.gethostname(), "uptime": uptime,
            "cpu": {"percent": cpu.pop("cpu", None), "cores": cpu, "count": os.cpu_count()},
            **memory,
            "zram": collect("zram", lambda: zram_info(Path("/sys/block")), []),
            "thermal": collect("Thermal", lambda: temperatures(Path("/sys/class/thermal")), []),
            "disk": {"used": disk.used, "total": disk.total, "free": disk.free} if disk else None,
            "emmc": collect("eMMC", lambda: emmc_info(Path("/sys/block")), []),
            "addresses": collect("Addresses", addresses, []),
            "services": collect("Unit states", unit_states, {unit: None for unit in UNITS}),
        }
