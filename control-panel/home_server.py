"""Home Server collectors for Control Panel (ASF ETA, AdGuard, CR8806, Tailscale)."""
from __future__ import annotations

import ipaddress
import logging
import json
import re
import socket
import subprocess
import time
import urllib.parse
from pathlib import Path
from typing import Any

HOME_CONFIG_PATH = Path("/etc/tx3-panel/home-server.json")


def _valid_http_url(url: Any) -> str | None:
    if not isinstance(url, str):
        return None
    u = url.strip()
    if not u or any(ord(c) <= 32 or ord(c) >= 127 for c in u):
        return None
    try:
        p = urllib.parse.urlsplit(u)
        if (
            p.scheme not in ("http", "https")
            or not p.hostname
            or p.username is not None
            or p.password is not None
            or p.query
            or p.fragment
        ):
            return None
        return u.rstrip("/")
    except ValueError:
        return None


def public_config() -> dict[str, Any]:
    if HOME_CONFIG_PATH.is_symlink():
        raise ValueError("Invalid Home Server configuration")
    try:
        with HOME_CONFIG_PATH.open(encoding="utf-8") as config:
            data = json.loads(config.read(16385))
    except FileNotFoundError:
        return {}
    if not isinstance(data, dict):
        raise ValueError("Invalid Home Server configuration")
    host = data.get("router_host")
    port = data.get("router_port")
    return {
        "router_host": str(ipaddress.ip_address(host)) if isinstance(host, str) and host else None,
        "router_port": port if type(port) is int and 1 <= port <= 65535 else 80,
        "router_url": _valid_http_url(data.get("router_url")),
    }


def collect(name, callback, unavailable):
    try:
        return callback()
    except Exception as error:
        logging.warning("Collector %s unavailable (%s)", name, type(error).__name__)
        return unavailable


def format_dotnet_timespan(raw: Any) -> str | None:
    """Format a .NET TimeSpan string (e.g. '1.02:03:04') into '1d 2h 3m'."""
    if not isinstance(raw, str):
        return None
    s = raw.strip()
    if not s:
        return None
    m = re.fullmatch(r"(?:(\d+)\.)?(\d{1,2}):(\d{2}):(\d{2})(?:\.\d+)?", s)
    if not m:
        return None
    days = int(m.group(1) or 0)
    hours = int(m.group(2))
    minutes = int(m.group(3))
    seconds = int(m.group(4))
    if hours >= 24 or minutes >= 60 or seconds >= 60:
        return None
    total_seconds = (((days * 24 + hours) * 60) + minutes) * 60 + seconds
    if total_seconds <= 0:
        return None
    if total_seconds < 60:
        return "< 1m"
    parts = []
    if days:
        parts.append(f"{days}d")
    if hours:
        parts.append(f"{hours}h")
    if minutes:
        parts.append(f"{minutes}m")
    return " ".join(parts) if parts else "< 1m"


def _discover_default_gateway() -> str | None:
    try:
        res = subprocess.run(
            ["/usr/sbin/ip", "route", "show", "default"],
            stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
            text=True,
            timeout=2,
            check=False,
        )
        for line in res.stdout.splitlines():
            parts = line.split()
            if "via" in parts:
                idx = parts.index("via")
                if idx + 1 < len(parts):
                    return parts[idx + 1]
    except (OSError, subprocess.SubprocessError):
        pass
    return None


def collect_cr8806(cfg: dict[str, Any] | None = None, adguard_data: dict[str, Any] | None = None) -> dict[str, Any]:
    cfg = cfg or {}
    host = cfg.get("router_host") or _discover_default_gateway()
    port = int(cfg.get("router_port", 80)) if isinstance(cfg.get("router_port", 80), int) else 80
    web_url = _valid_http_url(cfg.get("router_url")) or (f"http://{host}" if host else None)
    dns_ok = bool(adguard_data and adguard_data.get("api_ok") and adguard_data.get("running"))
    if not host:
        return {
            "state": "unconfigured",
            "host": None,
            "latency_ms": None,
            "dns_ok": dns_ok,
            "web_url": None,
            "error": None,
        }
    try:
        ipaddress.ip_address(host)
    except ValueError:
        return {
            "state": "error",
            "host": None,
            "latency_ms": None,
            "dns_ok": dns_ok,
            "web_url": None,
            "error": "Invalid router IP",
        }
    t0 = time.monotonic()
    try:
        with socket.create_connection((host, port), timeout=1.5):
            latency = round((time.monotonic() - t0) * 1000, 1)
        return {
            "state": "online",
            "host": host,
            "latency_ms": latency,
            "dns_ok": dns_ok,
            "web_url": web_url,
            "error": None,
        }
    except OSError:
        return {
            "state": "offline",
            "host": host,
            "latency_ms": None,
            "dns_ok": dns_ok,
            "web_url": web_url,
            "error": "Router unreachable",
        }


def collect_tailscale() -> dict[str, Any]:
    svc = "unknown"
    try:
        sres = subprocess.run(
            ["/usr/bin/systemctl", "show", "-p", "ActiveState", "--value", "tailscaled.service"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=2, check=False,
        )
        svc = sres.stdout.strip() or "unknown"
    except (OSError, subprocess.SubprocessError):
        pass
    try:
        res = subprocess.run(
            ["/usr/bin/tailscale", "status", "--json"],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=2, check=False,
        )
        if res.returncode != 0:
            return {
                "state": "offline" if svc != "unknown" else "missing",
                "service": svc,
                "ip": None,
                "dns_name": None,
                "peers_online": 0,
                "peers_total": 0,
                "admin_url": "https://login.tailscale.com/admin/machines",
            }
        data = json.loads(res.stdout or "{}")
        self_node = data.get("Self") if isinstance(data.get("Self"), dict) else {}
        ips = self_node.get("TailscaleIPs") or []
        ipv4 = next((ip for ip in ips if isinstance(ip, str) and "." in ip), None)
        dns_name = (self_node.get("DNSName") or "").rstrip(".") or None
        peers = data.get("Peer") if isinstance(data.get("Peer"), dict) else {}
        online = sum(1 for p in peers.values() if isinstance(p, dict) and p.get("Online"))
        backend_state = data.get("BackendState")
        return {
            "state": "online" if backend_state == "Running" else "offline",
            "service": svc,
            "ip": ipv4,
            "dns_name": dns_name,
            "peers_online": online,
            "peers_total": len(peers),
            "admin_url": "https://login.tailscale.com/admin/machines",
        }
    except FileNotFoundError:
        return {
            "state": "missing",
            "service": svc,
            "ip": None,
            "dns_name": None,
            "peers_online": 0,
            "peers_total": 0,
            "admin_url": "https://login.tailscale.com/admin/machines",
        }
    except Exception:
        return {
            "state": "error",
            "service": svc,
            "ip": None,
            "dns_name": None,
            "peers_online": 0,
            "peers_total": 0,
            "admin_url": "https://login.tailscale.com/admin/machines",
        }


def collect_home_server(config, adguard_data: dict[str, Any] | None = None, enabled=lambda _: True, router="") -> dict[str, Any]:
    return {
        "cr8806": collect("CR8806", lambda: collect_cr8806({"router_host":router} if router else config(), adguard_data), {"state": "unavailable"}) if enabled("router") else {},
        "tailscale": collect("Tailscale", collect_tailscale, {"state": "unavailable"}) if enabled("tailscale") else {},
    }
