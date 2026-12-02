#!/bin/sh
set -eu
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
systemctl enable --now "$name.timer"
