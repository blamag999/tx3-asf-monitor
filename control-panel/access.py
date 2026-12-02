"""Credential validation and HTTPS listener for an explicitly enabled LAN."""
import hashlib
import hmac
import ipaddress
import json
import secrets
import ssl
from http.server import HTTPServer
from pathlib import Path

LAN_DIR = Path("/etc/tx3-panel-lan")
LAN_PORT = 9443
PRIVATE = tuple(ipaddress.ip_network(block) for block in ("10.0.0.0/8", "172.16.0.0/12", "192.168.0.0/16"))
PREFIX = b"pbkdf2-sha256:"
ITERATIONS = 600000


def protect(password):
    value = password.encode("utf-8")
    if not 12 <= len(password) or len(value) > 128 or not password.strip():
        raise ValueError("Use at least 12 characters and at most 128 UTF-8 bytes")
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
        self.host = f"{interface.ip}:{self.server_port}"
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


def lan_listener(panel):
    config = LAN_DIR / "config.json"
    if not config.exists():
        return None
    interface = lan_interface(json.loads(config.read_text())["interface"])
    context = ssl.SSLContext(ssl.PROTOCOL_TLS_SERVER)
    context.minimum_version = ssl.TLSVersion.TLSv1_2
    context.load_cert_chain(LAN_DIR / "server.crt", LAN_DIR / "server.key")
    return LanListener(panel, interface, context)
