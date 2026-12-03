"""Owner-authorized optional monitor credential configuration."""
import json
import os
import subprocess
import sys
from pathlib import Path

def main():
    if os.geteuid() != 0 or sys.argv[1:] not in (["on"], ["off"]):
        raise SystemExit(2)
    path = Path("/etc/systemd/system/tx3-asf-monitor.service.d/adguard.conf")
    cfg = Path("/etc/tx3-asf-monitor/config.json")
    if sys.argv[1] == "on":
        if not Path("/etc/tx3-panel-adguard/adguard.json").is_file() or not Path("/opt/tx3-asf-monitor/collector.py").is_file():
            raise SystemExit("Monitor or AdGuard credential missing")
        path.parent.mkdir(mode=0o755, parents=True, exist_ok=True)
        path.write_text("[Service]\nLoadCredential=adguard-api:/etc/tx3-panel-adguard/adguard.json\n")
        path.chmod(0o644)
    else:
        if cfg.is_file():
            data = json.loads(cfg.read_text())
            if data.get("adguard_enabled") is True:
                data["adguard_enabled"] = False
                tmp = cfg.with_suffix(".adguard.tmp")
                fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
                with os.fdopen(fd, "w") as out:
                    json.dump(data, out)
                os.replace(tmp, cfg)
        path.unlink(missing_ok=True)
    subprocess.run(["/usr/bin/systemctl", "daemon-reload"], check=True, timeout=10)

if __name__ == "__main__":
    main()
