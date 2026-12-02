#!/bin/bash
set -Eeuo pipefail
[[ $EUID == 0 ]]
exec 9>/run/lock/tx3-home-test.lock
flock -n 9
# Stop listener before removing its protection. Switch router to fallback first.
systemctl stop tx3-blocky.service
if nft list table inet tx3_home_dns >/dev/null 2>&1; then nft delete table inet tx3_home_dns; fi
echo 'LAN DNS stopped; configuration retained for inspection.'
