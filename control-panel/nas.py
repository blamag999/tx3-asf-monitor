"""Bounded management of the single trusted LAN NAS; no arbitrary host/command."""
import re
import socket
import subprocess
from pathlib import Path

HOST = "192.168.31.159"
BROADCAST = "192.168.31.255"
MAC_FILE = Path("/etc/tx3-nas/mac")
KEY = Path("/var/lib/tx3-panel/nas_ed25519")
KNOWN_HOSTS = Path("/etc/tx3-nas/known_hosts")


def mac():
    try:
        value = MAC_FILE.read_text().strip()
        if re.fullmatch(r"(?:[0-9a-fA-F]{2}:){5}[0-9a-fA-F]{2}", value):
            raw = bytes.fromhex(value.replace(":", ""))
            if raw != b"\0" * 6 and not raw[0] & 1:
                return raw
    except OSError:
        pass
    return None


def reachable():
    for port in (22, 443, 80):
        try:
            with socket.create_connection((HOST, port), timeout=0.25):
                return True
        except OSError:
            continue
    return False


def status():
    return {"ip": HOST, "reachable": reachable(), "wake_ready": mac() is not None,
            "shutdown_ready": KEY.is_file() and KNOWN_HOSTS.is_file()}


def wake():
    address = mac()
    if address is None:
        raise ValueError("NAS MAC not configured")
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as sock:
        sock.setsockopt(socket.SOL_SOCKET, socket.SO_BROADCAST, 1)
        sock.settimeout(1)
        sock.sendto(b"\xff" * 6 + address * 16, (BROADCAST, 9))


def shutdown():
    if not KEY.is_file() or not KNOWN_HOSTS.is_file():
        raise ValueError("NAS shutdown SSH not configured")
    # No shell interpolation, password prompts, agent, host-key auto-enrollment or forwarding.
    result = subprocess.run(
        ["/usr/bin/ssh", "-F", "/dev/null", "-T", "-i", str(KEY),
         "-o", "BatchMode=yes", "-o", "IdentitiesOnly=yes",
         "-o", "IdentityAgent=none", "-o", "StrictHostKeyChecking=yes",
         "-o", "UserKnownHostsFile=" + str(KNOWN_HOSTS),
         "-o", "GlobalKnownHostsFile=/dev/null", "-o", "ConnectTimeout=2",
         "-o", "ClearAllForwardings=yes", "nas-control@" + HOST, "poweroff"],
        stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL, timeout=5, check=False)
    if result.returncode != 0:
        raise ValueError("NAS did not acknowledge shutdown")
