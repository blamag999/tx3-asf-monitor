#!/bin/bash
set -Eeuo pipefail
[[ $EUID == 0 ]]
exec 9>/run/lock/tx3-home-test.lock
flock -n 9
# Stop listener before removing its protection. Switch router to fallback first.
systemctl stop tx3-blocky.service
bash /opt/tx3-home-server/firewall.sh stop
echo 'LAN DNS stopped; configuration retained for inspection.'
