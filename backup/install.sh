#!/bin/bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo "Run as root" >&2; exit 1; }
cd -- "$(dirname -- "$0")"
bash -n backup.sh
systemd-analyze calendar '*-*-01 03:00:00' >/dev/null
for tool in rclone python3 flock gzip tar cmp sha256sum; do command -v "$tool" >/dev/null; done
echo 'bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841  /var/backups/tx3/tx3-2026-12-02_030000.tar.gz' | sha256sum -c -

# This is an upgrade of the existing enabled TX3 timer. Preserve its enablement.
[[ $(systemctl is-enabled tx3-backup.timer) == enabled ]]
[[ $(systemctl show -p ActiveState --value tx3-backup.timer) == active ]]
exec 9>/run/lock/tx3-backup.lock
flock -n 9 || { echo "TX3 backup lock is busy" >&2; exit 1; }
[[ $(systemctl show -p ActiveState --value tx3-backup.service) =~ ^(inactive|failed)$ ]]
old=$(mktemp -d /var/backups/tx3-v1-config.XXXXXX)
cp -a /opt/tx3-backup/backup.sh "$old/backup.sh"
cp -a /etc/systemd/system/tx3-backup.{service,timer} "$old/"
echo "Previous configuration: $old"

replaced=0
starting=0
rollback() {
    local rc=$? failed=0
    trap - EXIT
    trap '' INT TERM
    if (( rc == 0 )); then return; fi
    if (( replaced )); then
        systemctl stop tx3-backup.timer || failed=1
        # A catch-up job can be queued by Persistent=true. It cannot do
        # archive work while this process holds the shared lock.
        if (( starting )); then
            systemctl stop tx3-backup.service || failed=1
        fi
        if (( ! failed )); then
            cp -a --remove-destination "$old/backup.sh" /opt/tx3-backup/backup.sh || failed=1
            cp -a --remove-destination "$old"/tx3-backup.{service,timer} /etc/systemd/system/ || failed=1
            systemctl daemon-reload || failed=1
        fi
    fi
    flock -u 9 || failed=1
    if (( ! failed )); then
        systemctl start tx3-backup.timer && systemctl is-active --quiet tx3-backup.timer || failed=1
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

systemctl stop tx3-backup.timer
[[ $(systemctl show -p ActiveState --value tx3-backup.service) =~ ^(inactive|failed)$ ]]
replaced=1
install -m 700 backup.sh /opt/tx3-backup/backup.sh
install -m 644 systemd/tx3-backup.service /etc/systemd/system/tx3-backup.service
install -m 644 systemd/tx3-backup.timer /etc/systemd/system/tx3-backup.timer
systemctl daemon-reload
starting=1
systemctl start tx3-backup.timer
systemctl is-active --quiet tx3-backup.timer
trap - EXIT INT TERM
