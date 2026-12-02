#!/usr/bin/env python3
"""Read local Blocky metrics, emit compact status; no network listener or disk writes."""
import json
import re
import urllib.request
import subprocess

def collect():
    result = {"blocky": "unknown", "metrics": {}}
    try:
        result["blocky"] = subprocess.run(
            ["systemctl", "is-active", "tx3-blocky-test.service"],
            capture_output=True, text=True, timeout=3).stdout.strip() or "unknown"
        with urllib.request.urlopen("http://127.0.0.1:4000/metrics", timeout=3) as response:
            data = response.read(262145)
        if len(data) > 262144:
            raise ValueError("metrics too large")
        # Only unlabeled counters; never export client addresses or domains.
        for line in data.decode().splitlines():
            m = re.fullmatch(r"(blocky_[a-zA-Z0-9_]+) ([0-9]+(?:\.[0-9]+)?)", line)
            if m and any(word in m[1] for word in ("total", "cache", "blocking")):
                result["metrics"][m[1]] = float(m[2])
        result["metricsAvailable"] = True
    except (OSError, ValueError, subprocess.SubprocessError):
        result["metricsAvailable"] = False
    return result

if __name__ == "__main__":
    print(json.dumps(collect(), allow_nan=False))
