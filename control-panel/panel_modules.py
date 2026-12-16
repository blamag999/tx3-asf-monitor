"""Panel preferences are independent of installed units and their running state."""
import ipaddress
import json
import os
from pathlib import Path
import re
import tempfile

STATE = Path("/var/lib/tx3-panel/modules.json")
MARKERS = {
    "asf": ("/opt/asf", "/etc/systemd/system/asf.service"),
    "adguard": ("/opt/AdGuardHome", "/etc/systemd/system/AdGuardHome.service"),
    "tailscale": ("/usr/bin/tailscale",),
    "backup": ("/opt/tx3-backup", "/etc/systemd/system/tx3-backup.timer"),
    "monitor": ("/opt/tx3-asf-monitor",),
    "optimization": ("/usr/local/libexec/tx3-optimization", "/opt/tx3-recovery/optimization"),
    "vnstat": ("/usr/bin/vnstat",),
}
UNITS = {"asf.service": "asf", "tx3-asf-monitor.timer": "monitor",
         "tx3-backup.timer": "backup", "AdGuardHome.service": "adguard",
         "tailscaled.service": "tailscale", "vnstat.service": "vnstat"}
IDS = set(MARKERS) | {"nas", "router"}
DEFAULTS = dict(ip="192.168.31.159", prefix=24, mac="", https=False, web_port=80,
                ssh_port=22, wol_port=9, router="", tail_ip="")


def available():
    result = {name for name, paths in MARKERS.items() if any(Path(p).exists() for p in paths)}
    return result | {"router", "nas"}


def local(value):
    ip = ipaddress.IPv4Address(value)
    if not any(ip in ipaddress.ip_network(n) for n in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16")):
        raise ValueError
    return ip


def validate(data):
    if not isinstance(data, dict) or set(data) != {"schema", "modes", "network", "complete"}:
        raise ValueError
    if type(data["schema"]) is not int or data["schema"] != 1 or type(data["complete"]) is not bool:
        raise ValueError
    modes, net = data["modes"], data["network"]
    if not isinstance(modes, dict) or set(modes) != IDS or any(
            v not in ("off", "hidden", "on") for v in modes.values()):
        raise ValueError
    if not isinstance(net, dict) or set(net) != set(DEFAULTS) or any(
            type(net[k]) is not type(v) for k, v in DEFAULTS.items()):
        raise ValueError
    ip = local(net["ip"])
    if not 16 <= net["prefix"] <= 30:
        raise ValueError
    subnet = ipaddress.ip_network((ip, net["prefix"]), strict=False)
    if ip in (subnet.network_address, subnet.broadcast_address):
        raise ValueError
    if net["router"]:
        local(net["router"])
    if net["tail_ip"] and ipaddress.IPv4Address(net["tail_ip"]) not in ipaddress.ip_network("100.64.0.0/10"):
        raise ValueError
    if any(not 1 <= net[k] <= 65535 for k in ("ssh_port", "web_port", "wol_port")):
        raise ValueError
    mac = net["mac"]
    if mac and (not re.fullmatch(r"(?:[\da-fA-F]{2}:){5}[\da-fA-F]{2}", mac, re.ASCII)
                or int(mac[:2], 16) & 1 or not int(mac.replace(":", ""), 16)):
        raise ValueError
    return data


def read():
    try:
        return validate(json.loads(STATE.read_text()))
    except FileNotFoundError:
        modes = {k: "on" for k in IDS}
        modes["nas"] = "on" if Path("/etc/tx3-nas/mac").is_file() else "off"
        return dict(schema=1, modes=modes, network=DEFAULTS.copy(), complete=False)
    except (ValueError, OSError, TypeError, RecursionError):
        return dict(schema=1, modes={k:"off" for k in IDS}, network=DEFAULTS.copy(), complete=False, error=True)


def save(data):
    validate(data)
    if read().get("error"):
        raise ValueError
    with tempfile.NamedTemporaryFile("w", dir=STATE.parent, delete=False) as f:
        try:
            json.dump(data, f)
            f.flush()
            os.fsync(f.fileno())
            os.replace(f.name, STATE)
        finally:
            Path(f.name).unlink(missing_ok=True)


def enabled(name):
    return name in available() and read()["modes"].get(name) != "off"


def job_module(job):
    action = job["action"]
    if action == "service":
        return UNITS.get(job.get("args", {}).get("unit"))
    if action.startswith(("backup", "recovery-", "rclone-")):
        return "backup"
    if action == "radio-toggle":
        return "optimization"
    if action.startswith(("adguard-", "optimization-")):
        return action.split("-")[0]
    return None


def provision(host="", mac="", prefix=24, router=""):
    """Seed only a fresh installation. Never overwrite existing preferences."""
    if STATE.exists():
        return
    data = read()
    if host:
        data["network"].update(ip=host, mac=mac, prefix=prefix)
        data["modes"]["nas"] = "on"
    if router:
        data["network"]["router"] = router
    save(data)


if __name__ == "__main__":
    import sys
    provision(sys.argv[1], sys.argv[2], int(sys.argv[3]), sys.argv[4])
