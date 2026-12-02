import http.client
import ipaddress
import json
import ssl
import subprocess
import sys
import tempfile
import threading
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import access
import configure
import server


class AccessTest(unittest.TestCase):
    def test_chosen_password_and_legacy_credential(self):
        password = "tx3 owner secure phrase"
        credential = access.protect(password)
        self.assertNotIn(password.encode(), credential)
        verify = access.verifier(credential)
        self.assertTrue(verify(password.encode()))
        self.assertFalse(verify(b"wrong phrase"))
        self.assertNotEqual(credential, access.protect(password))
        self.assertTrue(access.verifier(b"a" * 32)(b"a" * 32))
        with self.assertRaises(ValueError):
            access.protect("short")

    def test_lan_selection_rejects_public_or_unassigned_ip(self):
        fixture = [{"addr_info": [{"local": "192.168.31.11", "prefixlen": 24, "scope": "global"}]}]
        with patch.object(configure.subprocess, "check_output", return_value=json.dumps(fixture).encode()):
            self.assertEqual(str(configure.discover("192.168.31.11")), "192.168.31.11/24")
            with self.assertRaises(ValueError):
                configure.discover("192.168.31.12")
        for value in ("8.8.8.8/24", "127.0.0.1/8", "192.168.31.11/32", "192.168.31.0/24"):
            with self.subTest(value=value), self.assertRaises(ValueError):
                access.lan_interface(value)

    def test_https_origin_secure_cookie_and_session_boundary(self):
        with tempfile.TemporaryDirectory() as path:
            certificate = Path(path) / "server.crt"
            key = Path(path) / "server.key"
            subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", str(key), "-out", str(certificate), "-days", "1",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"],
                           check=True, capture_output=True)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certificate, key)
            password = "tx3 test secure passphrase"
            with server.Panel(("127.0.0.1", 0), access.protect(password), "/unused") as panel, access.LanListener(
                panel, ipaddress.IPv4Interface("127.0.0.1/8"), context, port=0
            ) as lan:
                for listener in (panel, lan):
                    thread = threading.Thread(target=listener.serve_forever, daemon=True)
                    thread.start()
                    self.addCleanup(thread.join, 2)
                    self.addCleanup(listener.shutdown)
                self.assertFalse(lan.verify_request(None, ("192.168.31.11", 10)))
                client_context = ssl.create_default_context(cafile=str(certificate))

                def request(listener, method, path, **headers):
                    if listener is lan:
                        conn = http.client.HTTPSConnection("127.0.0.1", lan.server_port,
                                                           context=client_context, timeout=5)
                    else:
                        conn = http.client.HTTPConnection("127.0.0.1", panel.server_port, timeout=5)
                    body = None
                    if path == "/api/login":
                        body = json.dumps({"password": password})
                        headers["Content-Type"] = "application/json"
                    try:
                        conn.request(method, path, body=body, headers={"Host": listener.host, **headers})
                        response = conn.getresponse()
                        return response.status, response.getheader("Set-Cookie"), json.load(response)
                    finally:
                        conn.close()

                self.assertEqual(request(lan, "POST", "/api/login", Origin=server.ORIGIN)[0], 403)
                self.assertEqual(request(lan, "GET", "/api/session", Host="wrong.host")[0], 403)
                self.assertEqual(request(lan, "GET", "/api/session")[0], 401)
                status, cookie, payload = request(lan, "POST", "/api/login", Origin=lan.origin)
                self.assertEqual(status, 200)
                self.assertIn("; Secure", cookie)
                session = cookie.split(";")[0]
                self.assertEqual(request(lan, "GET", "/api/session", Cookie=session)[0], 200)
                self.assertEqual(request(panel, "GET", "/api/session", Cookie=session)[0], 401)
                self.assertEqual(request(lan, "POST", "/api/logout", Cookie=session, Origin=lan.origin)[0], 403)
                self.assertEqual(request(lan, "POST", "/api/logout", Cookie=session, Origin=lan.origin,
                                             **{"X-CSRF-Token": payload["csrf"]})[0], 200)
                self.assertEqual(request(lan, "GET", "/api/session", Cookie=session)[0], 401)

    def test_http_redirect_and_443_host_validation(self):
        with tempfile.TemporaryDirectory() as path:
            certificate = Path(path) / "server.crt"
            key = Path(path) / "server.key"
            subprocess.run(["/usr/bin/openssl", "req", "-x509", "-newkey", "rsa:2048", "-nodes",
                            "-keyout", str(key), "-out", str(certificate), "-days", "1",
                            "-subj", "/CN=127.0.0.1", "-addext", "subjectAltName=IP:127.0.0.1"],
                           check=True, capture_output=True)
            context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
            context.load_cert_chain(certificate, key)
            with server.Panel(("127.0.0.1", 0), access.protect("tx3 test secure passphrase"), "/unused") as panel, \
                 access.LanListener(panel, ipaddress.IPv4Interface("127.0.0.1/8"), context, port=0) as lan, \
                 access.LanRedirectListener(ipaddress.IPv4Interface("127.0.0.1/8"), port=0) as redir:
                for listener in (panel, lan, redir):
                    thread = threading.Thread(target=listener.serve_forever, daemon=True)
                    thread.start()
                    self.addCleanup(thread.join, 2)
                    self.addCleanup(listener.shutdown)
                self.assertFalse(redir.verify_request(None, ("192.168.31.11", 10)))
                conn = http.client.HTTPConnection("127.0.0.1", redir.server_port, timeout=5)
                try:
                    conn.request("GET", "/?lang=en", headers={"Host": "127.0.0.1"})
                    resp = conn.getresponse()
                    self.assertEqual(resp.status, 301)
                    self.assertEqual(resp.getheader("Location"), "https://127.0.0.1/?lang=en")
                    self.assertIsNone(resp.getheader("Set-Cookie"))
                    conn.request("GET", "/", headers={"Host": "evil.example"})
                    self.assertEqual(conn.getresponse().status, 403)
                    conn.request("POST", "/api/login", headers={"Host": "127.0.0.1"})
                    self.assertEqual(conn.getresponse().status, 405)
                finally:
                    conn.close()
                self.doCleanups()
