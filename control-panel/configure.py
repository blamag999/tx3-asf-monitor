"""Local owner configuration. Secrets are read from the terminal."""
import argparse
import fcntl
import getpass
import grp
import http.client
import ipaddress
import json
import os
import stat
import socket
import ssl
import subprocess
import tempfile
import time
from pathlib import Path

from access import LAN_DIR, LAN_HTTP_PORT, LAN_HTTPS_PORT, LAN_PORT, LAN_PORTS, PREFIX, lan_interface, protect, verifier
from adguard import ADGUARD_DIR, ADGUARD_URL, CREDENTIALS_PATH

PASSWORD = Path("/etc/tx3-panel/panel-password")


def atomic_write(path, contents, mode, group=0):
    with tempfile.NamedTemporaryFile(dir=path.parent, delete=False) as source:
        pending = Path(source.name)
        try:
            source.write(contents)
            source.flush()
            os.fchown(source.fileno(), 0, group)
            os.fchmod(source.fileno(), mode)
            os.replace(pending, path)
        finally:
            pending.unlink(missing_ok=True)


def replace_password(current, credential):
    if not credential.startswith(PREFIX):
        raise ValueError("Expected a password hash")
    verifier(credential)
    with PASSWORD.with_name(".password.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        previous = PASSWORD.read_bytes()
        if current is not None and not verifier(previous.rstrip(b"\n"))(current):
            return None
        atomic_write(PASSWORD, credential + b"\n", 0o600)
    return previous


def set_password():
    password = getpass.getpass("New Control Panel passphrase: ")
    if password != getpass.getpass("Confirm passphrase: "):
        raise ValueError("Passphrases differ")
    previous = replace_password(None, protect(password))
    try:
        subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
    except subprocess.CalledProcessError:
        atomic_write(PASSWORD, previous, 0o600)
        subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
        raise
    print("Passphrase updated")


def migrate_password(*, restart=True):
    """Preserve the existing passphrase while replacing its cleartext storage."""
    with PASSWORD.with_name(".password.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        descriptor = os.open(PASSWORD, os.O_RDONLY | os.O_NOFOLLOW | os.O_NONBLOCK)
        with os.fdopen(descriptor, "rb") as source:
            info = os.fstat(source.fileno())
            if info.st_uid != 0 or not stat.S_ISREG(info.st_mode) or info.st_mode & 0o077:
                raise ValueError("Panel credential must be a root-only regular file")
            previous = source.read(513)
        if len(previous) > 512:
            raise ValueError("Panel credential exceeds its size limit")
        original = previous.rstrip(b"\n")
        verifier(original)
        if original.startswith(PREFIX):
            return False
        try:
            credential = protect(original.decode("utf-8"))
        except UnicodeError:
            raise ValueError("Legacy panel credential is not valid UTF-8") from None
        atomic_write(PASSWORD, credential + b"\n", 0o600)
        if restart:
            try:
                subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
            except subprocess.CalledProcessError:
                atomic_write(PASSWORD, previous, 0o600)
                subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
                raise
        return True


def discover(address):
    address = str(ipaddress.IPv4Address(address))
    devices = json.loads(subprocess.check_output(["/usr/sbin/ip", "-j", "-4", "address", "show", "up"]))
    interfaces = [
        f"{address}/{info['prefixlen']}" for device in devices for info in device.get("addr_info", [])
        if info.get("scope") == "global" and info.get("local") == address
    ]
    if len(interfaces) != 1:
        raise ValueError("IPv4 address must be active on exactly one TX3 LAN interface")
    return lan_interface(interfaces[0])


def check_port_conflicts(address, ports=(LAN_HTTP_PORT, LAN_HTTPS_PORT, LAN_PORT)):
    result = subprocess.run(
        ["/usr/bin/ss", "-H", "-ltnp"],
        capture_output=True, text=True, check=False,
    )
    if result.returncode != 0:
        return
    for line in result.stdout.splitlines():
        parts = line.split()
        if len(parts) < 4:
            continue
        local = parts[3]
        for port in ports:
            if local in (f"{address}:{port}", f"0.0.0.0:{port}", f"*:{port}", f"[::]:{port}"):
                if "tx3-panel" not in line and "server.py" not in line:
                    raise ValueError(f"Port {port} is already in use: {local}")


def check_https(address, ca):
    context = ssl.create_default_context(cafile=str(ca))
    for port in LAN_PORTS:
        ok = False
        for _ in range(20):
            connection = http.client.HTTPSConnection(address, port, context=context, timeout=2)
            try:
                connection.request("GET", "/api/session")
                if connection.getresponse().status == 401:
                    ok = True
                    break
            except (OSError, http.client.HTTPException):
                time.sleep(0.5)
            finally:
                connection.close()
        if not ok:
            raise ValueError(f"HTTPS on port {port} did not pass its readiness check; see journalctl -u tx3-panel.service")
    connection = http.client.HTTPConnection(address, LAN_HTTP_PORT, timeout=2)
    try:
        connection.request("GET", "/")
        response = connection.getresponse()
        if response.status != 301 or response.getheader("Location") != f"https://{address}/":
            raise ValueError("HTTP port 80 redirect check failed")
    finally:
        connection.close()


def enable_lan(address):
    interface = discover(address)
    check_port_conflicts(str(interface.ip))
    panel_group = grp.getgrnam("tx3-panel").gr_gid
    LAN_DIR.mkdir(mode=0o750, exist_ok=True)
    os.chown(LAN_DIR, 0, panel_group)
    LAN_DIR.chmod(0o750)
    openssl = "/usr/bin/openssl"
    with tempfile.TemporaryDirectory(dir=LAN_DIR) as directory:
        stage = Path(directory)
        command = lambda *options: subprocess.run([openssl, *options], cwd=stage, check=True,
                                                  stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        ca = LAN_DIR / "ca.crt"
        ca_key = LAN_DIR / "ca.key"
        if ca.exists() != ca_key.exists():
            raise ValueError("LAN CA files are incomplete")
        if not ca.exists():
            command("req", "-x509", "-newkey", "rsa:3072", "-nodes", "-sha256", "-days", "3650",
                    "-keyout", "ca.key", "-out", "ca.crt", "-subj", "/CN=TX3 Control Panel LAN CA",
                    "-addext", "basicConstraints=critical,CA:TRUE,pathlen:0",
                    "-addext", "keyUsage=critical,keyCertSign,cRLSign")
            atomic_write(ca_key, (stage / "ca.key").read_bytes(), 0o600)
            atomic_write(ca, (stage / "ca.crt").read_bytes(), 0o644)
        command("req", "-new", "-newkey", "rsa:2048", "-nodes", "-keyout", "server.key",
                "-out", "server.csr", "-subj", f"/CN={interface.ip}")
        (stage / "extensions").write_text(
            "basicConstraints=critical,CA:FALSE\nkeyUsage=critical,digitalSignature,keyEncipherment\n"
            f"extendedKeyUsage=serverAuth\nsubjectAltName=IP:{interface.ip}\n"
        )
        command("x509", "-req", "-in", "server.csr", "-CA", str(ca), "-CAkey", str(ca_key),
                "-CAserial", str(LAN_DIR / "ca.srl"), "-CAcreateserial", "-days", "397",
                "-sha256", "-extfile", "extensions", "-out", "server.crt")
        command("verify", "-CAfile", str(ca), "-verify_ip", str(interface.ip), "server.crt")
        atomic_write(LAN_DIR / "server.key", (stage / "server.key").read_bytes(), 0o640, panel_group)
        atomic_write(LAN_DIR / "server.crt", (stage / "server.crt").read_bytes(), 0o640, panel_group)
        atomic_write(LAN_DIR / "config.json", json.dumps({"interface": str(interface)}).encode(), 0o640, panel_group)
    subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
    check_https(str(interface.ip), ca)
    print(f"LAN URL: https://{interface.ip}/ (also https://{interface.ip}:{LAN_PORT}/)")
    print(f"Public LAN CA: {ca}")


def configure_adguard(url):
    username = input("AdGuard Home username: ").strip()
    password = getpass.getpass("AdGuard Home password: ")
    if not username or not password:
        raise ValueError("Username and password are required")
    panel_group = grp.getgrnam("tx3-panel").gr_gid
    ADGUARD_DIR.mkdir(mode=0o750, exist_ok=True)
    os.chown(ADGUARD_DIR, 0, panel_group)
    ADGUARD_DIR.chmod(0o750)
    payload = json.dumps({"url": url, "web_url": url, "username": username, "password": password}).encode("utf-8")
    atomic_write(CREDENTIALS_PATH, payload, 0o640, panel_group)
    subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
    print("AdGuard Home API credentials saved")


def main():
    command = argparse.ArgumentParser()
    commands = command.add_subparsers(dest="mode", required=True)
    commands.add_parser("password")
    commands.add_parser("migrate-password")
    enable = commands.add_parser("lan")
    enable.add_argument("address")
    commands.add_parser("disable-lan")
    adguard = commands.add_parser("adguard")
    adguard.add_argument("--url", default=ADGUARD_URL)
    commands.add_parser("disable-adguard")
    args = command.parse_args()
    if os.geteuid() != 0:
        command.error("Run using sudo")
    os.umask(0o077)
    try:
        if args.mode == "password":
            set_password()
        elif args.mode == "migrate-password":
            if migrate_password():
                print("Panel credential migrated. The passphrase is unchanged.")
        elif args.mode == "lan":
            enable_lan(args.address)
        elif args.mode == "disable-lan":
            (LAN_DIR / "config.json").unlink(missing_ok=True)
            subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
            print("LAN HTTPS disabled")
        elif args.mode == "adguard":
            configure_adguard(args.url)
        else:
            CREDENTIALS_PATH.unlink(missing_ok=True)
            subprocess.run(["/usr/bin/systemctl", "restart", "tx3-panel.service"], check=True)
            print("AdGuard Home API credentials removed")
    except (OSError, ValueError, subprocess.SubprocessError) as error:
        raise SystemExit(str(error)) from error


if __name__ == "__main__":
    main()
