#!/bin/bash
# Explicit LAN phase after isolated trial. Does not change host or router DNS.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $# == 3 && $3 == --activate-lan ]] || {
  echo 'Usage: sudo bash install-lan.sh TX3_PRIVATE_IPV4 ROUTER_PRIVATE_IPV4 --activate-lan' >&2; exit 2; }
cd -- "$(dirname -- "$0")"
tx=$1 router=$2
for cmd in python3 ip nft systemctl dig ss flock; do command -v "$cmd" >/dev/null; done
exec 9>/run/lock/tx3-home-test.lock
flock -n 9
systemctl is-active --quiet tx3-blocky-test.service
bash test-device.sh
python3 - "$tx" "$router" <<'PY'
import ipaddress as i, json, subprocess, sys
a,b=map(i.IPv4Address,sys.argv[1:])
private=[i.IPv4Network(x) for x in ('10.0.0.0/8','172.16.0.0/12','192.168.0.0/16')]
assert a!=b and any(a in x and b in x for x in private)
rows=json.loads(subprocess.check_output(['ip','-j','-4','addr','show']))
assert any(a==i.IPv4Address(x['local']) and b in i.IPv4Interface(f"{x['local']}/{x['prefixlen']}").network for row in rows for x in row.get('addr_info',[]))
PY
dir=/opt/tx3-home-server
cfg=/etc/tx3-home-server
unit=/etc/systemd/system/tx3-blocky.service
for p in "$dir" "$cfg" "$unit"; do [[ ! -e $p && ! -L $p ]]; done
! nft list table inet tx3_home_dns >/dev/null 2>&1
# Abort on any existing port 53 listener; do not change system resolver.
[[ -z $(ss -H -lntu 'sport = :53') ]] || { echo 'Port 53 in use; resolve separately' >&2; exit 1; }
# Require trial metrics port to be released before production service starts.
[[ -f /opt/tx3-home-test/blocky && ! -L /opt/tx3-home-test/blocky ]]
created=0; rules=0; stopped=0
cleanup() {
  rc=$?
  if (( rc )); then
    if (( created )); then
      systemctl disable --now tx3-blocky.service 2>/dev/null || true
      rm -f -- "$unit"; rm -rf -- "$dir" "$cfg"
      systemctl daemon-reload || true
    fi
    if (( rules )); then nft delete table inet tx3_home_dns || true; fi
    if (( stopped )); then systemctl start tx3-blocky-test.service || true; fi
  fi
}
trap cleanup EXIT
trap 'exit 130' INT
trap 'exit 143' TERM
systemctl stop tx3-blocky-test.service
stopped=1
created=1
install -d -m 755 "$dir" "$cfg"
install -m 755 /opt/tx3-home-test/blocky "$dir/blocky"
install -m 644 notify.py status.py lan_tools.py "$dir/"
sed "s/127.0.0.1:5353/$tx:53/" blocky-test.yml > "$cfg/blocky.yml"
chmod 644 "$cfg/blocky.yml"
install -m 644 tx3-blocky.service "$unit"
# Filter all non-router sources to the bound DNS IP. Runtime only.
nft -f - <<EOF
table inet tx3_home_dns {
 chain input {
  type filter hook input priority -5; policy accept;
  ip daddr $tx ip saddr != $router udp dport 53 drop
  ip daddr $tx ip saddr != $router tcp dport 53 drop
 }
}
EOF
rules=1
systemctl daemon-reload
systemctl start tx3-blocky.service
systemctl is-active --quiet tx3-blocky.service
echo 'LAN candidate started WITHOUT boot enable. Test DNS from router now. Runtime firewall is not persistent; do not enable autostart yet.'
