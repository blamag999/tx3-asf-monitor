#!/bin/bash
set -Eeuo pipefail
[[ $EUID == 0 ]]
exec 9>/run/lock/tx3-adguard-lan.lock
flock -n 9
# Stop listener before removing its protection. Switch router to fallback first.
systemctl stop AdGuardHome.service
systemctl stop tx3-adguard-firewall.service 2>/dev/null || /usr/local/sbin/tx3-adguard-firewall stop
echo 'AdGuard Home LAN DNS stopped; configuration retained for inspection.'
