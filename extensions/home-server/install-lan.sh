#!/bin/bash
# Explicit LAN activation for AdGuard Home v1.0.1. Preserves existing config and credentials.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $# == 3 && $3 == --activate-lan ]] || {
  echo 'Usage: sudo bash install-lan.sh TX3_PRIVATE_IPV4 ROUTER_PRIVATE_IPV4 --activate-lan' >&2; exit 2; }
cd -- "$(dirname -- "$0")"
tx=$1 router=$2
for cmd in python3 ip iptables ip6tables iptables-restore ip6tables-restore systemctl ss flock; do command -v "$cmd" >/dev/null; done
exec 9>/run/lock/tx3-adguard-lan.lock
flock -n 9
interface=$(python3 - "$tx" "$router" <<'PY'
import ipaddress as i, json, subprocess, sys
a, b = map(i.IPv4Address, sys.argv[1:])
private = [i.IPv4Network(x) for x in ('10.0.0.0/8', '172.16.0.0/12', '192.168.0.0/16')]
if a == b or not any(a in network and b in network for network in private):
    sys.exit("Expected distinct private IPv4 addresses on the same LAN")
rows = json.loads(subprocess.check_output(["ip", "-j", "-4", "addr", "show"]))
interfaces = {
    row["ifname"] for row in rows for x in row.get("addr_info", [])
    if a == i.IPv4Address(x["local"])
    and b in i.IPv4Interface(f"{x['local']}/{x['prefixlen']}").network
}
if len(interfaces) != 1:
    sys.exit("Cannot identify one LAN interface for TX3 and its router")
print(interfaces.pop())
PY
)
[[ $interface =~ ^[a-zA-Z0-9][a-zA-Z0-9_.-]{0,14}$ && $interface != lo && $interface != tailscale0 ]]
[[ -x /opt/AdGuardHome/AdGuardHome && -f /opt/AdGuardHome/AdGuardHome.yaml ]]
# Abort on any unexpected port 53 listener; preserve systemd-resolved loopback stubs.
if ss -H -lntu 'sport = :53' | awk -v tx="$tx" '
    $5 !~ /^127[.]0[.]0[.](53|54)(%lo)?:53$/ && $5 !~ /^\[::1\]:53$/ && $5 != tx":53" {bad=1}
    END {exit !bad}
'; then
  echo 'Unexpected port 53 listener; resolve separately' >&2; exit 1
fi

dir=/opt/tx3-home-server
fw_bin=/usr/local/sbin/tx3-adguard-firewall
fw_unit=/etc/systemd/system/tx3-adguard-firewall.service
fw_config=/etc/tx3-adguard-firewall.conf
dropin_dir=/etc/systemd/system/AdGuardHome.service.d
dropin_file="$dropin_dir/firewall.conf"

install -d -m 755 "$dir" "$dropin_dir"
install -m 644 notify.py status.py lan_tools.py "$dir/"
install -m 755 firewall.sh "$fw_bin"
install -m 644 tx3-adguard-firewall.service "$fw_unit"
install -m 644 AdGuardHome.service.d/firewall.conf "$dropin_file"
config_stage=$(mktemp "${fw_config}.XXXXXX")
trap 'rm -f -- "$config_stage"' EXIT
printf 'TX3_LAN_IF=%s\nTX3_ROUTER_IPV4=%s\n' "$interface" "$router" > "$config_stage"
mv -fT -- "$config_stage" "$fw_config"
systemd-analyze verify "$fw_unit"
systemctl daemon-reload
systemctl reload-or-restart tx3-adguard-firewall.service
systemctl enable tx3-adguard-firewall.service
systemctl enable --now AdGuardHome.service
systemctl is-active --quiet tx3-adguard-firewall.service
systemctl is-active --quiet AdGuardHome.service
echo 'AdGuard Home LAN firewall and service active.'
