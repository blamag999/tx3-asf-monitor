#!/bin/sh
set -eu
case "${1:-}" in
    "") [ "$#" -eq 0 ] || exit 2 ;;
    --no-start) [ "$#" -eq 1 ] || exit 2 ;;
    *) exit 2 ;;
esac
cd "$(dirname "$0")"
name=tx3-asf-monitor
install -d -m 755 "/opt/$name"
install -m 644 collector.py asf.py metrics.py "/opt/$name/"
install -d -m 700 "/etc/$name"
if [ ! -e "/etc/$name/config.json" ]; then
    install -m 600 config.example.json "/etc/$name/config.json"
fi
chmod 600 "/etc/$name/config.json"
install -m 644 systemd/* /etc/systemd/system/
systemctl daemon-reload
if [ "$#" -eq 0 ]; then
    systemctl enable --now "$name.timer"
    if systemctl is-active --quiet tx3-backup-queue.timer && [ -x /opt/tx3-backup/backup.sh ]; then
        /opt/tx3-backup/backup.sh request || echo "Could not queue a backup" >&2
    fi
fi
