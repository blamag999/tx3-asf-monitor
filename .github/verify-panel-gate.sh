#!/bin/bash
# Run on a disposable Armbian systemd target with panel-v1.6.1 and LAN HTTPS
# already configured. The legacy fixture password is entered at the prompt.
set -Eeuo pipefail
[[ $# == 3 && $3 == --disposable-armbian ]] ||
    { echo "Usage: verify-panel-gate.sh TARBALL TAG --disposable-armbian" >&2; exit 2; }
[[ $EUID == 0 && $(ps -p 1 -o comm=) == systemd && -r /etc/armbian-release ]] ||
    { echo "Gate requires root and real systemd on a disposable Armbian target" >&2; exit 1; }

python3 -B - "$1" "$2" <<'PY'
from contextlib import closing
import getpass
import http.client
import json
from pathlib import Path
import secrets
import shutil
import ssl
import subprocess
import sys
import tempfile
import time

tarball, tag = sys.argv[1:]
app = Path("/opt/tx3-panel")
config = Path("/etc/tx3-panel/home-server.json")
legacy = Path("/etc/tx3-panel/panel-password")
lan = Path("/etc/tx3-panel-lan")
address = json.loads((lan / "config.json").read_text())["interface"].split("/")[0]
context = ssl.create_default_context(cafile=str(lan / "ca.crt"))
origin = f"https://{address}:9443"


def run(*args, **options):
    return subprocess.run(args, check=True, **options)


def request(method, path, expected, *, data=None, headers=None, tls=True):
    connection = (http.client.HTTPSConnection(address, 9443, timeout=20, context=context) if tls
                  else http.client.HTTPConnection("127.0.0.1", 8780, timeout=20))
    request_headers = {"Origin": origin if tls else "http://127.0.0.1:8780", **(headers or {})}
    if data is not None:
        request_headers["Content-Type"] = "application/json"
    with closing(connection):
        connection.request(method, path, json.dumps(data) if data is not None else None, request_headers)
        response = connection.getresponse()
        if response.status != expected:
            raise AssertionError(f"{method} {path} returned HTTP {response.status}, expected {expected}")
        return json.load(response), response.getheader("Set-Cookie")


def login(payload, username=None):
    result, cookie = request("POST", "/api/login", 200, data=payload)
    for flag in ("Secure", "HttpOnly", "SameSite=Strict"):
        assert flag in cookie
    if username:
        assert result["username"] == username
    return {"Cookie": cookie.split(";")[0], "X-CSRF-Token": result["csrf"]}


def login_legacy():
    headers = login({"password": legacy_password})
    request("POST", "/api/logout", 200, headers=headers)


def version():
    return (app / "VERSION").read_text().strip()


assert version() == "panel-v1.6.1", "Start with the packaged v1.6.1 baseline"
assert not config.is_symlink()
assert legacy.stat().st_mode & 0o777 == 0o600 and legacy.stat().st_uid == 0
legacy_password = getpass.getpass("Legacy fixture password: ")
legacy_bytes = legacy.read_bytes()
login_legacy()
accounts = []
with tempfile.TemporaryDirectory(prefix="tx3-gate-") as temp:
    work = Path(temp)
    config_copy = work / "original-home-config"
    if config.exists():
        run("cp", "-a", str(config), str(config_copy))
    try:
        password = secrets.token_urlsafe(28)
        suffix = secrets.token_hex(4)
        for kind in ("admin", "ordinary", "locked", "expired"):
            name = f"tx3gate-{kind}-{suffix}"
            groups = ["-G", "sudo"] if kind != "ordinary" else []
            run("useradd", "--no-create-home", "--shell", "/bin/bash", *groups, name)
            accounts.append(name)
            run("chpasswd", input=f"{name}:{password}\n", text=True)
        admin, ordinary, locked, expired = accounts
        run("passwd", "-l", locked, stdout=subprocess.DEVNULL)
        run("chage", "-E", "0", expired)

        unpacked = work / "artifact"
        unpacked.mkdir()
        run("tar", "-xzf", tarball, "-C", str(unpacked))
        packaged = unpacked / "control-panel"
        broken = work / "broken"
        shutil.copytree(packaged, broken)
        helper = broken / "suite/control-panel/helper.py"
        source = helper.read_text()
        assert '{"ready": preflight()}' in source
        helper.write_text(source.replace('{"ready": preflight()}', '{"ready": False}'))
        failure = subprocess.run(["bash", str(broken / "install.sh")])
        assert failure.returncode and version() == "panel-v1.6.1"
        login_legacy()

        run("bash", str(packaged / "install.sh"))
        assert version() == tag
        assert legacy.read_bytes() == legacy_bytes
        assert legacy.stat().st_mode & 0o777 == 0o600 and legacy.stat().st_uid == 0
        for unit in ("tx3-panel.service", "tx3-panel-helper.socket"):
            run("systemctl", "is-active", "--quiet", unit)
        pid = int(run("systemctl", "show", "-p", "MainPID", "--value", "tx3-panel.service",
                      capture_output=True, text=True).stdout)
        import pwd
        uid = pwd.getpwnam("tx3-panel").pw_uid
        fields = dict(line.split(":", 1) for line in Path(f"/proc/{pid}/status").read_text().splitlines())
        assert fields["Uid"].split() == [str(uid)] * 4 and fields["NoNewPrivs"].strip() == "1"
        for option, expected in (("ProtectSystem", "strict"), ("ProtectHome", "yes"), ("PrivateTmp", "yes")):
            state = run("systemctl", "show", "-p", option, "--value", "tx3-panel.service",
                        capture_output=True, text=True).stdout.strip()
            assert state == expected, option

        config.write_text('{"router_host":"127.0.0.1"}')
        config.chmod(0o600)
        assert subprocess.run(["runuser", "-u", "tx3-panel", "--", "test", "-r", str(config)]).returncode == 1
        valid = {"username": admin, "password": password}
        request("GET", "/", 200, tls=False)
        request("POST", "/api/login", 403, data=valid, tls=False)
        request("POST", "/api/login", 403, data=valid, headers={"Origin": "https://example.invalid"})
        request("POST", "/api/login", 400, data={"password": legacy_password})
        denied, _ = request("POST", "/api/login", 401, data={**valid, "password": "invalid"})
        request("POST", "/api/login", 429, data=valid)
        time.sleep(1.2)
        assert request("POST", "/api/login", 401, data={"username": ordinary, "password": password})[0] == denied
        time.sleep(2.2)
        assert request("POST", "/api/login", 401, data={"username": locked, "password": password})[0] == denied
        time.sleep(4.2)
        assert request("POST", "/api/login", 401, data={"username": expired, "password": password})[0] == denied
        time.sleep(8.2)
        headers = login(valid, admin)
        assert request("GET", "/api/session", 200, headers=headers)[0]["username"] == admin
        request("POST", "/api/jobs", 403, data={"action": "journal-usage"},
                headers={**headers, "X-CSRF-Token": "invalid"})
        for path in ("/api/backup/status", "/api/optimization", "/api/home-server"):
            request("GET", path, 200, headers=headers)
        resources, _ = request("GET", "/api/resources", 200, headers=headers)
        assert resources["home_server"]["cr8806"]["host"] == "127.0.0.1"
        config.write_text("invalid fixture JSON")
        time.sleep(16)
        resources, _ = request("GET", "/api/resources", 200, headers=headers)
        assert resources["ram"]["total"] > 0 and resources["cpu"]["cores"] and resources["services"]
        assert resources["home_server"]["cr8806"]["state"] == "unavailable"
        assert resources["home_server"]["tailscale"]["state"]

        run("passwd", "-l", admin, stdout=subprocess.DEVNULL)
        request("POST", "/api/jobs", 403, data={"action": "journal-usage"}, headers=headers)
        run("passwd", "-u", admin, stdout=subprocess.DEVNULL)
        request("POST", "/api/logout", 200, headers=headers)
        request("GET", "/api/session", 401, headers=headers)
        headers = login(valid, admin)
        print("Waiting for the installed 30-minute session to expire", flush=True)
        time.sleep(1801)
        request("GET", "/api/session", 401, headers=headers)

        run("bash", str(app / "install.sh"), "--rollback")
        assert version() == "panel-v1.6.1" and legacy.read_bytes() == legacy_bytes
        login_legacy()
    finally:
        if config_copy.exists():
            run("cp", "-a", "--remove-destination", str(config_copy), str(config))
        else:
            config.unlink(missing_ok=True)
        for name in accounts:
            run("userdel", name)
print(f"Packaged Armbian gate passed for {tag}")
PY
