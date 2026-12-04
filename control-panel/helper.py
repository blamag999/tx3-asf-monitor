"""Serve one validated request per systemd-activated Unix connection."""
import json
import pwd
import socket
import struct
import subprocess

from admin import decode, execute
from configure import replace_password

ACTION = b"journal-usage\n"


def dispatch(payload):
    if payload.get("action") != "password-change":
        return execute(payload)
    if set(payload) != {"action", "current", "credential"}:
        raise ValueError("Invalid password change")
    current, credential = payload["current"], payload["credential"]
    if not isinstance(current, str) or not isinstance(credential, str):
        raise ValueError("Invalid password fields")
    previous = replace_password(current.encode("utf-8"), credential.encode("ascii"))
    return {"changed": previous is not None}


def handle(connection, allowed_uid):
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    _, uid, _ = struct.unpack("3i", credentials)
    connection.settimeout(5)
    if uid != allowed_uid:
        connection.sendall(b"denied\n")
        return
    with connection.makefile("rb") as request:
        line = request.readline(65537)
    legacy = line == ACTION
    try:
        if len(line) > 65536 or not line.endswith(b"\n"):
            raise ValueError("invalid request")
        result = dispatch({"action": "journal-usage"} if legacy else decode(line))
        reply = result["usage"].encode() if legacy else json.dumps(result).encode()
    except (ValueError, OSError, subprocess.SubprocessError) as error:
        if legacy or not line.startswith(b"{"):
            reply = b"unavailable" if legacy else b"denied"
        else:
            # Do not expose arbitrary exception text (may contain credentials).
            detail = type(error).__name__
            if isinstance(error, OSError) and error.errno is not None:
                detail += f" (errno={error.errno})"
            if isinstance(error, OSError) and str(error) in (
                "Maintenance service returned no result",
                "Maintenance service failed; see system journal",
            ):
                detail = str(error)
            reply = json.dumps({"error": detail}).encode()
    connection.sendall(reply + b"\n")


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        handle(connection, pwd.getpwnam("tx3-panel").pw_uid)
