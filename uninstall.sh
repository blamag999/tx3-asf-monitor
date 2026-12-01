#!/bin/sh
set -eu
name=tx3-asf-monitor
if [ -e "/etc/systemd/system/$name.timer" ]; then
    systemctl disable --now "$name.timer"
    systemctl stop "$name.service"
fi
rm -f "/etc/systemd/system/$name.timer" "/etc/systemd/system/$name.service"
rm -f /opt/tx3-asf-monitor/collector.py /opt/tx3-asf-monitor/asf.py /opt/tx3-asf-monitor/metrics.py
systemctl daemon-reload
