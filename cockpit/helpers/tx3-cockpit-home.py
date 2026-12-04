#!/usr/bin/env python3
"""Narrow Cockpit 337 helper for TX3 Home Server (ASF, AdGuard, CR8806, Tailscale)."""
from __future__ import annotations

import base64
import ipaddress
import json
import os
import re
import socket
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

HELPER_DIR = Path(__file__).resolve().parent
if str(HELPER_DIR) not in sys.path:
    sys.path.insert(0, str(HELPER_DIR))

import importlib.util

_common_spec = importlib.util.spec_from_file_location(
    "tx3_cockpit_common", HELPER_DIR / "tx3-cockpit-common.py"
)
common = importlib.util.module_from_spec(_common_spec)  # type: ignore[arg-type]
_common_spec.loader.exec_module(common)  # type: ignore[union-attr]

PANEL_DIR = Path(os.environ.get("TX3_PANEL_DIR", "/opt/tx3-panel"))
if not PANEL_DIR.is_dir():
    PANEL_DIR = HELPER_DIR.parent.parent / "control-panel"

HOME_CONFIG_PATH = Path(os.environ.get("TX3_HOME_CONFIG", "/etc/tx3-cockpit/home-server.json"))
ADGUARD_YAML_PATH = Path(os.environ.get("TX3_ADGUARD_YAML", "/opt/AdGuardHome/AdGuardHome.yaml"))
ASF_IPC_CRED_PATH = Path(os.environ.get("TX3_ASF_IPC_CRED", "/etc/tx3-panel/asf-ipc"))


def _unit_state(unit: str) -> str:
    try:
        res = common.run_cmd(
            ["/usr/bin/systemctl", "show", "--no-pager", "-p", "ActiveState", "--value", unit],
            timeout=2.0,
        )
        return res.stdout.strip() or "unknown"
    except Exception:
        return "unknown"


def _load_home_config() -> dict[str, Any]:
    if not HOME_CONFIG_PATH.is_file():
        return {}
    try:
        data = json.loads(HOME_CONFIG_PATH.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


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


def format_dotnet_timespan(raw: Any) -> str | None:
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


def _collect_asf(cfg: dict[str, Any] | None = None) -> dict[str, Any]:
    asf_url = _valid_http_url((cfg or {}).get("asf_url"))
    unit = _unit_state("asf.service")
    if unit in ("inactive", "failed", "unknown") and not Path("/opt/asf").exists() and not os.environ.get("TX3_ASF_MOCK"):
        return {
            "state": "missing" if unit == "unknown" else "offline",
            "service": unit,
            "version": None,
            "bots": [],
            "active_games": [],
            "remaining_cards": None,
            "eta": None,
            "eta_raw": None,
            "web_url": asf_url,
            "error": None,
        }
    try:
        if str(PANEL_DIR) not in sys.path:
            sys.path.insert(0, str(PANEL_DIR))
        import asf_summary  # type: ignore

        password = None
        cred_dir = os.environ.get("CREDENTIALS_DIRECTORY")
        if cred_dir and (Path(cred_dir) / "asf-ipc").is_file():
            password = (Path(cred_dir) / "asf-ipc").read_text(encoding="utf-8").strip()
        elif ASF_IPC_CRED_PATH.is_file():
            try:
                password = ASF_IPC_CRED_PATH.read_text(encoding="utf-8").strip()
            except OSError:
                password = None

        raw = asf_summary.collect(password)
        bots = raw.get("bots")
        if bots is None:
            return {
                "state": "offline" if unit != "active" else "error",
                "service": unit,
                "version": raw.get("Version"),
                "bots": [],
                "active_games": [],
                "remaining_cards": None,
                "eta": None,
                "eta_raw": None,
                "web_url": asf_url,
                "error": "ASF IPC unreachable" if unit == "active" else None,
            }
        active_games = []
        total_cards = 0
        has_cards = False
        eta_raw = None
        for b in bots:
            if not isinstance(b, dict):
                continue
            if b.get("remaining") is not None:
                total_cards += int(b["remaining"])
                has_cards = True
            if not eta_raw and b.get("TimeRemaining"):
                eta_raw = b["TimeRemaining"]
            for g in b.get("CurrentGamesFarming") or []:
                active_games.append(
                    {
                        "bot": b.get("BotName"),
                        "app_id": g.get("AppID"),
                        "name": g.get("GameName"),
                        "cards_remaining": g.get("CardsRemaining"),
                    }
                )
        return {
            "state": "ok",
            "service": unit,
            "version": raw.get("Version"),
            "bots": [
                {
                    "name": b.get("BotName"),
                    "connected": b.get("IsConnectedAndLoggedOn"),
                    "farming": b.get("NowFarming"),
                    "paused": b.get("Paused"),
                    "remaining": b.get("remaining"),
                    "eta": b.get("TimeRemaining"),
                }
                for b in bots
                if isinstance(b, dict)
            ],
            "active_games": active_games,
            "remaining_cards": total_cards if has_cards else None,
            "eta": format_dotnet_timespan(eta_raw),
            "eta_raw": eta_raw,
            "web_url": asf_url,
            "error": None,
        }
    except Exception as exc:
        return {
            "state": "error",
            "service": unit,
            "version": None,
            "bots": [],
            "active_games": [],
            "remaining_cards": None,
            "eta": None,
            "eta_raw": None,
            "web_url": asf_url,
            "error": common.redact_secrets(str(exc)),
        }


def _discover_adguard_web_url() -> str | None:
    lan_ip = common.discover_lan_ip()
    port = 3003
    if ADGUARD_YAML_PATH.is_file():
        try:
            text = ADGUARD_YAML_PATH.read_text(encoding="utf-8", errors="replace")
            m = re.search(r"(?m)^\s*address:\s*([0-9.]+):(\d+)\s*$", text)
            if m:
                port = int(m.group(2))
                if m.group(1) != "0.0.0.0":
                    return f"http://{m.group(1)}:{port}"
        except OSError:
            pass
    return f"http://{lan_ip}:{port}" if lan_ip else None


def _collect_adguard() -> dict[str, Any]:
    try:
        if str(PANEL_DIR) not in sys.path:
            sys.path.insert(0, str(PANEL_DIR))
        import adguard  # type: ignore

        cfg = adguard.load_config()
        summary = adguard.fetch_summary(config=cfg)
        web_url = _valid_http_url(summary.get("web_url"))
        if not cfg:
            discovered = _discover_adguard_web_url()
            if discovered:
                web_url = discovered
        svc = summary.get("service") or "unknown"
        if svc == "unknown" and not summary.get("configured"):
            state = "missing"
        elif summary.get("api_ok"):
            state = "ok"
        elif svc == "active":
            state = "error"
        else:
            state = "offline"
        return {
            "state": state,
            "service": svc,
            "firewall": summary.get("firewall") or "unknown",
            "configured": bool(summary.get("configured")),
            "api_ok": bool(summary.get("api_ok")),
            "running": summary.get("running"),
            "protection_enabled": summary.get("protection_enabled"),
            "version": summary.get("version"),
            "queries": summary.get("queries"),
            "blocked": summary.get("blocked"),
            "blocked_percent": summary.get("blocked_percent"),
            "latency_ms": summary.get("latency_ms"),
            "web_url": web_url,
            "error": None if state in ("ok", "missing") else "AdGuard API unavailable",
        }
    except Exception as exc:
        return {
            "state": "error",
            "service": _unit_state("AdGuardHome.service"),
            "firewall": _unit_state("tx3-adguard-firewall.service"),
            "configured": False,
            "api_ok": False,
            "running": None,
            "protection_enabled": None,
            "version": None,
            "queries": None,
            "blocked": None,
            "blocked_percent": None,
            "latency_ms": None,
            "web_url": _discover_adguard_web_url(),
            "error": common.redact_secrets(str(exc)),
        }


def _collect_cr8806(cfg: dict[str, Any]) -> dict[str, Any]:
    host = cfg.get("router_host") or common.discover_default_gateway()
    port = int(cfg.get("router_port", 80)) if isinstance(cfg.get("router_port", 80), int) else 80
    web_url = _valid_http_url(cfg.get("router_url")) or (f"http://{host}" if host else None)
    if not host:
        return {
            "state": "unconfigured",
            "host": None,
            "latency_ms": None,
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
            "web_url": web_url,
            "error": None,
        }
    except OSError:
        return {
            "state": "offline",
            "host": host,
            "latency_ms": None,
            "web_url": web_url,
            "error": "Router unreachable",
        }


def _collect_tailscale() -> dict[str, Any]:
    svc = _unit_state("tailscaled.service")
    try:
        res = common.run_cmd(["/usr/bin/tailscale", "status", "--json"], timeout=2.0)
        if res.returncode != 0:
            return {
                "state": "offline" if svc != "unknown" else "missing",
                "service": svc,
                "backend_state": None,
                "ip": None,
                "dns_name": None,
                "peers_online": 0,
                "peers_total": 0,
                "error": None,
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
            "backend_state": backend_state,
            "ip": ipv4,
            "dns_name": dns_name,
            "peers_online": online,
            "peers_total": len(peers),
            "admin_url": "https://login.tailscale.com/admin/machines",
            "error": None,
        }
    except FileNotFoundError:
        return {
            "state": "missing",
            "service": svc,
            "backend_state": None,
            "ip": None,
            "dns_name": None,
            "peers_online": 0,
            "peers_total": 0,
            "error": None,
        }
    except Exception as exc:
        return {
            "state": "error",
            "service": svc,
            "backend_state": None,
            "ip": None,
            "dns_name": None,
            "peers_online": 0,
            "peers_total": 0,
            "error": common.redact_secrets(str(exc)),
        }


def cmd_status() -> None:
    cfg = _load_home_config()
    asf = _collect_asf(cfg)
    adguard = _collect_adguard()
    cr8806 = _collect_cr8806(cfg)
    tailscale = _collect_tailscale()
    lan_ip = common.discover_lan_ip()

    quick_access = []
    if adguard.get("web_url"):
        quick_access.append({"id": "adguard", "label": "AdGuard Home", "url": adguard["web_url"]})
    if cr8806.get("web_url"):
        quick_access.append({"id": "cr8806", "label": "CR8806 Router", "url": cr8806["web_url"]})
    asf_url = _valid_http_url(cfg.get("asf_url"))
    if asf_url:
        quick_access.append({"id": "asf", "label": "ArchiSteamFarm", "url": asf_url})
    if _unit_state("tx3-panel.service") == "active" and lan_ip:
        quick_access.append({"id": "legacy-cp", "label": "Legacy CP", "url": f"https://{lan_ip}:9443"})

    common.emit_json(
        {
            "ok": True,
            "collected_at": common.now_iso(),
            "asf": asf,
            "adguard": adguard,
            "cr8806": cr8806,
            "tailscale": tailscale,
            "quick_access": quick_access,
        }
    )


def cmd_adguard_protection() -> None:
    common.require_root()
    payload = common.read_json_stdin()
    if payload.get("confirm") is not True or type(payload.get("enabled")) is not bool:
        raise ValueError("Expected {'enabled': bool, 'confirm': true}")
    if str(PANEL_DIR) not in sys.path:
        sys.path.insert(0, str(PANEL_DIR))
    import adguard  # type: ignore

    cfg = adguard.load_config()
    if not cfg:
        raise ValueError("AdGuard credentials not configured")
    url = adguard._valid_http_url(cfg["url"])
    if not url or not adguard._local_api(url):
        raise ValueError("AdGuard API must be local")
    token = base64.b64encode(f"{cfg['username']}:{cfg['password']}".encode("utf-8")).decode("ascii")
    body = json.dumps({"protection_enabled": payload["enabled"]}).encode("utf-8")
    req = urllib.request.Request(
        f"{url}/control/dns_config",
        data=body,
        method="POST",
        headers={
            "Authorization": f"Basic {token}",
            "Content-Type": "application/json",
            "Accept": "application/json",
        },
    )
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), adguard.NoRedirects())
    with opener.open(req, timeout=3.0) as resp:
        if resp.status not in (200, 204):
            raise ValueError(f"AdGuard returned HTTP {resp.status}")
    common.emit_json({"ok": True, "protection_enabled": payload["enabled"]})


def main() -> None:
    if len(sys.argv) != 2:
        common.emit_error("usage", "Usage: tx3-cockpit-home.py status|adguard-protection", exit_code=2)
    action = sys.argv[1]
    try:
        if action == "status":
            cmd_status()
        elif action == "adguard-protection":
            cmd_adguard_protection()
        else:
            common.emit_error("usage", f"Unknown action: {action}", exit_code=2)
    except PermissionError as exc:
        common.emit_error("forbidden", str(exc), exit_code=1)
    except Exception as exc:
        common.emit_error("failed", str(exc), exit_code=1)


if __name__ == "__main__":
    main()
