#!/bin/bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo "Run with sudo" >&2; exit 1; }
cd -- "$(dirname -- "$0")"

if [[ $# == 0 && -f suite/recovery/install-suite.sh ]]; then
    exec /bin/bash suite/recovery/install-suite.sh
fi

if [[ ${1:-} == --rollback && -f /opt/tx3-panel/suite-rollback-id ]]; then
    [[ $# == 1 ]]
    exec /bin/bash /opt/tx3-recovery/recovery/install-suite.sh --rollback
fi

units=(tx3-panel.service tx3-panel-helper.socket tx3-panel-helper@.service tx3-maintenance.service tx3-maintenance.timer)
app=/opt/tx3-panel
unit_path=/etc/systemd/system
exec 9>/run/lock/tx3-panel-install.lock
flock -n 9
jobs_idle() {
    local running
    running=$(systemctl list-units 'tx3-panel-helper@*.service' --state=activating,active,deactivating \
        --no-legend --no-pager)
    if [[ -n "$running" ]]; then
        echo "A Control Panel job is running. Wait for it before changing the installation." >&2
        return 1
    fi
}
jobs_idle
no_start=0
restore=
case "${1:-install}" in
    install) [[ $# -le 1 ]];;
    --no-start) [[ $# == 1 ]] || exit 2; no_start=1 ;;
    --rollback)
        [[ $# == 1 && -f "$app/rollback-id" && ! -L "$app/rollback-id" ]]
        read -r id < "$app/rollback-id"
        [[ $id =~ ^tx3-panel-install\.[[:alnum:]]{6}$ ]]
        restore="/var/backups/$id"
        [[ -d $restore && ! -L $restore && $(stat -c '%u:%a' "$restore") == 0:700 ]]
        [[ -f "$restore/app/VERSION" && -f "$restore/snapshot-ready" ]]
        cmp -s "$app/rollback-version" "$restore/app/VERSION"
        ;;
    uninstall)
        [[ $# == 2 && "$2" == --confirm ]] || { echo "Use uninstall --confirm" >&2; exit 2; }
        systemctl disable --now tx3-panel.service
        systemctl stop tx3-panel-helper.socket
        for unit in "${units[@]}"; do rm -f -- "$unit_path/$unit"; done
        rm -rf -- "$app"
        systemctl daemon-reload
        exit 0
        ;;
    *) exit 2 ;;
esac

if [[ -z $restore ]]; then
    /usr/bin/python3 -I -B system_auth.py
    getent passwd tx3-panel >/dev/null ||
        useradd --system --user-group --no-create-home --shell /usr/sbin/nologin tx3-panel
    if [[ -e /etc/tx3-panel/panel-password || -L /etc/tx3-panel/panel-password ]]; then
        [[ -f /etc/tx3-panel/panel-password && ! -L /etc/tx3-panel/panel-password &&
           $(stat -c '%u:%a' /etc/tx3-panel/panel-password) =~ ^0:[46]00$ ]] ||
            { echo "Legacy rollback credential must be readable only by root" >&2; exit 1; }
    fi
    if [[ ! -d /etc/tx3-panel ]]; then install -d -m 700 /etc/tx3-panel; fi
    # Copy only the ASF IPC password from the existing Monitor configuration.
    # The separate root-only credential is not part of panel backup configuration.
    install -d -m 700 /etc/tx3-panel-asf
    /usr/bin/python3 - <<'PYTHON'
import json
import os
from pathlib import Path
import tempfile

source = Path("/etc/tx3-asf-monitor/config.json")
target = Path("/etc/tx3-panel-asf/ipc-password")
try:
    value = json.loads(source.read_text()).get("ipc_password")
except (OSError, ValueError, AttributeError):
    value = None
if not isinstance(value, str):
    value = None
if value is not None or not target.exists():
    fd, name = tempfile.mkstemp(dir=target.parent)
    with os.fdopen(fd, "w") as output:
        output.write(value or "")
    os.replace(name, target)
PYTHON
fi
stage=$(mktemp -d /opt/.tx3-panel-stage.XXXXXX)
old=$(mktemp -d /var/backups/tx3-panel-install.XXXXXX)
rollback_needed=0
suite_snapshot=${TX3_SUITE_SNAPSHOT:-}
monitor_changed=0
monitor_timer_active=0
monitor_files=(collector.py asf.py metrics.py)
monitor_dir=/opt/tx3-asf-monitor
monitor_source=
if [[ -n $restore && -d $restore/monitor ]]; then
    monitor_source="$restore/monitor"
elif [[ -z $restore && -f modules/monitor/collector.py && -f "$monitor_dir/collector.py" ]]; then
    monitor_source=modules/monitor
fi
restore_monitor() {
    local dir=$1 file
    for file in "${monitor_files[@]}"; do
        if [[ -f "$dir/$file" ]]; then
            cp -a --remove-destination -- "$dir/$file" "$monitor_dir/$file" || return
        else
            rm -f -- "$monitor_dir/$file" || return
        fi
    done
}
had_app=0
was_active=0
was_enabled=0
maintenance_active=0
maintenance_enabled=0
cleanup() {
    local rc=$?
    trap - EXIT
    if (( rc && rollback_needed )); then
        set +e
        if (( monitor_changed )); then
            systemctl stop tx3-asf-monitor.timer
            restore_monitor "$old/monitor" || echo "Monitor rollback incomplete: $old" >&2
        fi
        systemctl stop tx3-panel.service tx3-panel-helper.socket tx3-maintenance.timer
        if (( ! maintenance_enabled )); then systemctl disable tx3-maintenance.timer; fi
        if (( ! was_enabled )); then systemctl disable tx3-panel.service; fi
        if (( had_app )); then
            rm -rf -- "$app"
            cp -a -- "$old/app" "$app"
        else
            rm -rf -- "$app"
        fi
        for unit in "${units[@]}"; do
            if [[ -e "$old/$unit" ]]; then
                cp -a -- "$old/$unit" "$unit_path/$unit"
            else
                rm -f -- "$unit_path/$unit"
            fi
        done
        systemctl daemon-reload
        if (( maintenance_active )); then systemctl start tx3-maintenance.timer; fi
        if (( was_active )); then systemctl start tx3-panel.service; fi
        if (( monitor_timer_active )); then systemctl start tx3-asf-monitor.timer; fi
        echo "Installation failed. Previous files: $old" >&2
    fi
    rm -rf -- "$stage"
    exit "$rc"
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ -n $restore ]]; then
    cp -a -- "$restore/app/." "$stage/"
    chmod --reference="$restore/app" "$stage"
else
    chmod 755 "$stage"
    install -d -m 755 "$stage/static"
    install -m 644 access.py asf_summary.py adguard.py adguard_toggle.py backup_ops.py cmdlog.py configure.py admin.py home_server.py nas.py panel_modules.py maintenance.py optimization_ops.py resources.py server.py helper.py system_auth.py update.py VERSION "$stage/"
    install -m 644 static/* "$stage/static/"
    install -m 644 install.sh "$stage/"
    (cd "$stage"; /usr/bin/python3 -I -B -c 'import sys; sys.path.insert(0, "."); import server, admin, helper, home_server, backup_ops, optimization_ops, update')
    if command -v runuser >/dev/null && id tx3-panel >/dev/null 2>&1; then
        runuser -u tx3-panel -- /usr/bin/python3 -I -B -c 'import sys; sys.path.insert(0, sys.argv[1]); import server, admin, home_server, optimization_ops, update' "$stage"
    fi
    # Discover only the local node's MagicDNS name, never trust request headers.
    if command -v tailscale >/dev/null; then
        if name=$(timeout 5 tailscale status --json 2>/dev/null | /usr/bin/python3 -c 'import json,sys,re; n=json.load(sys.stdin)["Self"]["DNSName"].rstrip(".").lower(); assert re.fullmatch(r"[a-z0-9-]+\.[a-z0-9-]+\.ts\.net",n); print(n)' 2>/dev/null); then
            printf '%s\n' "$name" > "$stage/tailscale-host"
            chmod 644 "$stage/tailscale-host"
        elif [[ -f "$app/tailscale-host" ]]; then
            install -m 644 "$app/tailscale-host" "$stage/tailscale-host"
        fi
    fi
fi
if [[ -d "$app" ]]; then
    cp -a -- "$app" "$old/app"
    had_app=1
fi
for unit in "${units[@]}"; do
    if [[ -e "$unit_path/$unit" ]]; then cp -a -- "$unit_path/$unit" "$old/$unit"; fi
done
if systemctl is-active --quiet tx3-panel.service; then was_active=1; fi
if systemctl is-enabled --quiet tx3-panel.service; then was_enabled=1; fi
if systemctl is-active --quiet tx3-maintenance.timer; then maintenance_active=1; fi
if systemctl is-enabled --quiet tx3-maintenance.timer; then maintenance_enabled=1; fi
if [[ -n $monitor_source ]]; then
    [[ -d $monitor_dir && ! -L $monitor_dir ]]
    for file in "${monitor_files[@]}"; do
        [[ -f "$monitor_source/$file" && ! -L "$monitor_source/$file" ]]
    done
    if systemctl is-active --quiet tx3-asf-monitor.timer; then monitor_timer_active=1; fi
fi
if [[ -n $suite_snapshot ]]; then
    [[ -z $restore && $suite_snapshot =~ ^/var/backups/tx3-suite-install\.[[:alnum:]]{6}$ ]]
    [[ -f "$suite_snapshot/snapshot-ready" && -f "$old/app/VERSION" ]]
    install -m 644 "$old/app/VERSION" "$stage/rollback-version"
    install -m 644 "$suite_snapshot/next-components.json" "$stage/suite-components.json"
    printf '%s\n' "${suite_snapshot##*/}" > "$stage/suite-rollback-id"
fi
rollback_needed=1
if (( was_active )); then
    systemctl stop tx3-panel.service
    if ! jobs_idle; then
        rollback_needed=0
        systemctl start tx3-panel.service
        exit 1
    fi
fi
if systemctl is-active --quiet tx3-panel-helper.socket; then systemctl stop tx3-panel-helper.socket; fi
rm -rf -- "$app"
mv -T -- "$stage" "$app"
for unit in "${units[@]}"; do
    if [[ -z $restore ]]; then
        install -m 644 "systemd/$unit" "$unit_path/"
    elif [[ -f "$restore/$unit" ]]; then
        cp -a --remove-destination "$restore/$unit" "$unit_path/$unit"
    else
        rm -f -- "$unit_path/$unit"
    fi
done
systemd-analyze verify "${units[@]/#/$unit_path/}"
systemctl daemon-reload
if (( no_start )); then
    rollback_needed=0
    printf 'Control Panel files installed. Previous files: %s\n' "$old"
    exit 0
fi
if [[ -n $monitor_source ]]; then
    systemctl stop tx3-asf-monitor.timer
    [[ $(systemctl show -p ActiveState --value tx3-asf-monitor.service) =~ ^(inactive|failed)$ ]]
    mkdir "$old/monitor"
    for file in "${monitor_files[@]}"; do
        [[ -f "$monitor_dir/$file" && ! -L "$monitor_dir/$file" ]]
        cp -a -- "$monitor_dir/$file" "$old/monitor/"
    done
    monitor_changed=1
    if [[ -n $restore ]]; then
        restore_monitor "$monitor_source"
    else
        for file in "${monitor_files[@]}"; do
            install -m 644 -- "$monitor_source/$file" "$monitor_dir/$file"
        done
    fi
    (cd "$monitor_dir"; /usr/bin/python3 -I -B -c 'import sys; sys.path.insert(0, "."); import collector; import asf; import metrics')
fi
systemctl enable --now tx3-panel.service
systemctl enable --now tx3-maintenance.timer
for attempt in {1..20}; do
    if curl --noproxy '*' -fsS --max-time 2 http://127.0.0.1:8780/ -o /dev/null 2>/dev/null; then
        break
    fi
    sleep 1
done
curl --noproxy '*' -fsS --max-time 5 http://127.0.0.1:8780/admin.js -o /dev/null
systemctl is-active --quiet tx3-panel.service
systemctl is-active --quiet tx3-panel-helper.socket
if [[ -z $restore ]]; then
    runuser -u tx3-panel -- /usr/bin/python3 -I -B -c '
import sys
sys.path.insert(0, "/opt/tx3-panel")
from server import helper_request
if helper_request("/run/tx3-panel-helper.sock", {"action": "pam-ready"}) != {"ready": True}:
    raise SystemExit("PAM preflight failed in the installed helper service")
'
fi
if [[ -n $monitor_source ]] && (( monitor_timer_active )); then systemctl start tx3-asf-monitor.timer; fi
if [[ -z $restore && -z $suite_snapshot && -f "$old/app/VERSION" ]] && ! cmp -s "$old/app/VERSION" "$app/VERSION"; then
    touch "$old/snapshot-ready"
    install -m 644 "$old/app/VERSION" "$app/rollback-version"
    printf '%s\n' "${old##*/}" > "$app/rollback-id"
fi
rollback_needed=0
if systemctl is-active --quiet tx3-backup-queue.timer && [ -x /opt/tx3-backup/backup.sh ]; then
    /opt/tx3-backup/backup.sh request || echo "Could not queue a backup" >&2
fi
printf 'Control Panel update PASS. Previous files: %s\n' "$old"
