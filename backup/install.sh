#!/bin/bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo "Run as root" >&2; exit 1; }
cd -- "$(dirname -- "$0")"
fresh=0
no_start=0
for option in "$@"; do
    case "$option" in
        --fresh) (( ! fresh )) || exit 2; fresh=1 ;;
        --no-start) (( ! no_start )) || exit 2; no_start=1 ;;
        *) exit 2 ;;
    esac
done
if (( fresh && ! no_start )); then
    echo "Use --fresh --no-start to stage a new installation" >&2
    exit 2
fi
bash -n backup.sh
python3 -m json.tool registry.json >/dev/null
systemd-analyze calendar '*-*-01 03:00:00' >/dev/null
for tool in rclone python3 flock gzip tar cmp sha256sum; do command -v "$tool" >/dev/null; done

exec 9>/run/lock/tx3-backup.lock
flock -n 9 || { echo "TX3 backup lock is busy" >&2; exit 1; }
# Failure to provision the pinned AES environment must precede any unit edits.
if [[ -z ${TX3_BACKUP_PYTHON:-} ]]; then
    bash aes-install.sh
fi
aes_python=${TX3_BACKUP_PYTHON:-$(bash aes-install.sh --path)}
"$aes_python" -I -c 'import pyzipper'
if (( ! fresh )) && systemctl is-enabled --quiet tx3-backup.timer; then
    conf=${TX3_RCLONE_CONF:-/etc/tx3-backup/rclone.conf}
    [[ -f $conf && ! -L $conf && -O $conf && $(stat -c '%a' "$conf") == 600 ]] ||
        { echo "Migrate rclone to a root-owned mode 600 configuration before upgrading backup" >&2; exit 1; }
    if [[ -f /etc/tx3-backup/passwords.json ]]; then
        "$aes_python" aes_archive.py check /etc/tx3-backup/passwords.json ||
            { echo "Initialize or restore the encrypted backup registry before enabling backup" >&2; exit 1; }
    fi
fi
queue_units=(tx3-backup-queue.service tx3-backup-queue.timer)
if (( fresh )); then
    for path in /opt/tx3-backup /etc/systemd/system/tx3-backup.{service,timer} /etc/systemd/system/tx3-backup-queue.{service,timer}; do
        [[ ! -e "$path" && ! -L "$path" ]] || { echo "Installation already exists: $path" >&2; exit 1; }
    done
    fresh_rollback() {
        local rc=$?
        trap - EXIT
        if (( rc )); then
            rm -f -- /etc/systemd/system/tx3-backup.{service,timer} /etc/systemd/system/tx3-backup-queue.{service,timer}
            rm -f -- /opt/tx3-backup/{backup.sh,registry.json,rclone-recovery.py,aes_archive.py,password_lifecycle.py,recovery_envelope.py}
            rmdir /opt/tx3-backup 2>/dev/null || true
            systemctl daemon-reload || true
        fi
        exit "$rc"
    }
    trap fresh_rollback EXIT
    trap 'exit 130' INT
    trap 'exit 143' TERM
    mkdir -m 700 /opt/tx3-backup
    install -m 644 registry.json rclone-recovery.py aes_archive.py password_lifecycle.py recovery_envelope.py /opt/tx3-backup/
    install -m 700 backup.sh /opt/tx3-backup/backup.sh
    install -m 644 systemd/tx3-backup.{service,timer} "${queue_units[@]/#/systemd/}" /etc/systemd/system/
    systemctl daemon-reload
    exit 0
fi

# An upgrade preserves the existing timer enablement.
backup_was_active=0
if [[ $(systemctl show -p ActiveState --value tx3-backup.timer) == active ]]; then backup_was_active=1; fi
[[ $(systemctl show -p ActiveState --value tx3-backup.service) =~ ^(inactive|failed|)$ ]]
mkdir -p /var/backups
old=$(mktemp -d /var/backups/tx3-v1-config.XXXXXX)
for path in /opt/tx3-backup/backup.sh /etc/systemd/system/tx3-backup.{service,timer}; do
    if [[ -f $path ]]; then cp -a "$path" "$old/"; fi
done
if [[ -e /opt/tx3-backup/registry.json ]]; then
    cp -a /opt/tx3-backup/registry.json "$old/"
fi
queue_was_installed=0
queue_was_active=0
queue_starting=0
if [[ -f /etc/systemd/system/tx3-backup-queue.timer ]]; then
    cp -a /etc/systemd/system/tx3-backup-queue.{service,timer} "$old/"
    queue_was_installed=1
    if systemctl is-active --quiet tx3-backup-queue.timer; then queue_was_active=1; fi
fi
for helper in rclone-recovery.py aes_archive.py password_lifecycle.py recovery_envelope.py; do
    if [[ -e "/opt/tx3-backup/$helper" ]]; then
        cp -a "/opt/tx3-backup/$helper" "$old/"
    fi
done
echo "Previous configuration: $old"

replaced=0
starting=0
rollback() {
    local rc=$? failed=0
    trap - EXIT
    trap '' INT TERM
    if (( rc == 0 )); then return; fi
    if (( replaced )); then
        if (( queue_starting && ! queue_was_installed )); then
            systemctl disable --now tx3-backup-queue.timer || failed=1
        fi
        for unit in "${queue_units[@]}"; do
            if [[ -e "$old/$unit" ]]; then
                cp -a --remove-destination "$old/$unit" /etc/systemd/system/ || failed=1
            else
                rm -f -- "/etc/systemd/system/$unit" || failed=1
            fi
        done
        systemctl stop tx3-backup.timer || failed=1
        # A catch-up job can be queued by Persistent=true. It cannot do
        # archive work while this process holds the shared lock.
        if (( starting )); then
            systemctl stop tx3-backup.service || failed=1
        fi
        if (( ! failed )); then
            for path in /opt/tx3-backup/backup.sh /etc/systemd/system/tx3-backup.{service,timer}; do
                if [[ -f $old/${path##*/} ]]; then
                    cp -a --remove-destination "$old/${path##*/}" "$path" || failed=1
                else
                    rm -f -- "$path" || failed=1
                fi
            done
            if [[ -e "$old/registry.json" ]]; then
                cp -a --remove-destination "$old/registry.json" /opt/tx3-backup/registry.json || failed=1
            else
                rm -f -- /opt/tx3-backup/registry.json || failed=1
            fi
            for helper in rclone-recovery.py aes_archive.py password_lifecycle.py recovery_envelope.py; do
                if [[ -e "$old/$helper" ]]; then
                    cp -a --remove-destination "$old/$helper" /opt/tx3-backup/ || failed=1
                else
                    rm -f -- "/opt/tx3-backup/$helper" || failed=1
                fi
            done
            systemctl daemon-reload || failed=1
        fi
    fi
    flock -u 9 || failed=1
    if (( backup_was_active && ! failed )); then
        systemctl start tx3-backup.timer && systemctl is-active --quiet tx3-backup.timer || failed=1
    fi
    if (( queue_was_active && ! failed )); then
        systemctl start tx3-backup-queue.timer || failed=1
    fi
    if (( failed )); then
        echo "Rollback incomplete; saved configuration: $old" >&2
    else
        echo "Previous backup configuration restored: $old" >&2
    fi
    exit "$rc"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if (( queue_was_active )); then systemctl stop tx3-backup-queue.timer; fi
if (( backup_was_active )); then systemctl stop tx3-backup.timer; fi
[[ $(systemctl show -p ActiveState --value tx3-backup.service) =~ ^(inactive|failed|)$ ]]
replaced=1
install -m 644 registry.json rclone-recovery.py aes_archive.py password_lifecycle.py recovery_envelope.py /opt/tx3-backup/
install -m 700 backup.sh /opt/tx3-backup/backup.sh
install -m 644 systemd/tx3-backup.{service,timer} "${queue_units[@]/#/systemd/}" /etc/systemd/system/
systemctl daemon-reload
if (( ! no_start )); then
    if (( backup_was_active )); then
        starting=1
        systemctl start tx3-backup.timer
        systemctl is-active --quiet tx3-backup.timer
    fi
    if (( backup_was_active && ! queue_was_installed )); then
        queue_starting=1
        systemctl enable --now tx3-backup-queue.timer
    elif (( queue_was_active )); then
        systemctl start tx3-backup-queue.timer
    fi
fi
trap - EXIT INT TERM
