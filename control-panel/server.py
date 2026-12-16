"""Loopback HTTP and optional LAN HTTPS control panel."""
import json
import logging
import os
import re
import secrets
import selectors
import socket
import subprocess
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from urllib.parse import parse_qs, urlparse

from access import lan_listeners
from adguard import fetch_summary as adguard_summary
from admin import ARCHIVE, dashboard_activity, inventory, validate
import cmdlog
import home_server
import nas
import panel_modules as modules
import maintenance as maint
from resources import Resources
from system_auth import USERNAME
from asf_summary import panel_summary
from update import update_info

HOST = "127.0.0.1:8780"
ORIGIN = f"http://{HOST}"
ACTION = "journal-usage"
SESSION_SECONDS = 1800
LOGIN_BACKOFF_MAX = 8
LOGIN_IDLE_RESET = 60
LOGIN_TRACKED_SOURCES = 256
STATIC_ROOT = Path(__file__).with_name("static")
ASSETS = {
    "/modules.js": ("modules.js", "text/javascript; charset=utf-8"),
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


def helper_request(path, payload, timeout=8):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(timeout)
        connection.connect(path)
        connection.sendall(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        with connection.makefile("rb") as reply:
            raw = reply.readline(131072)
            try:
                data = json.loads(raw)
            except ValueError:
                raise ValueError("Helper returned invalid or empty response") from None
    if isinstance(data, dict) and set(data) == {"error"} and isinstance(data["error"], str):
        raise ValueError(data["error"])
    if not isinstance(data, dict):
        raise ValueError("Invalid helper reply")
    return data


def admin_result(path, payload, timeout=1900):
    data = helper_request(path, payload, timeout=timeout)
    allowed_keys = {
        "local", "cloud", "cloud_known", "rclone_recovery", "maintenance",
        "rclone_remotes", "rclone_mode", "backup_status", "recovery_key",
        "optimization", "wireless", "reboot", "shutdown", "encryption",
        "baseline", "schedule", "lifecycle", "deleted", "imported", "synced", "usage",
    }
    if not isinstance(data, dict) or set(data) - allowed_keys:
        raise ValueError("Invalid helper reply")
    if "rclone_recovery" in data and data["rclone_recovery"] not in ("unconfigured", "verified", "failed"):
        raise ValueError("Invalid Rclone recovery state")
    if "cloud_known" in data and type(data["cloud_known"]) is not bool:
        raise ValueError("Invalid cloud inventory state")
    if "local" in data or "cloud" in data:
        for key in ("local", "cloud"):
            names = data.get(key)
            if not isinstance(names, list) or len(names) > 30 or any(
                not isinstance(name, str) or not ARCHIVE.fullmatch(name) for name in names
            ):
                raise ValueError("Invalid backup inventory")
    return data


def account_request(path, action, username, **fields):
    try:
        return helper_request(path, {"action": action, "username": username, **fields}) == {"authorized": True}
    except (OSError, ValueError):
        return False


def run_job(job_id, path, payload, username):
    action = payload["action"]
    started = time.monotonic()
    cmd_desc = f"helper:{action}"
    try:
        cmdlog.record(action, cmd_desc, "running", job_id=job_id)
    except OSError:
        pass
    try:
        data = admin_result(path, {"action": "authorized-job", "username": username, "job": payload})
        result = {"state": "succeeded", **data}
        exit_code = 0
    except (OSError, ValueError) as error:
        result = {"state": "failed"}
        exit_code = 1
        data = {"error": str(error)}
    duration_ms = round((time.monotonic() - started) * 1000)
    sensitive_actions = {
        "backup-password", "backup-encryption-enable", "backup-password-rotate",
        "recovery-key-export", "recovery-key-import", "recovery-key-sync", "rclone-save",
    }
    log_output = ""
    if isinstance(data, dict):
        if action in sensitive_actions and exit_code == 0:
            log_output = json.dumps({"ok": True})
        else:
            log_output = json.dumps(data, ensure_ascii=False)
    try:
        cmdlog.record(
            action, cmd_desc, result["state"],
            exit_code=exit_code, duration_ms=duration_ms,
            output=log_output,
            job_id=job_id,
        )
    except OSError:
        pass
    logging.info("job=%s action=%s state=%s", job_id, action, result["state"])
    return result


class Panel(HTTPServer):
    def __init__(self, address, helper_path):
        super().__init__(address, Handler)
        self.host = HOST
        self.origin = ORIGIN
        self.secure = False
        self.proxy_host = None
        try:
            name = (Path(__file__).parent / 'tailscale-host').read_text().strip()
            if re.fullmatch(r'[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.[a-z0-9](?:[a-z0-9-]{0,61}[a-z0-9])?\.ts\.net', name):
                self.proxy_host = name + ':9443'
        except OSError:
            pass
        self.panel = self
        self.helper_path = helper_path
        self.sessions = OrderedDict()
        self.jobs = OrderedDict()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.login_attempts = OrderedDict()
        self.login_budget = 8
        self.login_budget_at = time.monotonic()
        self.resources = Resources()
        self.snapshot = None
        self.sampled_at = 0
        self.activity = None
        self.activity_at = -20
        self.adguard = None
        self.adguard_at = -5
        self.asf = None
        self.asf_at = -30
        self.home_server_data = None
        self.home_server_at = 0

    def sample_adguard(self, now):
        if not modules.enabled("adguard"):
            self.adguard = None
        elif now - self.adguard_at >= 5:
            self.adguard = home_server.collect("AdGuard", adguard_summary, None)
            self.adguard_at = now

    def home_server_snapshot(self):
        now = time.monotonic()
        self.sample_adguard(now)
        if self.home_server_data is None or now - self.home_server_at >= 15:
            self.home_server_data = home_server.collect(
                "Home Server",
                lambda: home_server.collect_home_server(
                    lambda: helper_request(self.helper_path, {"action": "home-config"}, timeout=2)["config"],
                    self.adguard, modules.enabled, modules.read()["network"]["router"],
                ),
                {"cr8806": {"state": "unavailable"}, "tailscale": {"state": "unavailable"}},
            )
            self.home_server_at = now
        return self.home_server_data

    def resource_snapshot(self):
        now = time.monotonic()
        if self.snapshot is None or now - self.sampled_at >= 2:
            self.snapshot = self.resources.snapshot()
            self.sampled_at = now
        services = {k:v for k,v in self.snapshot["services"].items()
                    if k not in modules.UNITS or modules.enabled(modules.UNITS[k])}
        if now - self.activity_at >= 20:
            self.activity = home_server.collect("Service activity", lambda: dashboard_activity(services), None)
            self.activity_at = now
        if now - self.asf_at >= 30:
            self.asf = (home_server.collect("ASF", panel_summary, None)
                        if modules.enabled("asf") and services.get("asf.service") == "active" else None)
            self.asf_at = now
        home = self.home_server_snapshot()
        return self.snapshot | {
            "services": services,
            "activity": self.activity,
            "adguard": self.adguard,
            "asf": self.asf,
            "home_server": home,
        }

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(5)
        return connection, address

    def server_close(self):
        super().server_close()
        self.executor.shutdown(wait=False, cancel_futures=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        # Request URLs and headers may contain user-supplied secrets.
        pass

    def reply(self, status, data, cookie=None, retry_after=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if retry_after is not None:
            self.send_header("Retry-After", str(retry_after))
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def reject(self, status):
        self.reply(status, {"error": HTTPStatus(status).phrase})

    def valid_host(self):
        hosts = self.headers.get_all("Host") or []
        accepted = getattr(self.server, "accepted_hosts", {self.server.host})
        return len(hosts) == 1 and (hosts[0] in accepted or self.proxy_request())

    def proxy_request(self):
        host = getattr(self.server, 'proxy_host', None)
        return bool(host and self.client_address[0] == '127.0.0.1' and
                    self.headers.get_all('Host') == [host] and
                    self.headers.get_all('X-Forwarded-Proto') == ['https'])

    def request_origin(self):
        return 'https://' + self.server.proxy_host if self.proxy_request() else self.server.origin

    def session(self):
        if not self.server.secure and not self.proxy_request():
            return None, None
        headers = self.headers.get_all("Cookie", [])
        if len(headers) != 1:
            return None, None
        try:
            cookie = SimpleCookie(headers[0])
            token = cookie["tx3_session"].value
        except (CookieError, KeyError):
            return None, None
        entry = self.server.panel.sessions.get(token)
        if entry and entry[0] > time.monotonic():
            if entry[2] == self.request_origin():
                return token, entry[1]
            return None, None
        self.server.panel.sessions.pop(token, None)
        return None, None

    def body(self):
        length = self.headers.get_all("Content-Length") or []
        if (self.headers.get("Transfer-Encoding") is not None or
                self.headers.get_all("Content-Type") != ["application/json"] or
                len(length) != 1 or not re.fullmatch(r"[0-9]{1,5}", length[0]) or
                not 0 < int(length[0]) <= 65536):
            raise ValueError
        size = int(length[0])
        raw = self.rfile.read(size)
        if len(raw) != size:
            raise ValueError
        try:
            data = json.loads(raw.decode("utf-8"))
        except RecursionError as error:
            raise ValueError from error
        if not isinstance(data, dict):
            raise ValueError
        return data

    def asset(self, filename, content_type):
        try:
            body = (STATIC_ROOT / filename).read_bytes()
        except OSError:
            return self.reject(404)
        self.send_response(200)
        self.send_header("Content-Type", content_type)
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Content-Security-Policy", "default-src 'self'; "
                         "object-src 'none'; base-uri 'none'; frame-ancestors 'none'; form-action 'self'")
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        if not self.valid_host():
            return self.reject(403)
        if self.path == "/favicon.ico":
            self.send_response(204)
            self.end_headers()
            return
        if self.path == "/" and not self.server.secure and not self.proxy_request():
            return self.reply(200, {"status": "ok", "message": "Open Control Panel over HTTPS to sign in."})
        if self.path in ASSETS:
            return self.asset(*ASSETS[self.path])
        token, csrf = self.session()
        if token is None:
            return self.reject(401)
        username = self.server.panel.sessions[token][3]
        if self.path == "/api/resources":
            return self.reply(200, self.server.panel.resource_snapshot())
        if self.path == "/api/home-server":
            return self.reply(200, self.server.panel.home_server_snapshot())
        if self.path == "/api/session":
            return self.reply(200, {"csrf": csrf, "username": username})
        if not account_request(self.server.panel.helper_path, "pam-authorize", username):
            return self.reject(403)
        if self.path == "/api/modules":
            return self.reply(200, {"config": modules.read(), "available": sorted(modules.available())})
        if self.path == "/api/optimization" and not modules.enabled("optimization"):
            return self.reject(404)
        if self.path.startswith("/api/backup/") and not modules.enabled("backup"):
            return self.reject(404)
        if self.path == "/api/nas":
            if not modules.enabled("nas"):
                return self.reject(404)
            return self.reply(200, nas.status())
        if self.path in ("/api/updates", "/api/updates/local"):
            return self.reply(200, update_info(check_github=self.path == "/api/updates"))
        if self.path == "/api/admin":
            return self.reply(200, inventory())
        if self.path == "/api/maintenance":
            return self.reply(200, maint.status())
        if self.path == "/api/backup/remotes":
            try:
                return self.reply(200, admin_result(self.server.panel.helper_path, {
                    "action": "authorized-job", "username": username, "job": {"action": "rclone-list"},
                }, timeout=8))
            except (OSError, ValueError):
                return self.reject(502)
        status_routes = {
            "/api/backup/status": ("backup-status", "backup_status"),
            "/api/optimization": ("optimization-status", "optimization"),
        }
        if self.path in status_routes:
            action, key = status_routes[self.path]
            try:
                data = admin_result(self.server.panel.helper_path, {
                    "action": "authorized-job", "username": username, "job": {"action": action},
                }, timeout=30)
                return self.reply(200, data[key])
            except (OSError, ValueError, KeyError):
                return self.reject(502)
        parsed = urlparse(self.path)
        if parsed.path == "/api/logs":
            params = parse_qs(parsed.query)
            errors_only = params.get("errors_only", ["0"])[0] == "1"
            try:
                limit = max(1, min(500, int(params.get("limit", ["100"])[0])))
            except ValueError:
                limit = 100
            return self.reply(200, cmdlog.read_logs(errors_only=errors_only, limit=limit))
        if parsed.path == "/api/logs/download":
            params = parse_qs(parsed.query)
            errors_only = params.get("errors_only", ["0"])[0] == "1"
            body = cmdlog.export_text(errors_only=errors_only).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/x-ndjson; charset=utf-8")
            self.send_header("Content-Disposition", 'attachment; filename="tx3-commands.jsonl"')
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            self.end_headers()
            self.wfile.write(body)
            return
        match = re.fullmatch(r"/api/jobs/([0-9a-f]{32})", self.path)
        entry = self.server.panel.jobs.get(match[1]) if match else None
        if entry is None or entry[0] != token:
            return self.reject(404)
        future = entry[1]
        self.reply(200, future.result() if future.done() else {"state": "running"})

    def do_POST(self):
        if not self.valid_host() or self.headers.get_all("Origin") != [self.request_origin()]:
            return self.reject(403)
        if self.path == "/api/login":
            return self.login()
        token, csrf = self.session()
        if token is None:
            return self.reject(401)
        if self.headers.get_all("X-CSRF-Token") != [csrf]:
            return self.reject(403)
        if self.path == "/api/logout":
            del self.server.panel.sessions[token]
            logging.info("session ended")
            return self.reply(200, {}, self.cookie("", 0))
        if self.path == "/api/modules":
            username = self.server.panel.sessions[token][3]
            if not account_request(self.server.panel.helper_path, "pam-authorize", username):
                return self.reject(403)
            try:
                modules.save(self.body())
            except (ValueError, TypeError, TimeoutError):
                return self.reject(400)
            except OSError:
                return self.reject(500)
            panel = self.server.panel
            panel.snapshot = None
            panel.home_server_data = panel.asf = panel.adguard = panel.activity = None
            panel.asf_at = panel.adguard_at = panel.activity_at = -60
            logging.info("module preferences saved by %s", username)
            return self.reply(200, {"saved": True})
        if self.path == "/api/nas":
            if not modules.enabled("nas"):
                return self.reject(404)
            username = self.server.panel.sessions[token][3]
            if not account_request(self.server.panel.helper_path, "pam-authorize", username):
                return self.reject(403)
            try:
                data = self.body()
            except (ValueError, TypeError, TimeoutError):
                return self.reject(400)
            if data not in ({"action": "wake", "confirmed": True},
                            {"action": "shutdown", "confirmed": True}) or data.get("confirmed") is not True:
                return self.reject(400)
            action = data["action"]
            try:
                (nas.wake if action == "wake" else nas.shutdown)()
                success = True
            except (OSError, ValueError, subprocess.SubprocessError):
                success = False
            try:
                cmdlog.record("nas-" + action, "NAS " + action,
                              "succeeded" if success else "failed",
                              exit_code=0 if success else 1)
            except OSError:
                logging.warning("NAS command log write failed")
            return self.reply(200 if success else 502, {"accepted": success})
        if self.path != "/api/jobs":
            return self.reject(404)
        try:
            data = self.body()
            validate(data)
            module = modules.job_module(data)
            if module and not modules.enabled(module):
                return self.reject(403)
        except (ValueError, TypeError, TimeoutError):
            return self.reject(400)
        username = self.server.panel.sessions[token][3]
        if not account_request(self.server.panel.helper_path, "pam-authorize", username):
            return self.reject(403)
        supplied_ids = self.headers.get_all("X-Job-ID", [])
        if supplied_ids and (len(supplied_ids) != 1 or not re.fullmatch(r"[0-9a-f]{32}", supplied_ids[0])):
            return self.reject(400)
        job_id = supplied_ids[0] if supplied_ids else secrets.token_hex(16)
        jobs = self.server.panel.jobs
        if job_id in jobs:
            if jobs[job_id][0] != token:
                return self.reject(409)
            return self.reply(202, {"id": job_id})
        if jobs and not next(reversed(jobs.values()))[1].done():
            return self.reject(409)
        if len(jobs) >= 32:
            jobs.popitem(last=False)
        logging.info("job=%s action=%s state=accepted", job_id, data["action"])
        jobs[job_id] = (token, self.server.panel.executor.submit(run_job, job_id, self.server.panel.helper_path, data, username))
        self.reply(202, {"id": job_id})

    def cookie(self, token, max_age):
        return f"tx3_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={max_age}; Secure"

    def login_source(self):
        if self.proxy_request():
            # Serve removes incoming Tailscale identity headers and sets the verified login
            # for user-owned nodes. Keep tagged/identity-less nodes in a separate bucket.
            identity = self.headers.get_all("Tailscale-User-Login", [])
            if len(identity) == 1 and re.fullmatch(r"[!-~]{1,256}", identity[0]):
                return ("serve", identity[0].lower())
            return ("serve", None)
        return ("direct", self.client_address[0])

    def login(self):
        if not self.server.secure and not self.proxy_request():
            return self.reject(403)
        panel = self.server.panel
        attempts = panel.login_attempts
        source = self.login_source()
        now = time.monotonic()
        previous = attempts.get(source)
        if previous and now < previous[1]:
            retry_after = max(1, int(previous[1] - now + 0.999))
            return self.reply(429, {"error": HTTPStatus(429).phrase}, retry_after=retry_after)
        try:
            data = self.body()
        except (ValueError, TimeoutError):
            return self.reject(400)
        username, password = data.get("username"), data.get("password")
        if set(data) != {"username", "password"} or not isinstance(username, str) or not isinstance(password, str):
            return self.reject(400)
        panel.login_budget = min(8, panel.login_budget + (now - panel.login_budget_at) / 2)
        panel.login_budget_at = now
        if panel.login_budget < 1:
            return self.reply(429, {"error": HTTPStatus(429).phrase}, retry_after=2)
        panel.login_budget -= 1
        if not (USERNAME.fullmatch(username) and
                account_request(panel.helper_path, "pam-login", username, password=password)):
            delay = 1
            if previous and now - previous[1] < LOGIN_IDLE_RESET:
                delay = min(previous[0] * 2, LOGIN_BACKOFF_MAX)
            attempts[source] = (delay, time.monotonic() + delay)
            attempts.move_to_end(source)
            if len(attempts) > LOGIN_TRACKED_SOURCES:
                attempts.popitem(last=False)
            logging.info("login denied")
            return self.reject(401)
        attempts.pop(source, None)
        old, _ = self.session()
        self.server.panel.sessions.pop(old, None)
        sessions = self.server.panel.sessions
        if len(sessions) >= 16:
            sessions.popitem(last=False)
        token, csrf = secrets.token_hex(32), secrets.token_hex(32)
        sessions[token] = (time.monotonic() + SESSION_SECONDS, csrf, self.request_origin(), username)
        logging.info("login accepted")
        self.reply(200, {"csrf": csrf, "username": username}, self.cookie(token, SESSION_SECONDS))


def serve(panel):
    try:
        listeners = lan_listeners(panel)
    except (OSError, ValueError, TypeError, KeyError) as error:
        logging.error("LAN HTTPS unavailable: %s", error)
        listeners = []
    if not listeners:
        panel.serve_forever()
        return
    for listener in listeners:
        if hasattr(listener, "origin"):
            logging.info("LAN HTTPS listening on %s", listener.origin)
        else:
            logging.info("LAN HTTP redirect listening on http://%s", listener.target_host)
    with selectors.DefaultSelector() as selector:
        try:
            for listener in (panel, *listeners):
                listener.timeout = 0
                selector.register(listener, selectors.EVENT_READ)
            while True:
                for event, _ in selector.select():
                    event.fileobj.handle_request()
        finally:
            for listener in listeners:
                listener.server_close()


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run the panel as an unprivileged user")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with Panel(("127.0.0.1", 8780), "/run/tx3-panel-helper.sock") as panel:
        serve(panel)
