#!/bin/bash
set -Eeuo pipefail

TARBALL=${1:?Usage: verify-panel-gate.sh <tarball> <tag>}
TAG=${2:?Usage: verify-panel-gate.sh <tarball> <tag>}
REPO_DIR=$(pwd)

[[ $EUID == 0 ]] || { echo "Run as root (sudo)" >&2; exit 1; }
[[ -f "$TARBALL" ]] || { echo "Missing tarball: $TARBALL" >&2; exit 1; }

WORK=$(mktemp -d /tmp/tx3-gate.XXXXXX)
SHIM_BIN="$WORK/bin"
STATE_DIR="$WORK/systemd-state"
CREDS_DIR="$WORK/creds"
mkdir -p "$SHIM_BIN" "$STATE_DIR" "$CREDS_DIR" "$WORK/unpack"

cleanup_gate() {
    rc=$?
    set +e
    if (( rc )); then
        echo "=== gate failed rc=$rc; panel log ==="; cat "$STATE_DIR/panel.log" 2>&1 | tail -40; echo "=== diag ==="; cat "$STATE_DIR/diag.log" 2>&1 | tail -40
        ls -la /run/tx3-panel-helper.sock "$STATE_DIR" 2>&1
        journalctl -n 0 >/dev/null 2>&1
    fi
    if [[ -f "$STATE_DIR/panel.pid" ]]; then
        kill "$(cat "$STATE_DIR/panel.pid")" 2>/dev/null || true
    fi
    if [[ -f "$STATE_DIR/helper.pid" ]]; then
        kill "$(cat "$STATE_DIR/helper.pid")" 2>/dev/null || true
    fi
    rm -rf -- "$WORK"
}
trap cleanup_gate EXIT

# 1. Unpack actual packaged artifact and verify all .py files are in install.sh
tar -xzf "$TARBALL" -C "$WORK/unpack"
PKG_CP="$WORK/unpack/control-panel"
[[ -f "$PKG_CP/install.sh" && -f "$PKG_CP/suite/recovery/install-suite.sh" ]]
python3 - "$PKG_CP" <<'PY'
from pathlib import Path
import sys
cp = Path(sys.argv[1])
install_sh = (cp / "install.sh").read_text(encoding="utf-8")
line = next((l for l in install_sh.splitlines() if 'install -m 644' in l and '"$stage/"' in l and 'VERSION' in l), "")
missing = [p.name for p in sorted(cp.glob("*.py")) if p.name not in line]
if missing:
    raise SystemExit(f"Missing from install.sh: {missing}")
PY

# 2. Provision realistic panel-v1.5.7 environment
getent passwd tx3-panel >/dev/null || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin tx3-panel
install -d -m 700 /etc/tx3-panel /etc/tx3-panel-asf /etc/tx3-backup /etc/tx3-asf-monitor /var/backups/tx3
printf '{"ipc_password": ""}\n' > /etc/tx3-asf-monitor/config.json
chmod 600 /etc/tx3-asf-monitor/config.json
printf '0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef\n' > /etc/tx3-panel/panel-password
chmod 600 /etc/tx3-panel/panel-password
printf '' > /etc/tx3-panel-asf/ipc-password
chmod 600 /etc/tx3-panel-asf/ipc-password
printf '[drive]\ntype = drive\n' > /etc/tx3-backup/rclone.conf
chmod 600 /etc/tx3-backup/rclone.conf

install -m 600 /etc/tx3-panel/panel-password "$CREDS_DIR/panel-password"
install -m 600 /etc/tx3-panel-asf/ipc-password "$CREDS_DIR/asf-ipc"
chown -R tx3-panel:tx3-panel "$CREDS_DIR"
chmod 700 "$CREDS_DIR"

# Provide a lightweight TX3_BACKUP_PYTHON wrapper if pyzipper is not installed
if ! python3 -c 'import pyzipper' >/dev/null 2>&1; then
    python3 -m venv "$WORK/aes-venv"
    "$WORK/aes-venv/bin/pip" install --quiet pyzipper
    export TX3_BACKUP_PYTHON="$WORK/aes-venv/bin/python"
fi

# Extract panel-v1.5.7 baseline
mkdir -p "$WORK/v157"
if ! git -C "$REPO_DIR" rev-parse --verify panel-v1.5.7 >/dev/null 2>&1; then
    git -C "$REPO_DIR" fetch --no-tags origin refs/tags/panel-v1.5.7:refs/tags/panel-v1.5.7
fi
git -C "$REPO_DIR" archive panel-v1.5.7 | tar -x -C "$WORK/v157"
install -d -m 755 /opt/tx3-panel/static /opt/tx3-recovery/{recovery,backup,docs,extensions/home-server,armbian/ssh} /opt/tx3-asf-monitor
install -d -m 700 /opt/tx3-backup
cp -a "$WORK/v157/control-panel/"*.py "$WORK/v157/control-panel/VERSION" "$WORK/v157/control-panel/install.sh" /opt/tx3-panel/
cp -a "$WORK/v157/control-panel/static/." /opt/tx3-panel/static/
for f in backup.sh registry.json rclone-recovery.py aes_archive.py; do
    if [[ -f "$WORK/v157/backup/$f" ]]; then cp -a "$WORK/v157/backup/$f" /opt/tx3-backup/; fi
done
chmod 700 /opt/tx3-backup/backup.sh
cp -a "$WORK/v157/recovery/"* /opt/tx3-recovery/recovery/
for f in collector.py asf.py metrics.py; do
    if [[ -f "$WORK/v157/monitor/$f" ]]; then cp -a "$WORK/v157/monitor/$f" /opt/tx3-asf-monitor/; fi
done
cp -a "$WORK/v157/control-panel/systemd/"*.{service,socket,timer} /etc/systemd/system/ 2>/dev/null || true
cp -a "$WORK/v157/backup/systemd/"*.{service,timer} /etc/systemd/system/ 2>/dev/null || true
cp -a "$WORK/v157/monitor/systemd/"*.{service,timer} /etc/systemd/system/ 2>/dev/null || true

# 3. Lightweight systemd shims for container/runner verification
cat > "$SHIM_BIN/helper-sock.py" <<'PY'
import os, pwd, socket, subprocess, sys
sock_path = "/run/tx3-panel-helper.sock"
if os.path.exists(sock_path):
    os.unlink(sock_path)
s = socket.socket(socket.AF_UNIX, socket.SOCK_STREAM)
s.bind(sock_path)
gid = pwd.getpwnam("tx3-panel").pw_gid
os.chown(sock_path, 0, gid)
os.chmod(sock_path, 0o660)
s.listen(16)
while True:
    conn, _ = s.accept()
    subprocess.Popen(
        ["/usr/bin/python3", "-B", "/opt/tx3-panel/helper.py"],
        stdin=conn.fileno(),
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        close_fds=True,
    )
    conn.close()
PY

cat > "$SHIM_BIN/systemctl" <<EOF
#!/bin/bash
set -e
STATE="$STATE_DIR"
CREDS="$CREDS_DIR"
start_panel() {
    if [[ ! -f "\$STATE/helper.pid" ]] || ! kill -0 "\$(cat "\$STATE/helper.pid")" 2>/dev/null; then
        nohup /usr/bin/python3 -B "$SHIM_BIN/helper-sock.py" >/dev/null 2>&1 &
        echo \$! > "\$STATE/helper.pid"
        for _ in \$(seq 1 20); do [[ -S /run/tx3-panel-helper.sock ]] && break; sleep 0.1; done
    fi
    if [[ ! -f "\$STATE/panel.pid" ]] || ! kill -0 "\$(cat "\$STATE/panel.pid")" 2>/dev/null; then
        nohup bash -c 'runuser -u tx3-panel -- env CREDENTIALS_DIRECTORY="\$1" /usr/bin/python3 -B /opt/tx3-panel/server.py; echo "server exit=\$?"' _ "\$CREDS" >"\$STATE/panel.log" 2>&1 &
        echo \$! > "\$STATE/panel.pid"
    fi
    echo active > "\$STATE/tx3-panel.service.active"
    ( sleep 4; { date; ps -eo pid,user,args | grep -E 'server.py|helper' | grep -v grep; ss -ltnp | grep 8780; cat "\$STATE/panel.log"; } >> "\$STATE/diag.log" 2>&1 ) &
}
stop_panel() {
    if [[ -f "\$STATE/panel.pid" ]]; then
        kill "\$(cat "\$STATE/panel.pid")" 2>/dev/null || true
        rm -f "\$STATE/panel.pid"
    fi
    echo inactive > "\$STATE/tx3-panel.service.active"
}
cmd=\${1:-}
shift || true
case "\$cmd" in
    daemon-reload) exit 0 ;;
    list-units) exit 0 ;;
    is-active)
        quiet=0; [[ "\${1:-}" == "--quiet" ]] && { quiet=1; shift; }
        u=\${1:-}
        st=\$(cat "\$STATE/\$u.active" 2>/dev/null || echo inactive)
        (( quiet )) || echo "\$st"
        [[ "\$st" == active ]]
        ;;
    is-enabled)
        quiet=0; [[ "\${1:-}" == "--quiet" ]] && { quiet=1; shift; }
        u=\${1:-}
        st=\$(cat "\$STATE/\$u.enabled" 2>/dev/null || echo enabled)
        (( quiet )) || echo "\$st"
        [[ "\$st" == enabled ]]
        ;;
    show)
        u=\${@: -1}
        cat "\$STATE/\$u.active" 2>/dev/null || echo inactive
        ;;
    enable)
        now=0; [[ "\${1:-}" == "--now" ]] && { now=1; shift; }
        for u in "\$@"; do
            echo enabled > "\$STATE/\$u.enabled"
            if (( now )); then
                [[ "\$u" == "tx3-panel.service" ]] && start_panel || echo active > "\$STATE/\$u.active"
            fi
        done
        ;;
    disable)
        now=0; [[ "\${1:-}" == "--now" ]] && { now=1; shift; }
        for u in "\$@"; do
            echo disabled > "\$STATE/\$u.enabled"
            if (( now )); then
                [[ "\$u" == "tx3-panel.service" ]] && stop_panel || echo inactive > "\$STATE/\$u.active"
            fi
        done
        ;;
    start)
        for u in "\$@"; do
            [[ "\$u" == "tx3-panel.service" ]] && start_panel || echo active > "\$STATE/\$u.active"
        done
        ;;
    stop)
        for u in "\$@"; do
            [[ "\$u" == "tx3-panel.service" ]] && stop_panel || echo inactive > "\$STATE/\$u.active"
        done
        ;;
esac
EOF
chmod 755 "$SHIM_BIN/systemctl"

cat > "$SHIM_BIN/systemd-analyze" <<'EOF'
#!/bin/bash
exit 0
EOF
chmod 755 "$SHIM_BIN/systemd-analyze"

cat > "$SHIM_BIN/systemd-run" <<'EOF'
#!/bin/bash
while [[ $# -gt 0 ]]; do
    case "$1" in
        --quiet|--wait|--pipe|--collect) shift ;;
        --property=*|--unit=*) shift ;;
        *) break ;;
    esac
done
exec "$@"
EOF
chmod 755 "$SHIM_BIN/systemd-run"

cat > "$SHIM_BIN/rclone" <<'EOF'
#!/bin/bash
exit 0
EOF
chmod 755 "$SHIM_BIN/rclone"

export PATH="$SHIM_BIN:$PATH"
echo active > "$STATE_DIR/tx3-panel.service.active"
echo enabled > "$STATE_DIR/tx3-panel.service.enabled"
echo active > "$STATE_DIR/tx3-backup.timer.active"
echo enabled > "$STATE_DIR/tx3-backup.timer.enabled"
echo active > "$STATE_DIR/tx3-asf-monitor.timer.active"
echo enabled > "$STATE_DIR/tx3-asf-monitor.timer.enabled"
echo active > "$STATE_DIR/tx3-maintenance.timer.active"
echo enabled > "$STATE_DIR/tx3-maintenance.timer.enabled"

# 4. Run real upgrade from panel-v1.5.7 -> $TAG
bash "$PKG_CP/install.sh"

# 5. Verify installed version, permissions, and imports as tx3-panel & root
[[ "$(cat /opt/tx3-panel/VERSION)" == "$TAG" ]]
[[ "$(stat -c '%u:%a' /opt/tx3-backup)" == "0:700" ]]
[[ "$(stat -c '%u:%a' /etc/tx3-backup)" == "0:700" ]]

runuser -u tx3-panel -- /usr/bin/python3 -I -B -c "import sys; sys.path.insert(0, '/opt/tx3-panel'); import server, admin, home_server, optimization_ops, update"
/usr/bin/python3 -I -B -c "import sys; sys.path.insert(0, '/opt/tx3-panel'); import helper, backup_ops; assert 'lifecycle' in backup_ops.backup_status()"

# 6. Verify live HTTP 200, login, helper socket, and API endpoints
curl --noproxy '*' -fsS http://127.0.0.1:8780/ >/dev/null
COOKIE_JAR="$WORK/cookies.txt"
curl --noproxy '*' -fsS -c "$COOKIE_JAR" \
    -H 'Origin: http://127.0.0.1:8780' \
    -H 'Content-Type: application/json' \
    -d '{"password":"0123456789abcdef0123456789abcdef0123456789abcdef0123456789abcdef"}' \
    http://127.0.0.1:8780/api/login >/dev/null

curl --noproxy '*' -fsS -b "$COOKIE_JAR" http://127.0.0.1:8780/api/backup/status | python3 -c "import json,sys; d=json.load(sys.stdin); assert 'lifecycle' in d and 'recovery_key' in d"
curl --noproxy '*' -fsS -b "$COOKIE_JAR" http://127.0.0.1:8780/api/optimization | python3 -c "import json,sys; d=json.load(sys.stdin); assert 'optimizations' in d and 'wireless' in d"
curl --noproxy '*' -fsS -b "$COOKIE_JAR" http://127.0.0.1:8780/api/home-server | python3 -c "import json,sys; d=json.load(sys.stdin); assert 'cr8806' in d and 'tailscale' in d"

# 7. Verify automatic rollback on failed install
cp -a "$PKG_CP" "$WORK/broken-cp"
rm -rf "$WORK/broken-cp/suite"
printf '\nraise RuntimeError("simulated crash")\n' >> "$WORK/broken-cp/server.py"
if bash "$WORK/broken-cp/install.sh"; then
    echo "Expected broken install to fail" >&2
    exit 1
fi
[[ "$(cat /opt/tx3-panel/VERSION)" == "$TAG" ]]
curl --noproxy '*' -fsS http://127.0.0.1:8780/ >/dev/null

# 8. Verify suite rollback back to panel-v1.5.7
bash /opt/tx3-panel/install.sh --rollback
[[ "$(cat /opt/tx3-panel/VERSION)" == "panel-v1.5.7" ]]
curl --noproxy '*' -fsS http://127.0.0.1:8780/ >/dev/null

echo "ALL PACKAGED ARTIFACT & RUNTIME GATES PASSED FOR $TAG"
