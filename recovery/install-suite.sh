#!/bin/bash
# Called by the Panel updater after the release signature and version checks.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
cd -- "$(dirname -- "$0")/.."
case "${1:-}" in
    "") [[ $# == 0 ]];;
    --rollback) [[ $# == 1 ]];;
    *) exit 2;;
esac
restore=
if [[ ${1:-} == --rollback ]]; then
    app=/opt/tx3-panel
    [[ -f "$app/suite-rollback-id" && ! -L "$app/suite-rollback-id" ]]
    read -r id < "$app/suite-rollback-id"
    [[ $id =~ ^tx3-suite-install\.[[:alnum:]]{6}$ ]]
    restore="/var/backups/$id"
    [[ -d $restore && ! -L $restore && $(stat -c '%u:%a' "$restore") == 0:700 ]]
    [[ -f "$restore/units" && -f "$restore/snapshot-ready" ]]
    cmp -s "$app/rollback-version" "$restore$app/VERSION"
else
    python3 - <<'PYTHON'
from pathlib import Path
import re

def version(path):
    tag = Path(path).read_text().strip()
    match = re.fullmatch(r"panel-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})", tag)
    if not match:
        raise SystemExit("Invalid version")
    return tuple(map(int, match.groups()))

if version("control-panel/VERSION") <= version("/opt/tx3-panel/VERSION"):
    raise SystemExit("Suite must be newer than the installed version")
PYTHON
fi
exec 9>/run/lock/tx3-suite-install.lock
flock -n 9
jobs=$(systemctl list-units 'tx3-panel-helper@*.service' --state=activating,active,deactivating --no-legend --no-pager)
[[ -z $jobs ]] || { echo "Wait for the running Control Panel job" >&2; exit 1; }

timers=(tx3-asf-monitor.timer tx3-backup.timer tx3-backup-queue.timer)
units=("${timers[@]}" tx3-panel.service tx3-panel-helper.socket tx3-maintenance.timer)
asf_dropin=/etc/systemd/system/asf.service.d
adguard_dropin=/etc/systemd/system/AdGuardHome.service.d
home=/opt/tx3-home-server
fw=/usr/local/sbin
paths=(
    /opt/tx3-panel
    /etc/systemd/system/tx3-panel.service
    /etc/systemd/system/tx3-panel-helper.socket /etc/systemd/system/tx3-panel-helper@.service
    /etc/systemd/system/tx3-maintenance.{service,timer}
    "$home"/{notify.py,status.py,lan_tools.py}
    /etc/systemd/system/tx3-home-status.{service,timer}
    "$fw"/{tx3-adguard-firewall,tx3-network-firewall}
    /etc/systemd/system/tx3-{adguard,management}-firewall.service
    "$adguard_dropin/firewall.conf"
    "$asf_dropin/tx3-hardening.conf" "$adguard_dropin/tx3-hardening.conf"
    /opt/tx3-asf-monitor/collector.py /opt/tx3-asf-monitor/asf.py /opt/tx3-asf-monitor/metrics.py
    /opt/tx3-backup/backup.sh /opt/tx3-backup/registry.json /opt/tx3-backup/rclone-recovery.py
    /opt/tx3-backup/aes_archive.py /opt/tx3-recovery
    /etc/systemd/system/tx3-asf-monitor.{service,timer}
    /etc/systemd/system/tx3-backup.{service,timer}
    /etc/systemd/system/tx3-backup-queue.{service,timer}
)
[[ -f /etc/tx3-asf-monitor/config.json && -d /opt/tx3-asf-monitor ]]
for path in "${paths[@]}"; do
    [[ ! -L $path ]] || { echo "Managed path is a symlink: $path" >&2; exit 1; }
done
[[ ! -L /opt/tx3-asf-monitor && ! -L /opt/tx3-backup ]]
[[ ! -L $asf_dropin && ! -L $adguard_dropin && ! -L $home ]]
old=$(mktemp -d /var/backups/tx3-suite-install.XXXXXX)
declare -A active enabled
for unit in "${units[@]}"; do
    active[$unit]=$(systemctl show -p ActiveState --value "$unit" 2>/dev/null || true)
    enabled[$unit]=$(systemctl is-enabled "$unit" 2>/dev/null || true)
    [[ ${active[$unit]} =~ ^(active|inactive|failed)?$ &&
       ${enabled[$unit]} =~ ^(enabled|disabled|static|not-found)?$ ]] ||
        { echo "Unsupported unit state: $unit" >&2; exit 1; }
    printf '%s %s %s\n' "$unit" "${active[$unit]:-inactive}" "${enabled[$unit]:-not-found}" >> "$old/units"
done
for path in "${paths[@]}"; do
    if [[ -e $path ]]; then cp -a --parents -- "$path" "$old"; fi
done

apply_snapshot() {
    local source=$1 unit state mode path failed=0
    for unit in "${units[@]}"; do
        if systemctl is-active --quiet "$unit"; then systemctl stop "$unit" || failed=1; fi
    done
    for unit in tx3-asf-monitor.service tx3-backup.service tx3-backup-queue.service; do
        if systemctl is-active --quiet "$unit"; then systemctl stop "$unit" || failed=1; fi
    done
    while read -r unit state mode; do
        [[ " ${units[*]} " == *" $unit "* ]] || return 1
        if [[ $mode == not-found && $(systemctl is-enabled "$unit" 2>/dev/null || true) == enabled ]]; then
            systemctl disable "$unit" || failed=1
        fi
    done < "$source/units"
    (( ! failed )) || return 1
    for path in "${paths[@]}"; do
        rm -rf -- "$path" || failed=1
        if [[ -e $source$path ]]; then cp -a -- "$source$path" "$path" || failed=1; fi
    done
    (( ! failed )) || return 1
    systemctl daemon-reload || return
    while read -r unit state mode; do
        [[ " ${units[*]} " == *" $unit "* ]] || return 1
        case "$mode" in
            enabled) systemctl enable "$unit" || failed=1 ;;
            disabled) systemctl disable "$unit" || failed=1 ;;
            static|not-found) ;;
            *) return 1 ;;
        esac
        if [[ $state == active ]]; then systemctl start "$unit" || failed=1; fi
    done < "$source/units"
    (( ! failed ))
}

rollback_armed=0
rollback() {
    local result=$?
    trap - EXIT
    trap '' INT TERM
    if (( result && rollback_armed )); then
        if apply_snapshot "$old"; then
            echo "Previous suite files restored: $old" >&2
        else
            echo "Suite rollback incomplete. Saved files: $old" >&2
        fi
    fi
    exit "$result"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ -n $restore ]]; then
    rollback_armed=1
    apply_snapshot "$restore"
    if [[ ${active[tx3-panel.service]} == active ]]; then
        curl --noproxy '*' -fsS --retry 5 --retry-connrefused --max-time 5 http://127.0.0.1:8780/admin.js -o /dev/null
    fi
    rollback_armed=0
    printf 'Previous TX3 suite restored. Saved replaced files: %s\n' "$old"
    exit 0
fi

# The Backup installer validates credentials before replacing its runtime.
if [[ -f /opt/tx3-backup/backup.sh ]]; then
    bash backup/install.sh --no-start
else
    bash backup/install.sh --fresh --no-start
fi
rollback_armed=1
systemctl stop tx3-asf-monitor.timer tx3-asf-monitor.service
bash monitor/install.sh --no-start
install -d -m 755 /opt/tx3-recovery/{recovery,backup,docs,extensions/home-server,armbian/ssh}
install -m 644 recovery/{recover.sh,inventory.sh,stage.py,apply.sh,restore-data.py,restore-adguard.sh,install-suite.sh} /opt/tx3-recovery/recovery/
install -m 644 backup/{registry.json,rclone-recovery.py,aes-install.sh,aes_archive.py,aes-requirements.txt} /opt/tx3-recovery/backup/
install -m 644 docs/07-RECOVERY.md /opt/tx3-recovery/docs/
install -m 644 extensions/home-server/{firewall.sh,install-lan.sh,stop-lan.sh,notify.py,status.py,lan_tools.py,tx3-adguard-firewall.service,tx3-management-firewall.service} /opt/tx3-recovery/extensions/home-server/
install -d -m 755 /opt/tx3-recovery/extensions/home-server/AdGuardHome.service.d
install -m 644 extensions/home-server/AdGuardHome.service.d/*.conf /opt/tx3-recovery/extensions/home-server/AdGuardHome.service.d/
install -m 644 armbian/ssh/00-tx3-no-x11.conf /opt/tx3-recovery/armbian/ssh/
bash /opt/tx3-recovery/recovery/recover.sh --help >/dev/null

for file in notify.py status.py lan_tools.py; do
    if [[ -f "$home/$file" ]]; then install -m 644 "extensions/home-server/$file" "$home/"; fi
done
for unit in tx3-home-status.{service,timer}; do
    if [[ -f "/etc/systemd/system/$unit" ]]; then install -m 644 "extensions/home-server/$unit" /etc/systemd/system/; fi
done
# Only replace compatible firewall installations. The staged policy remains
# available for explicit activation when a legacy site has no policy config.
if [[ -x "$fw/tx3-adguard-firewall" && -f /etc/tx3-adguard-firewall.conf ]]; then
    install -m 755 extensions/home-server/firewall.sh "$fw/tx3-adguard-firewall"
    install -m 644 extensions/home-server/tx3-adguard-firewall.service /etc/systemd/system/
    install -d -m 755 "$adguard_dropin"
    install -m 644 extensions/home-server/AdGuardHome.service.d/firewall.conf "$adguard_dropin/"
fi
if [[ -x "$fw/tx3-network-firewall" && -f /etc/tx3-management-firewall.conf ]]; then
    install -m 755 extensions/home-server/firewall.sh "$fw/tx3-network-firewall"
    install -m 644 extensions/home-server/tx3-management-firewall.service /etc/systemd/system/
fi
if [[ -x /opt/asf/ArchiSteamFarm ]]; then
    install -d -m 755 "$asf_dropin"
    install -m 644 asf/systemd/asf.service.d/tx3-hardening.conf "$asf_dropin/"
fi
if [[ -x /opt/AdGuardHome/AdGuardHome ]]; then
    install -d -m 755 "$adguard_dropin"
    install -m 644 extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf "$adguard_dropin/"
fi
systemctl daemon-reload

for unit in "${timers[@]}"; do
    if [[ ${active[$unit]} == active ]]; then
        systemctl start "$unit"
        systemctl is-active --quiet "$unit"
    fi
done
# Publish the suite rollback pointer as part of the Panel's staged tree.
touch "$old/snapshot-ready"
TX3_SUITE_SNAPSHOT="$old" bash control-panel/install.sh
rollback_armed=0
printf 'TX3 Suite installed. Saved files: %s\n' "$old"
