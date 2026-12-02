"""Serve one validated request per systemd-activated Unix connection."""
import json
import pwd
import socket
import struct
import subprocess

from admin import decode, execute

ACTION = b"journal-usage\n"


def handle(connection, allowed_uid):
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    _, uid, _ = struct.unpack("3i", credentials)
    connection.settimeout(5)
    if uid != allowed_uid:
        connection.sendall(b"denied\n")
        return
    with connection.makefile("rb") as request:
        line = request.readline(1025)
    legacy = line == ACTION
    try:
        if len(line) > 1024 or not line.endswith(b"\n"):
            raise ValueError("invalid request")
        result = execute({"action": "journal-usage"} if legacy else decode(line))
        reply = result["usage"].encode() if legacy else json.dumps(result).encode()
    except (ValueError, OSError, subprocess.SubprocessError):
        reply = b"denied" if not line.startswith(b"{") and not legacy else b"unavailable"
    connection.sendall(reply + b"\n")


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        handle(connection, pwd.getpwnam("tx3-panel").pw_uid)
