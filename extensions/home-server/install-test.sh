#!/bin/bash
# Install an isolated, non-enabled experiment only. No host DNS changes.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $# == 2 ]] || { echo "Usage: sudo bash install-test.sh TRUSTED_BINARY SHA256" >&2; exit 2; }
cd -- "$(dirname -- "$0")"
bin=$(realpath -- "$1")
digest=$2
[[ -f $bin && $digest =~ ^[a-fA-F0-9]{64}$ ]]
for cmd in sha256sum systemctl ss dig curl timeout flock; do command -v "$cmd" >/dev/null; done
exec 9>/run/lock/tx3-home-test.lock
flock -n 9
dir=/opt/tx3-home-test
unit=/etc/systemd/system/tx3-blocky-test.service
[[ ! -e $dir && ! -L $dir && ! -e $unit && ! -L $unit ]] || { echo "Existing experiment: remove explicitly first" >&2; exit 1; }
[[ -z $(ss -H -lntu '( sport = :5353 or sport = :4000 )') ]] || { echo "Trial port occupied" >&2; exit 1; }
created=0; unit_created=0
cleanup() {
  rc=$?
  if (( rc )); then
    if (( unit_created )); then
      systemctl stop tx3-blocky-test.service || true
      rm -f -- "$unit"
      systemctl daemon-reload || true
    fi
    if (( created )); then rm -rf -- "$dir"; fi
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
mkdir -m 755 -- "$dir"; created=1
install -m 755 -- "$bin" "$dir/blocky"
actual=$(sha256sum "$dir/blocky"); actual=${actual%% *}
[[ $actual == "${digest,,}" ]]
install -m 644 blocky-test.yml "$dir/"
install -m 644 lan_tools.py "$dir/"
install -m 644 tx3-blocky-test.service "$unit"; unit_created=1
systemctl daemon-reload
systemctl start tx3-blocky-test.service
bash test-device.sh
echo 'Trial installed and smoke tests passed; service is NOT enabled on boot.'
