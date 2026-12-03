#!/bin/bash
# Called by the Panel updater after the release signature and version checks.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
cd -- "$(dirname -- "$0")/.."
case "$(cat /opt/tx3-panel/VERSION)" in
    panel-v1.1.5|panel-v1.2.0|panel-v1.2.1) ;;
    *) echo "Unsupported installed Panel version" >&2; exit 1 ;;
esac
[[ $(cat control-panel/VERSION) == panel-v1.2.2 ]]
exec 9>/run/lock/tx3-suite-install.lock
flock -n 9

timers=(tx3-asf-monitor.timer tx3-backup.timer tx3-backup-queue.timer)
asf_dropin=/etc/systemd/system/asf.service.d
adguard_dropin=/etc/systemd/system/AdGuardHome.service.d
paths=(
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
[[ ! -L $asf_dropin && ! -L $adguard_dropin ]]
old=$(mktemp -d /var/backups/tx3-suite-install.XXXXXX)
declare -A active enabled
for unit in "${timers[@]}"; do
    if [[ $unit == tx3-backup-queue.timer && ! -e /etc/systemd/system/$unit ]]; then
        active[$unit]=inactive
        enabled[$unit]=not-found
        continue
    fi
    active[$unit]=$(systemctl show -p ActiveState --value "$unit")
    enabled[$unit]=$(systemctl is-enabled "$unit" 2>/dev/null || true)
    case "${active[$unit]}:${enabled[$unit]}" in
        active:enabled|inactive:enabled|inactive:disabled|inactive:not-found|inactive:) ;;
        *) echo "Unsupported timer state: $unit" >&2; exit 1 ;;
    esac
done
for path in "${paths[@]}"; do
    if [[ -e $path ]]; then cp -a --parents -- "$path" "$old"; fi
done
rollback_armed=0
queue_enabled=0
rollback() {
    local result=$? failed=0
    trap - EXIT
    trap '' INT TERM
    if (( result && rollback_armed )); then
        systemctl stop tx3-asf-monitor.timer tx3-backup.timer || failed=1
        if (( queue_enabled )); then
            systemctl stop tx3-backup-queue.timer || failed=1
            if [[ ${enabled[tx3-backup-queue.timer]} != enabled ]]; then
                systemctl disable tx3-backup-queue.timer || failed=1
            fi
        fi
        systemctl stop tx3-asf-monitor.service tx3-backup.service || failed=1
        if [[ -f /etc/systemd/system/tx3-backup-queue.service ]]; then
            systemctl stop tx3-backup-queue.service || failed=1
        fi
        for path in "${paths[@]}"; do
            rm -rf -- "$path" || failed=1
            if [[ -e $old$path ]]; then cp -a -- "$old$path" "$path" || failed=1; fi
        done
        systemctl daemon-reload || failed=1
        for unit in "${timers[@]}"; do
            if [[ ${active[$unit]} == active ]]; then systemctl start "$unit" || failed=1; fi
        done
        if (( failed )); then
            echo "Suite rollback incomplete. Saved files: $old" >&2
        else
            echo "Previous suite files restored: $old" >&2
        fi
    fi
    exit "$result"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

# Backup's installer takes its normal shared lock and verifies the local baseline.
bash backup/install.sh --no-start
rollback_armed=1
systemctl stop tx3-asf-monitor.timer tx3-asf-monitor.service
bash monitor/install.sh --no-start
install -d -m 755 /opt/tx3-recovery/{recovery,backup,docs}
install -m 644 recovery/{recover.sh,inventory.sh,stage.py,apply.sh,restore-data.py,restore-adguard.sh} /opt/tx3-recovery/recovery/
install -m 644 backup/{registry.json,rclone-recovery.py,aes-install.sh,aes_archive.py,aes-requirements.txt} /opt/tx3-recovery/backup/
install -m 644 docs/07-RECOVERY.md /opt/tx3-recovery/docs/
bash /opt/tx3-recovery/recovery/recover.sh --help >/dev/null

if [[ -x /opt/asf/ArchiSteamFarm ]]; then
    install -d -m 755 "$asf_dropin"
    install -m 644 asf/systemd/asf.service.d/tx3-hardening.conf "$asf_dropin/"
fi
if [[ -x /opt/AdGuardHome/AdGuardHome ]]; then
    install -d -m 755 "$adguard_dropin"
    install -m 644 extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf "$adguard_dropin/"
fi
systemctl daemon-reload

if [[ ${active[tx3-asf-monitor.timer]} == active ]]; then
    systemctl start tx3-asf-monitor.timer
    systemctl is-active --quiet tx3-asf-monitor.timer
fi
systemctl start tx3-backup.timer
systemctl is-active --quiet tx3-backup.timer
queue_enabled=1
systemctl enable --now tx3-backup-queue.timer
systemctl is-active --quiet tx3-backup-queue.timer
# Panel goes last and performs its own health check and rollback.
bash control-panel/install.sh
rollback_armed=0
printf 'TX3 Suite installed. Saved files: %s\n' "$old"
