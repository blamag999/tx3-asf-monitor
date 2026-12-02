#!/usr/bin/env python3
"""Read local AdGuard Home service and endpoint status; no credentials or disk writes."""
import json
import socket
import subprocess

DNS_HOST = "192.168.31.11"
DNS_PORT = 53
WEB_PORT = 3003


def unit_state(unit):
    try:
        return subprocess.run(
            ["systemctl", "is-active", unit],
            capture_output=True, text=True, timeout=3,
        ).stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        return "unknown"


def tcp_open(host, port):
    try:
        with socket.create_connection((host, port), timeout=2):
            return True
    except OSError:
        return False


def collect():
    return {
        "adguard": unit_state("AdGuardHome.service"),
        "firewall": unit_state("tx3-adguard-firewall.service"),
        "dnsAvailable": tcp_open(DNS_HOST, DNS_PORT),
        "webAvailable": tcp_open(DNS_HOST, WEB_PORT),
    }


if __name__ == "__main__":
    print(json.dumps(collect(), allow_nan=False))
