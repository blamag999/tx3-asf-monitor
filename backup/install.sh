#!/bin/bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]] || { echo "Run as root"; exit 1; }
cd -- "$(dirname -- "$0")"
bash -n backup.sh
systemd-analyze calendar '*-*-01 03:00:00' >/dev/null
echo 'bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841  /var/backups/tx3/tx3-2026-12-02_030000.tar.gz' | sha256sum -c -
old=$(mktemp -d /var/backups/tx3-v1-config.XXXXXX)
systemctl stop tx3-backup.timer
exec 9>/run/lock/tx3-backup.lock
if ! flock -n 9; then systemctl start tx3-backup.timer; exit 1; fi
if systemctl is-active --quiet tx3-backup.service; then systemctl start tx3-backup.timer; exit 1; fi
cp -a /opt/tx3-backup/backup.sh "$old/backup.sh"
cp -a /etc/systemd/system/tx3-backup.{service,timer} "$old/"
rollback() {
    rc=$?
    trap - ERR
    install -m 700 "$old/backup.sh" /opt/tx3-backup/backup.sh
    install -m 644 "$old/tx3-backup.service" /etc/systemd/system/tx3-backup.service
    install -m 644 "$old/tx3-backup.timer" /etc/systemd/system/tx3-backup.timer
    systemctl daemon-reload
    systemctl start tx3-backup.timer
    exit "$rc"
}
trap rollback ERR
install -m 700 backup.sh /opt/tx3-backup/backup.sh
install -m 644 systemd/tx3-backup.service /etc/systemd/system/tx3-backup.service
install -m 644 systemd/tx3-backup.timer /etc/systemd/system/tx3-backup.timer
systemctl daemon-reload
flock -u 9
systemctl start tx3-backup.timer
systemctl is-active --quiet tx3-backup.timer
trap - ERR
echo "Previous configuration: $old"
systemctl list-timers tx3-backup.timer --no-pager -l
