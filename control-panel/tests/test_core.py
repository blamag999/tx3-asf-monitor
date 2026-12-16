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
        self.panel = server.Panel(("127.0.0.1", 0), path)
        self.panel.secure = True  # HTTP transport fixture; actual TLS lives in test_access.
        account = patch.object(server, "account_request", side_effect=lambda path, action, user, **fields:
                               user == "operator" and (action == "pam-authorize" or fields["password"] == PASSWORD))
        self.account = account.start()
        self.addCleanup(account.stop)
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
                                            {"username": "operator", "password": PASSWORD}, Origin=server.ORIGIN)
        self.assertEqual(status, 200)
        self.assertIn("HttpOnly", cookie)
        self.assertIn("SameSite=Strict", cookie)
        self.assertIn("Secure", cookie)
        self.assertEqual(data["username"], "operator")
        return {"Cookie": cookie.split(";")[0], "Origin": server.ORIGIN,
                "X-CSRF-Token": data["csrf"]}

    def test_auth_origin_csrf_and_logout(self):
        self.assertEqual(self.request("GET", "/api/session")[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": PASSWORD},
                                      Origin="https://example.org")[0], 403)
        self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": "wrong"},
                                      Origin=server.ORIGIN)[0], 401)
        self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": PASSWORD},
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
        self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": "wrong"}, **proxy_headers)[0], 401)
        first = self.panel.login_attempts[source]
        self.assertEqual(first[0], 1)
        self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": PASSWORD}, **proxy_headers)[0], 429)
        self.assertEqual(self.panel.login_attempts[source], first)
        self.login()
        other_headers = proxy_headers | {"Tailscale-User-Login": "second@example.test"}
        status, result, cookie = self.request("POST", "/api/login", {"username": "operator", "password": PASSWORD}, **other_headers)
        self.assertEqual(status, 200)
        self.assertIn("Secure", cookie)
        auth = {"Cookie": cookie.split(";")[0], "X-CSRF-Token": result["csrf"]}
        self.assertEqual(self.request("GET", "/api/session", **auth)[0], 401)
        self.assertEqual(self.request("GET", "/api/session", **(auth | other_headers))[0], 200)
        for delay in (2, 4, 8, 8):
            self.panel.login_attempts[source] = self.panel.login_attempts[source][0], time.monotonic() - 1
            self.assertEqual(self.request("POST", "/api/login", {"username": "operator", "password": "wrong"}, **proxy_headers)[0], 401)
            self.assertEqual(self.panel.login_attempts[source][0], delay)

    def test_json_body_bounds(self):
        handler = object.__new__(server.Handler)
        for lengths, raw, extra in [
            (["2", "2"], b"{}", {}), (["65537"], b"{}", {}),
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

    def test_session_expires_and_accounts_are_rechecked(self):
        auth = self.login()
        self.account.return_value = False
        self.account.side_effect = None
        self.assertEqual(self.request("POST", "/api/jobs", {"action": server.ACTION}, **auth)[0], 403)
        self.assertEqual(self.request("GET", "/api/admin", **auth)[0], 403)
        token = auth["Cookie"].partition("=")[2]
        self.panel.sessions[token] = (0, *self.panel.sessions[token][1:])
        self.assertEqual(self.request("GET", "/api/session", **auth)[0], 401)

    def test_resources_survive_home_server_and_adguard_failure(self):
        auth = self.login()
        with patch("server.helper_request", side_effect=PermissionError("internal secret")), \
             patch("server.adguard_summary", side_effect=OSError("internal secret")), \
             patch("panel_modules.available", return_value={"router", "nas", "tailscale", "adguard"}), \
             patch("home_server.collect_tailscale", return_value={"state": "online"}), \
             self.assertLogs(level="WARNING") as logs:
            code, metrics, _ = self.request("GET", "/api/resources", **auth)
        self.assertEqual(code, 200)
        self.assertGreater(metrics["ram"]["total"], 0)
        self.assertIn("cores", metrics["cpu"])
        self.assertIsNone(metrics["adguard"])
        self.assertEqual(metrics["home_server"]["cr8806"], {"state": "unavailable"})
        self.assertEqual(metrics["home_server"]["tailscale"], {"state": "online"})
        self.assertNotIn("internal secret", str(logs.output))

    def test_resources_require_session(self):
        self.assertEqual(self.request("GET", "/api/resources")[0], 401)
        auth = self.login()
        with patch("server.helper_request", return_value={"config": {}}), \
             patch("home_server.collect_cr8806", return_value={"state": "offline"}):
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
        job_id = "a" * 32
        code, data, _ = self.request("POST", "/api/jobs", action, **auth, **{"X-Job-ID": job_id})
        self.assertEqual((code, data), (202, {"id": job_id}))
        url = "/api/jobs/" + job_id
        with self.backing.accept()[0] as connection:
            connection.settimeout(2)
            with connection.makefile("rb") as request:
                self.assertEqual(json.loads(request.readline()), {"action": "authorized-job",
                    "username": "operator", "job": {"action": "journal-usage"}})
            self.assertEqual(self.request("POST", "/api/jobs", action, **auth)[0], 409)
            self.assertEqual(self.request("POST", "/api/jobs", action, **auth, **{"X-Job-ID": job_id})[:2],
                             (202, {"id": job_id}))
            self.assertEqual(self.request("GET", url, **auth)[1], {"state": "running"})
            self.panel.login_attempts.clear()
            other = self.login()
            self.assertEqual(self.request("GET", url, **other)[0], 404)
            self.assertEqual(self.request("POST", "/api/jobs", action, **other, **{"X-Job-ID": job_id})[0], 409)
            connection.sendall(b'{"usage":"12M"}\n')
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
                self.assertEqual(json.loads(request.readline()), {"action": "authorized-job",
                    "username": "operator", "job": {"action": "journal-usage"}})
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
