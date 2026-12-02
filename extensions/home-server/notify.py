#!/usr/bin/env python3
"""Transition-only local journal alerts; no cloud credentials or daemon."""
import json
import os
from pathlib import Path
import subprocess
import tempfile

def main():
    os.umask(0o077)
    state = Path("/run/tx3-home-status")
    state.mkdir(mode=0o700, exist_ok=True)
    previous = state / "services.json"
    units = ("AdGuardHome.service", "tx3-adguard-firewall.service", "tailscaled.service",
             "asf.service", "tx3-asf-monitor.timer", "tx3-backup.timer")
    current = {u: subprocess.run(["systemctl","is-active",u], text=True,
                capture_output=True, timeout=3).stdout.strip() for u in units}
    old = json.loads(previous.read_text()) if previous.exists() else {}
    for unit, value in current.items():
        if old.get(unit) != value:
            print(f"{unit}: {old.get(unit, 'unknown')} -> {value}", flush=True)
    with tempfile.NamedTemporaryFile(mode="w", dir=state, delete=False) as f:
        json.dump(current, f)
    os.replace(f.name, previous)

if __name__ == "__main__":
    main()
