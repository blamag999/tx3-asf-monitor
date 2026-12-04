"""Local AdGuard Home API access with server-side credentials."""
import base64
import ipaddress
import json
import os
import subprocess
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
MAX_CONFIG_BYTES = 16384
MAX_SAFE_INTEGER = (1 << 53) - 1


class NoRedirects(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):
        return None


def _valid_http_url(value):
    if not isinstance(value, str):
        return None
    url = value.strip()
    if not url or any(ord(char) <= 32 or ord(char) >= 127 for char in url):
        return None
    try:
        parsed = urllib.parse.urlsplit(url)
        if (parsed.scheme not in ("http", "https") or not parsed.hostname or
                parsed.username is not None or parsed.password is not None or
                parsed.query or parsed.fragment or parsed.port == 0):
            return None
    except ValueError:
        return None
    return url.rstrip("/")


def _local_api(url):
    try:
        address = ipaddress.ip_address(urllib.parse.urlsplit(url).hostname)
        if address.is_loopback:
            return True
        if address.is_unspecified or address.is_multicast or address.is_link_local or getattr(address, "scope_id", None):
            return False
        # A LAN-bound API is supported only if the kernel routes the literal address
        # to this host. Do not resolve DNS or send credentials to remote peers.
        route = subprocess.run(
            ["/usr/sbin/ip", "-j", "route", "get", str(address)], check=True,
            stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=1,
        )
        entries = json.loads(route.stdout)
        return bool(entries and entries[0].get("type") == "local")
    except (OSError, ValueError, AttributeError, subprocess.SubprocessError):
        return False


def load_config():
    candidates = []
    cred_dir = os.environ.get("CREDENTIALS_DIRECTORY")
    if cred_dir:
        candidates.append(Path(cred_dir) / "adguard-api")
    candidates.append(CREDENTIALS_PATH)
    for path in candidates:
        try:
            with path.open("rb") as source:
                raw = source.read(MAX_CONFIG_BYTES + 1)
            if len(raw) > MAX_CONFIG_BYTES:
                continue
            data = json.loads(raw.decode("utf-8"))
        except (OSError, ValueError, RecursionError):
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


def _count(value):
    if type(value) in (int, float) and 0 <= value <= MAX_SAFE_INTEGER:
        if int(value) == value:
            return int(value)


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
    url = _valid_http_url(config["url"])
    web_url = _valid_http_url(config["web_url"])
    if web_url:
        summary["web_url"] = web_url
    if not url or not _local_api(url):
        return summary
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirects())
    try:
        token = base64.b64encode(f"{config['username']}:{config['password']}".encode("utf-8")).decode("ascii")
        auth_header = f"Basic {token}"
        status = _get_json(opener, f"{url}/control/status", auth_header, timeout)
        stats = _get_json(opener, f"{url}/control/stats", auth_header, timeout)
        queries = _count(stats.get("num_dns_queries"))
        blocked = _count(stats.get("num_blocked_filtering"))
        percent = None
        if queries is not None and blocked is not None and blocked <= queries:
            percent = round(100 * blocked / queries, 1) if queries else 0.0
        avg_time = stats.get("avg_processing_time")
        latency = None
        if type(avg_time) in (int, float) and 0 <= avg_time <= MAX_SAFE_INTEGER:
            latency = round(avg_time * 1000, 2)
        summary.update(
            running=status.get("running") if type(status.get("running")) is bool else None,
            protection_enabled=status.get("protection_enabled") if type(status.get("protection_enabled")) is bool else None,
            version=status.get("version") if isinstance(status.get("version"), str) and len(status["version"]) <= 128 else None,
            queries=queries, blocked=blocked, blocked_percent=percent, latency_ms=latency,
            api_ok=True,
        )
    except (OSError, ValueError, RecursionError):
        pass
    return summary


def set_protection(enabled):
    config = load_config()
    if not config or not _local_api(config["url"]):
        raise ValueError("Local AdGuard API unavailable")
    opener = urllib.request.build_opener(urllib.request.ProxyHandler({}), NoRedirects())
    token = base64.b64encode(f"{config['username']}:{config['password']}".encode()).decode("ascii")
    request = urllib.request.Request(
        f"{config['url']}/control/protection",
        data=json.dumps({"enabled": enabled}).encode(),
        headers={"Authorization": f"Basic {token}", "Content-Type": "application/json"},
        method="POST",
    )
    with opener.open(request, timeout=4) as response:
        if response.status != 200:
            raise ValueError("Unexpected AdGuard response")


if __name__ == "__main__":
    import sys

    if sys.argv[1:] not in (["on"], ["off"]):
        raise SystemExit(2)
    try:
        set_protection(sys.argv[1] == "on")
    except (OSError, ValueError):
        raise SystemExit("AdGuard protection update failed") from None
