"""Loopback HTTP API for an administrator connected through an SSH tunnel."""
import hmac
import json
import logging
import os
import re
import secrets
import socket
import time
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from http import HTTPStatus
from http.cookies import CookieError, SimpleCookie
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

from admin import ARCHIVE, inventory, validate
from resources import Resources
from update import update_info

HOST = "127.0.0.1:8780"
ORIGIN = f"http://{HOST}"
ACTION = "journal-usage"
SESSION_SECONDS = 1800
STATIC_ROOT = Path(__file__).with_name("static")
ASSETS = {
    "/": ("index.html", "text/html; charset=utf-8"),
    "/dashboard.css": ("dashboard.css", "text/css; charset=utf-8"),
    "/admin.js": ("admin.js", "text/javascript; charset=utf-8"),
    "/dashboard.js": ("dashboard.js", "text/javascript; charset=utf-8"),
}


def journal_usage(path):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(7)
        connection.connect(path)
        connection.sendall(b"journal-usage\n")
        with connection.makefile("rb") as reply:
            usage = reply.readline(32)
    if not re.fullmatch(rb"[0-9.]+[BKMGTPE]?\n", usage):
        raise ValueError("Invalid helper reply")
    return usage.decode("ascii").strip()


def admin_result(path, payload):
    with socket.socket(socket.AF_UNIX) as connection:
        connection.settimeout(1900)
        connection.connect(path)
        connection.sendall(json.dumps(payload, separators=(",", ":")).encode() + b"\n")
        with connection.makefile("rb") as reply:
            data = json.loads(reply.readline(4096))
    if not isinstance(data, dict) or set(data) - {"changes", "allowed", "local", "cloud"}:
        raise ValueError("Invalid helper reply")
    if "changes" in data and (
        not isinstance(data["changes"], list)
        or not all(isinstance(item, str) and re.fullmatch(r"(?:Inst|Remv) [A-Za-z0-9.+:-]+", item)
                   for item in data["changes"])
        or type(data.get("allowed")) is not bool
    ):
        raise ValueError("Invalid package plan")
    if "local" in data or "cloud" in data:
        for key in ("local", "cloud"):
            names = data.get(key)
            if not isinstance(names, list) or len(names) > 30 or any(
                not isinstance(name, str) or not ARCHIVE.fullmatch(name) for name in names
            ):
                raise ValueError("Invalid backup inventory")
    return data


def run_job(job_id, path, payload):
    action = payload["action"]
    try:
        data = {"usage": journal_usage(path)} if action == ACTION else admin_result(path, payload)
        result = {"state": "succeeded", **data}
    except (OSError, ValueError):
        result = {"state": "failed"}
    logging.info("job=%s action=%s state=%s", job_id, action, result["state"])
    return result


class Panel(HTTPServer):
    def __init__(self, address, password, helper_path):
        super().__init__(address, Handler)
        self.password = password
        self.helper_path = helper_path
        self.sessions = OrderedDict()
        self.jobs = OrderedDict()
        self.executor = ThreadPoolExecutor(max_workers=1)
        self.next_login = 0
        self.resources = Resources()
        self.snapshot = None
        self.sampled_at = 0

    def resource_snapshot(self):
        now = time.monotonic()
        if self.snapshot is None or now - self.sampled_at >= 2:
            self.snapshot = self.resources.snapshot()
            self.sampled_at = now
        return self.snapshot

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

    def reply(self, status, data, cookie=None):
        body = json.dumps(data).encode()
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        if cookie:
            self.send_header("Set-Cookie", cookie)
        self.end_headers()
        self.wfile.write(body)

    def reject(self, status):
        self.reply(status, {"error": HTTPStatus(status).phrase})

    def valid_host(self):
        return self.headers.get_all("Host") == [HOST]

    def session(self):
        try:
            cookie = SimpleCookie(self.headers.get("Cookie", ""))
            token = cookie["tx3_session"].value
        except (CookieError, KeyError):
            return None, None
        entry = self.server.sessions.get(token)
        if entry and entry[0] > time.monotonic():
            return token, entry[1]
        self.server.sessions.pop(token, None)
        return None, None

    def body(self):
        length = self.headers.get_all("Content-Length") or []
        if (self.headers.get("Transfer-Encoding") is not None or
                self.headers.get_all("Content-Type") != ["application/json"] or
                len(length) != 1 or not re.fullmatch(r"[0-9]{1,4}", length[0]) or
                not 0 < int(length[0]) <= 1024):
            raise ValueError
        data = json.loads(self.rfile.read(int(length[0])))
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
        if self.path in ASSETS:
            return self.asset(*ASSETS[self.path])
        if not self.session()[0]:
            return self.reject(401)
        if self.path == "/api/resources":
            return self.reply(200, self.server.resource_snapshot())
        if self.path == "/api/updates":
            return self.reply(200, update_info())
        if self.path == "/api/admin":
            return self.reply(200, inventory())
        if self.path == "/api/session":
            return self.reply(200, {"csrf": self.session()[1]})
        match = re.fullmatch(r"/api/jobs/([0-9a-f]{32})", self.path)
        entry = self.server.jobs.get(match[1]) if match else None
        if entry is None or entry[0] != self.session()[0]:
            return self.reject(404)
        future = entry[1]
        self.reply(200, future.result() if future.done() else {"state": "running"})

    def do_POST(self):
        if not self.valid_host() or self.headers.get_all("Origin") != [ORIGIN]:
            return self.reject(403)
        if self.path == "/api/login":
            return self.login()
        token, csrf = self.session()
        if token is None:
            return self.reject(401)
        if self.headers.get_all("X-CSRF-Token") != [csrf]:
            return self.reject(403)
        if self.path == "/api/logout":
            del self.server.sessions[token]
            logging.info("session ended")
            return self.reply(200, {}, "tx3_session=; Path=/; Max-Age=0; HttpOnly; SameSite=Strict")
        if self.path != "/api/jobs":
            return self.reject(404)
        try:
            data = self.body()
            validate(data)
        except (ValueError, TimeoutError):
            return self.reject(400)
        jobs = self.server.jobs
        if jobs and not next(reversed(jobs.values()))[1].done():
            return self.reject(409)
        if len(jobs) >= 32:
            jobs.popitem(last=False)
        job_id = secrets.token_hex(16)
        logging.info("job=%s action=%s state=accepted", job_id, data["action"])
        jobs[job_id] = (token, self.server.executor.submit(run_job, job_id, self.server.helper_path, data))
        self.reply(202, {"id": job_id})

    def login(self):
        now = time.monotonic()
        if now < self.server.next_login:
            return self.reject(429)
        self.server.next_login = now + 1
        try:
            data = self.body()
        except (ValueError, TimeoutError):
            return self.reject(400)
        password = data.get("password")
        if (set(data) != {"password"} or not isinstance(password, str) or
                not hmac.compare_digest(password.encode("utf-8", errors="replace"), self.server.password)):
            logging.info("login denied")
            return self.reject(401)
        old, _ = self.session()
        self.server.sessions.pop(old, None)
        sessions = self.server.sessions
        if len(sessions) >= 16:
            sessions.popitem(last=False)
        token, csrf = secrets.token_hex(32), secrets.token_hex(32)
        sessions[token] = (now + SESSION_SECONDS, csrf)
        logging.info("login accepted")
        self.reply(200, {"csrf": csrf},
                   f"tx3_session={token}; Path=/; HttpOnly; SameSite=Strict; Max-Age={SESSION_SECONDS}")


if __name__ == "__main__":
    if os.geteuid() == 0:
        raise SystemExit("Run the panel as an unprivileged user")
    credential = Path(os.environ["CREDENTIALS_DIRECTORY"]) / "panel-password"
    password = credential.read_bytes().rstrip(b"\n")
    if len(password) < 32:
        raise SystemExit("Expected a panel password of at least 32 bytes")
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    with Panel(("127.0.0.1", 8780), password, "/run/tx3-panel-helper.sock") as panel:
        panel.serve_forever()
