"""Credential validation and HTTPS listener for an explicitly enabled LAN."""
import hashlib
import hmac
import ipaddress
import json
import secrets
import ssl
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, HTTPServer
from pathlib import Path

LAN_DIR = Path("/etc/tx3-panel-lan")
LAN_HTTP_PORT = 80
LAN_HTTPS_PORT = 443
LAN_PORT = 9443
LAN_PORTS = (LAN_HTTPS_PORT, LAN_PORT)
PRIVATE = tuple(ipaddress.ip_network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
PREFIX = b"pbkdf2-sha256:"
ITERATIONS = 600000


def protect(password):
    value = password.encode("utf-8")
    if len(password) < 8 or len(value) > 128 or not password.strip():
        raise ValueError("Use at least 8 characters and at most 128 UTF-8 bytes")
    salt = secrets.token_bytes(16)
    digest = hashlib.pbkdf2_hmac("sha256", value, salt, ITERATIONS)
    return PREFIX + salt.hex().encode() + b":" + digest.hex().encode()


def verifier(credential):
    if credential.startswith(PREFIX):
        salt, expected = (bytes.fromhex(part.decode("ascii")) for part in credential[len(PREFIX):].split(b":"))
        if len(salt) != 16 or len(expected) != 32:
            raise ValueError("Invalid password credential")
        return lambda candidate: len(candidate) <= 128 and hmac.compare_digest(
            hashlib.pbkdf2_hmac("sha256", candidate, salt, ITERATIONS), expected)
    if len(credential) < 32:
        raise ValueError("Invalid legacy credential")
    return lambda candidate: hmac.compare_digest(candidate, credential)


def lan_interface(value):
    interface = ipaddress.IPv4Interface(value)
    if not any(interface.network.subnet_of(block) for block in PRIVATE):
        raise ValueError("LAN must be an RFC1918 private IPv4 subnet")
    if interface.network.prefixlen > 30 or interface.ip in (interface.network.network_address,
                                                              interface.network.broadcast_address):
        raise ValueError("Expected a host address in a LAN subnet")
    return interface


class LanListener(HTTPServer):
    def __init__(self, panel, interface, context, port=LAN_PORT):
        super().__init__((str(interface.ip), port), panel.RequestHandlerClass)
        self.panel = panel
        self.network = interface.network
        self.tls = context
        self.host = str(interface.ip) if self.server_port == LAN_HTTPS_PORT else f"{interface.ip}:{self.server_port}"
        self.accepted_hosts = (
            {str(interface.ip), f"{interface.ip}:{LAN_HTTPS_PORT}"}
            if self.server_port == LAN_HTTPS_PORT
            else {self.host}
        )
        self.origin = f"https://{self.host}"
        self.secure = True

    def get_request(self):
        connection, address = super().get_request()
        try:
            connection.settimeout(4)
            return self.tls.wrap_socket(connection, server_side=True, do_handshake_on_connect=False), address
        except OSError:
            connection.close()
            raise

    def verify_request(self, request, address):
        return ipaddress.IPv4Address(address[0]) in self.network

    def handle_error(self, request, client_address):
        # Browsers may terminate a connection before HTTP, for example during certificate setup.
        import sys
        if isinstance(sys.exc_info()[1], (ConnectionError, TimeoutError, ssl.SSLError)):
            return
        super().handle_error(request, client_address)


class RedirectHandler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def _redirect(self, send_body):
        hosts = self.headers.get_all("Host") or []
        if len(hosts) != 1 or hosts[0] not in self.server.accepted_hosts:
            self.send_response(HTTPStatus.FORBIDDEN)
            self.send_header("Content-Length", "0")
            self.send_header("Cache-Control", "no-store")
            self.end_headers()
            return
        location = f"https://{self.server.target_host}{self.path}"
        self.send_response(HTTPStatus.MOVED_PERMANENTLY)
        self.send_header("Location", location)
        self.send_header("Content-Length", "0")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.end_headers()

    def do_GET(self):
        self._redirect(True)

    def do_HEAD(self):
        self._redirect(False)

    def do_POST(self):
        self.send_response(HTTPStatus.METHOD_NOT_ALLOWED)
        self.send_header("Allow", "GET, HEAD")
        self.send_header("Content-Length", "0")
        self.end_headers()


class LanRedirectListener(HTTPServer):
    def __init__(self, interface, port=LAN_HTTP_PORT):
        super().__init__((str(interface.ip), port), RedirectHandler)
        self.network = interface.network
        self.target_host = str(interface.ip)
        self.accepted_hosts = {str(interface.ip), f"{interface.ip}:{self.server_port}"}

    def get_request(self):
        connection, address = super().get_request()
        connection.settimeout(4)
        return connection, address

    def verify_request(self, request, address):
        return ipaddress.IPv4Address(address[0]) in self.network


def lan_listeners(panel):
    config = LAN_DIR / "config.json"
    if not config.exists():
        return []
    interface = lan_interface(json.loads(config.read_text())["interface"])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(LAN_DIR / "server.crt", LAN_DIR / "server.key")
    return [
        LanListener(panel, interface, context, port=LAN_HTTPS_PORT),
        LanListener(panel, interface, context, port=LAN_PORT),
        LanRedirectListener(interface, port=LAN_HTTP_PORT),
    ]


def lan_listener(panel):
    listeners = lan_listeners(panel)
    return listeners[1] if len(listeners) > 1 else None
