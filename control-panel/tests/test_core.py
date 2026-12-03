import http.client
import io
import json
import os
import socket
import sys
import tempfile
import threading
import time
import unittest
from contextlib import closing
from email.message import Message
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import access
import configure
import helper
import server

PASSWORD = "test-only-" + "a" * 40


class CoreTest(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.backing = socket.socket(socket.AF_UNIX)
        self.addCleanup(self.backing.close)
        path = str(Path(temp.name) / "helper.sock")
        self.backing.bind(path)
        self.backing.listen()
        self.backing.settimeout(2)
        self.panel = server.Panel(("127.0.0.1", 0), PASSWORD.encode(), path)
        self.addCleanup(self.panel.server_close)
        runner = threading.Thread(target=self.panel.serve_forever, daemon=True)
        runner.start()
        self.addCleanup(runner.join, 2)
        self.addCleanup(self.panel.shutdown)

    def request(self, method, url, body=None, **headers):
        headers.setdefault("Host", server.HOST)
        if body is not None:
            headers["Content-Type"] = "application/json"
            body = json.dumps(body)
        with closing(http.client.HTTPConnection("127.0.0.1", self.panel.server_port, timeout=2)) as client:
            client.request(method, url, body=body, headers=headers)
            response = client.getresponse()
            return response.status, json.load(response), response.getheader("Set-Cookie")

    def login(self):
        status, data, cookie = self.request("POST", "/api/login",
                                            {"password": PASSWORD}, Origin=server.ORIGIN)
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        return {"Cookie": cookie.split(";")[0], "Origin": server.ORIGIN,
                "X-CSRF-Token": data["csrf"]}

    def test_auth_origin_csrf_and_logout(self):
        self.assertEqual(self.request("GET", "/api/session")[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"password": PASSWORD},
                                      Origin="https://example.org")[0], 403)
        self.assertEqual(self.request("POST", "/api/login", {"password": "wrong"},
                                      Origin=server.ORIGIN)[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"password": PASSWORD},
                                      Origin=server.ORIGIN)[0], 429)
        self.panel.login_attempts.clear()
        auth = self.login()
        self.assertEqual(self.request("GET", "/api/session", **auth)[0], 200)
        self.assertEqual(self.request("POST", "/api/jobs", {"action": server.ACTION},
                                      **(auth | {"X-CSRF-Token": "wrong"}))[0], 403)
        self.assertEqual(self.request("POST", "/api/jobs", {"action": server.ACTION},
                                      **(auth | {"Host": "example.org"}))[0], 403)
        self.assertEqual(self.request("POST", "/api/logout", **auth)[0], 200)
        self.assertEqual(self.request("GET", "/api/session", **auth)[0], 401)

    def test_backoff_proxy_scope_and_bounded_delay(self):
        self.panel.proxy_host = "node.example.ts.net:9443"
        proxy_headers = {
            "Host": self.panel.proxy_host, "Origin": f"https://{self.panel.proxy_host}",
            "X-Forwarded-Proto": "https", "Tailscale-User-Login": "owner@example.test",
        }
        source = ("serve", "owner@example.test")
        self.assertEqual(self.request("POST", "/api/login", {"password": "wrong"}, **proxy_headers)[0], 401)
        first = self.panel.login_attempts[source]
        self.assertEqual(first[0], 1)
        self.assertEqual(self.request("POST", "/api/login", {"password": PASSWORD}, **proxy_headers)[0], 429)
        self.assertEqual(self.panel.login_attempts[source], first)
        self.login()
        other_headers = proxy_headers | {"Tailscale-User-Login": "second@example.test"}
        status, result, cookie = self.request("POST", "/api/login", {"password": PASSWORD}, **other_headers)
        self.assertEqual(status, 200)
        self.assertIn("Secure", cookie)
        auth = {"Cookie": cookie.split(";")[0], "X-CSRF-Token": result["csrf"]}
        self.assertEqual(self.request("GET", "/api/session", **auth)[0], 401)
        self.assertEqual(self.request("GET", "/api/session", **(auth | other_headers))[0], 200)
        for delay in (2, 4, 8, 8):
            self.panel.login_attempts[source] = self.panel.login_attempts[source][0], time.monotonic() - 1
            self.assertEqual(self.request("POST", "/api/login", {"password": "wrong"}, **proxy_headers)[0], 401)
            self.assertEqual(self.panel.login_attempts[source][0], delay)

    def test_json_body_bounds(self):
        handler = object.__new__(server.Handler)
        for lengths, raw, extra in [
            (["2", "2"], b"{}", {}), (["1025"], b"{}", {}),
            (["3"], b"{}", {}), (["2"], b"{}", {"Transfer-Encoding": "chunked"}),
            (["2"], b"[]", {}), (["2"], bytes([255, 255]), {}),
        ]:
            with self.subTest(lengths=lengths, extra=extra):
                handler.headers = Message()
                for length in lengths:
                    handler.headers.add_header("Content-Length", length)
                handler.headers["Content-Type"] = "application/json"
                for key, value in extra.items():
                    handler.headers[key] = value
                handler.rfile = io.BytesIO(raw)
                with self.assertRaises(ValueError):
                    handler.body()

    def test_password_change_saves_hash_and_invalidates_all_sessions(self):
        action = {"current": PASSWORD, "new": "newpass8"}
        self.assertEqual(self.request("POST", "/api/password", action, Origin=server.ORIGIN)[0], 401)
        first = self.login()
        self.panel.login_attempts.clear()
        second = self.login()
        self.assertEqual(self.request("POST", "/api/password", action, **(
            first | {"X-CSRF-Token": "wrong"}
        ))[0], 403)
        self.assertEqual(self.request("POST", "/api/password", action | {"new": "short"}, **first)[0], 400)
        self.assertEqual(self.request("POST", "/api/password", action, **first)[0], 429)
        self.panel.next_password_change = 0

        def handle():
            for _ in range(2):
                with self.backing.accept()[0] as connection:
                    helper.handle(connection, os.getuid())

        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "panel-password"
            path.write_bytes(PASSWORD.encode() + b"\n")
            with patch.object(configure, "PASSWORD", path), patch.object(configure.os, "fchown"):
                worker = threading.Thread(target=handle, daemon=True)
                worker.start()
                self.assertEqual(self.request("POST", "/api/password", action | {"current": "wrong"}, **first)[0], 403)
                self.assertEqual(path.read_bytes(), PASSWORD.encode() + b"\n")
                self.panel.next_password_change = 0
                status, _, cookie = self.request("POST", "/api/password", action, **first)
                self.assertEqual(status, 200)
                self.assertIn("Max-Age=0", cookie)
                worker.join(2)
                self.assertFalse(worker.is_alive())
            stored = path.read_bytes().strip()
            self.assertNotIn(b"newpass8", stored)
            self.assertEqual(path.stat().st_mode & 0o777, 0o600)
            self.assertTrue(access.verifier(stored)(b"newpass8"))
            with server.Panel(("127.0.0.1", 0), stored, "/unused") as restarted:
                self.assertTrue(restarted.check_password(b"newpass8"))
                self.assertFalse(restarted.check_password(PASSWORD.encode()))

        for session in (first, second):
            self.assertEqual(self.request("GET", "/api/session", **session)[0], 401)
        self.panel.login_attempts.clear()
        self.assertEqual(self.request("POST", "/api/login", {"password": PASSWORD}, Origin=server.ORIGIN)[0], 401)
        self.panel.login_attempts.clear()
        self.assertEqual(self.request("POST", "/api/login", {"password": "newpass8"}, Origin=server.ORIGIN)[0], 200)

    def test_resources_require_session(self):
        self.assertEqual(self.request("GET", "/api/resources")[0], 401)
        auth = self.login()
        code, metrics, _ = self.request("GET", "/api/resources", **auth)
        self.assertEqual(code, 200)
        self.assertIn("cores", metrics["cpu"])
        self.assertGreater(metrics["ram"]["total"], 0)
        self.assertGreater(metrics["disk"]["total"], 0)

    def test_action_allowlist_and_busy_job(self):
        auth = self.login()
        for action in ({"action": "journal-usage --help"},
                       {"action": server.ACTION, "unit": "ssh.service"}):
            self.assertEqual(self.request("POST", "/api/jobs", action, **auth)[0], 400)
        action = {"action": server.ACTION}
        code, data, _ = self.request("POST", "/api/jobs", action, **auth)
        self.assertEqual(code, 202)
        url = "/api/jobs/" + data["id"]
        with self.backing.accept()[0] as connection:
            connection.settimeout(2)
            with connection.makefile("rb") as request:
                self.assertEqual(request.readline(), helper.ACTION)
            self.assertEqual(self.request("POST", "/api/jobs", action, **auth)[0], 409)
            self.assertEqual(self.request("GET", url, **auth)[1], {"state": "running"})
            self.panel.login_attempts.clear()
            self.assertEqual(self.request("GET", url, **self.login())[0], 404)
            connection.sendall(b"12M\n")
        for _ in range(50):
            _, result, _ = self.request("GET", url, **auth)
            if result["state"] != "running":
                break
            time.sleep(0.01)
        self.assertEqual(result, {"state": "succeeded", "usage": "12M"})

    def test_helper_failure_is_redacted(self):
        auth = self.login()
        code, data, _ = self.request("POST", "/api/jobs", {"action": server.ACTION}, **auth)
        self.assertEqual(code, 202)
        with self.backing.accept()[0] as connection:
            connection.settimeout(2)
            with connection.makefile("rb") as request:
                self.assertEqual(request.readline(), helper.ACTION)
            connection.sendall(b"secret-debug-output\n")
        url = "/api/jobs/" + data["id"]
        for _ in range(50):
            _, result, _ = self.request("GET", url, **auth)
            if result["state"] != "running":
                break
            time.sleep(0.01)
        self.assertEqual(result, {"state": "failed"})

    def test_helper_checks_peer_and_uses_fixed_command(self):
        for uid, request, expected in (
            (os.getuid() + 1, helper.ACTION, b"denied\n"),
            (os.getuid(), b"journal-usage --help\n", b"denied\n"),
            (os.getuid(), helper.ACTION, b"0B\n"),
        ):
            with self.subTest(request=request, uid=uid):
                peer, connection = socket.socketpair()
                with peer, connection, patch.object(helper.subprocess, "run") as run:
                    run.return_value.stdout = b"Archived and active journals take up 0B in the file system.\n"
                    peer.sendall(request)
                    helper.handle(connection, uid)
                    self.assertEqual(peer.recv(32), expected)
                    if expected == b"0B\n":
                        self.assertEqual(run.call_args.args[0],
                                         ["/usr/bin/journalctl", "--disk-usage", "--no-pager"])
                    else:
                        run.assert_not_called()


if __name__ == "__main__":
    unittest.main()
