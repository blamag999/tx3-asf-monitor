#!/bin/bash
set -Eeuo pipefail
[[ $EUID == 0 ]]
exec 9>/run/lock/tx3-home-test.lock
flock -n 9
unit=/etc/systemd/system/tx3-blocky-test.service
if [[ -f $unit && ! -L $unit ]]; then
  systemctl stop tx3-blocky-test.service
  rm -- "$unit"
  systemctl daemon-reload
fi
[[ ! -L /opt/tx3-home-test ]]
rm -rf -- /opt/tx3-home-test
echo 'Trial removed; host DNS untouched.'
