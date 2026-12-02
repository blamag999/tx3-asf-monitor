"""Read-only AdGuard Home API summary with server-side credentials."""
import base64
import json
import os
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path

ADGUARD_DIR = Path("/etc/tx3-panel-adguard")
CREDENTIALS_PATH = ADGUARD_DIR / "adguard.json"
ADGUARD_URL = "http://192.168.31.11:3003"
ADGUARD_DNS = "192.168.31.11:53"
ADGUARD_UNIT = "AdGuardHome.service"
FIREWALL_UNIT = "tx3-adguard-firewall.service"
MAX_RESPONSE_BYTES = 262144


def _valid_http_url(value):
    if not isinstance(value, str):
        return None
    parsed = urllib.parse.urlsplit(value.strip())
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return value.strip().rstrip("/")


def load_config():
    candidates = []
    cred_dir = os.environ.get("CREDENTIALS_DIRECTORY")
    if cred_dir:
        candidates.append(Path(cred_dir) / "adguard-api")
    candidates.append(CREDENTIALS_PATH)
    for path in candidates:
        try:
            raw = path.read_text(encoding="utf-8")
        except OSError:
            continue
        try:
            data = json.loads(raw)
        except ValueError:
            continue
        if not isinstance(data, dict):
            continue
        username = data.get("username")
        password = data.get("password")
        if not isinstance(username, str) or not isinstance(password, str) or not username or not password:
            continue
        url = _valid_http_url(data.get("url", ADGUARD_URL))
        web_url = _valid_http_url(data.get("web_url", url or ADGUARD_URL))
        if not url or not web_url:
            continue
        return {"url": url, "web_url": web_url, "username": username, "password": password}
    return None


def unit_state(unit):
    try:
        result = subprocess.run(
            ["/usr/bin/systemctl", "show", "--no-pager", "-p", "ActiveState", "--value", unit],
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            text=True, timeout=2,
        )
        state = result.stdout.strip()
        return state or None
    except (OSError, subprocess.SubprocessError):
        return None


def _get_json(opener, url, auth_header, timeout):
    request = urllib.request.Request(url, headers={"Authorization": auth_header, "Accept": "application/json"})
    with opener.open(request, timeout=timeout) as response:
        if response.status != 200:
            raise ValueError("unexpected status")
        raw = response.read(MAX_RESPONSE_BYTES + 1)
    if len(raw) > MAX_RESPONSE_BYTES:
        raise ValueError("response too large")
    data = json.loads(raw.decode("utf-8"))
    if not isinstance(data, dict):
        raise ValueError("expected json object")
    return data


def fetch_summary(config=None, timeout=2.0):
    summary = {
        "service": unit_state(ADGUARD_UNIT),
        "firewall": unit_state(FIREWALL_UNIT),
        "dns": ADGUARD_DNS,
        "web_url": ADGUARD_URL,
        "configured": False,
        "api_ok": False,
        "running": None,
        "protection_enabled": None,
        "version": None,
        "queries": None,
        "blocked": None,
        "blocked_percent": None,
        "latency_ms": None,
    }
    if config is None:
        config = load_config()
    if config is None:
        return summary
    summary["configured"] = True
    summary["web_url"] = config["web_url"]
    token = base64.b64encode(f"{config['username']}:{config['password']}".encode("utf-8")).decode("ascii")
    auth_header = f"Basic {token}"
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))
    try:
        status = _get_json(opener, f"{config['url']}/control/status", auth_header, timeout)
        stats = _get_json(opener, f"{config['url']}/control/stats", auth_header, timeout)
        if isinstance(status.get("running"), bool):
            summary["running"] = status["running"]
        if isinstance(status.get("protection_enabled"), bool):
            summary["protection_enabled"] = status["protection_enabled"]
        if isinstance(status.get("version"), str):
            summary["version"] = status["version"]
        queries = stats.get("num_dns_queries")
        blocked = stats.get("num_blocked_filtering")
        if isinstance(queries, (int, float)) and not isinstance(queries, bool) and queries >= 0:
            summary["queries"] = int(queries)
        if isinstance(blocked, (int, float)) and not isinstance(blocked, bool) and blocked >= 0:
            summary["blocked"] = int(blocked)
        if summary["queries"] is not None and summary["blocked"] is not None:
            summary["blocked_percent"] = round(100 * summary["blocked"] / summary["queries"], 1) if summary["queries"] > 0 else 0.0
        avg_time = stats.get("avg_processing_time")
        if isinstance(avg_time, (int, float)) and not isinstance(avg_time, bool) and avg_time >= 0:
            summary["latency_ms"] = round(avg_time * 1000, 2)
        summary["api_ok"] = True
    except (OSError, ValueError, urllib.error.URLError, TimeoutError):
        summary["api_ok"] = False
    return summary
