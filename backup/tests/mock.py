#!/usr/bin/python3
import json
import os
import shutil
import sys
from pathlib import Path

root = Path(os.environ["FIXTURE"])
command = Path(sys.argv[0]).name
args = sys.argv[1:]
with (root / "calls").open("a") as log:
    print(command, *args, file=log)

failure = os.environ.get("FAIL", "")
cloud = root / "cloud"


def strip_remote(value):
    for prefix in ("backupdrive:", "backupcrypt:"):
        if value.startswith(prefix):
            return value[len(prefix):]
    return value


if command == "rclone":
    operations = {"lsjson", "copyto", "cat", "deletefile", "config"}
    command_index = next(index for index, value in enumerate(args) if value in operations)
    operation, *values = args[command_index:]
    if operation == "config":
        print(json.dumps({"backupdrive": {"type": "drive"}}))
    elif operation == "lsjson":
        if failure == "inventory":
            sys.exit(1)
        if failure == "invalid-json":
            print("[")
            sys.exit(0)
        entries = [
            dict(Name=p.name, Path=p.name, IsDir=p.is_dir())
            for p in sorted(cloud.iterdir())
        ]
        if failure == "duplicate":
            entries.append(entries[0])
        print(json.dumps(entries))
    elif operation == "copyto":
        flag, source, remote = values
        if failure == "quota":
            sys.exit("403 RATE_LIMIT_EXCEEDED")
        target = cloud / strip_remote(remote)
        if flag == "--ignore-times" or not target.exists():
            shutil.copyfile(source, target)
    elif operation == "cat":
        name = strip_remote(values[-1])
        if failure == f"cat:{name}":
            sys.exit(1)
        sys.stdout.buffer.write((cloud / name).read_bytes())
    elif operation == "deletefile":
        (cloud / strip_remote(values[0])).unlink()
    else:
        sys.exit(f"Unexpected rclone arguments: {args}")
elif command == "systemctl":
    operation, *values = args
    unit = values[-1] if values else operation
    state = root / unit
    if operation == "show":
        if "--value" in values:
            print(state.read_text())
        else:
            print("LoadState=" + ("loaded" if state.exists() else "not-found"))
            if state.exists():
                print("ActiveState=" + state.read_text())
    elif operation == "is-enabled":
        print("enabled")
    elif operation == "is-active":
        fail_once = root / "failed-once"
        if failure == f"is-active:{unit}" and not fail_once.exists():
            fail_once.touch()
            sys.exit(1)
        sys.exit(state.read_text() != "active")
    elif operation in ("start", "stop", "daemon-reload", "list-timers", "enable", "disable"):
        fail_once = root / "failed-once"
        if failure == f"{operation}:{unit}" and not fail_once.exists():
            fail_once.touch()
            sys.exit(1)
        if operation in ("start", "stop"):
            state.write_text("active" if operation == "start" else "inactive")
            if operation == "start" and unit == "tx3-backup.timer" and failure == "is-active:tx3-backup.timer":
                if not fail_once.exists():
                    (root / "tx3-backup.service").write_text("activating")
    else:
        sys.exit(f"Unexpected systemctl arguments: {args}")
elif command == "install":
    if failure == "install" and "systemd/tx3-backup.timer" in args[:-1]:
        sys.exit(1)
    os.execv("/usr/bin/install", ["install", *args])
elif command == "tar":
    if failure == "tar" and "-czf" in args:
        sys.exit(1)
    os.execv("/usr/bin/tar", ["tar", *args])
elif command == "python3":
    if failure in ("tar", "zip") and len(args) >= 3 and args[0] == "-" and args[2].endswith(".zip"):
        sys.exit(1)
    python = os.environ.get("TX3_TEST_PYTHON", sys.executable)
    os.execv(python, [python, *args])
else:
    sys.exit(f"Unknown mock: {command}")
