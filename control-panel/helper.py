"""One request per systemd-activated Unix connection."""
import pwd
import re
import socket
import struct
import subprocess

ACTION = b"journal-usage\n"


def handle(connection, allowed_uid):
    credentials = connection.getsockopt(socket.SOL_SOCKET, socket.SO_PEERCRED, 12)
    _, uid, _ = struct.unpack("3i", credentials)
    connection.settimeout(5)
    with connection.makefile("rb") as request:
        if uid != allowed_uid or request.readline(len(ACTION) + 1) != ACTION:
            connection.sendall(b"denied\n")
            return
    try:
        result = subprocess.run(
            ["/usr/bin/journalctl", "--disk-usage", "--no-pager"],
            env={"LC_ALL": "C"}, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            timeout=5, check=True,
        )
        usage = re.fullmatch(rb"Archived and active journals take up ([0-9.]+[BKMGTPE]?) in the file system\.\n",
                             result.stdout)
        if usage:
            connection.sendall(usage[1] + b"\n")
        else:
            connection.sendall(b"unavailable\n")
    except (OSError, subprocess.SubprocessError):
        connection.sendall(b"unavailable\n")


if __name__ == "__main__":
    with socket.socket(fileno=0) as connection:
        handle(connection, pwd.getpwnam("tx3-panel").pw_uid)
