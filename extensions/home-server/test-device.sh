#!/bin/bash
set -Eeuo pipefail
unit=AdGuardHome.service
fw_unit=tx3-adguard-firewall.service
dns_host=${1:?Usage: sudo bash test-device.sh TX3_PRIVATE_IPV4}
dns_port=53
web_port=3003

systemctl is-active --quiet "$unit"
systemctl is-active --quiet "$fw_unit"
iptables -w 5 -t mangle -C INPUT -j TX3_DNS
ip6tables -w 5 -t mangle -C INPUT -j TX3_DNS

if command -v dig >/dev/null 2>&1; then
  query() { dig @"$dns_host" -p "$dns_port" +time=2 +tries=1 "$@"; }
  ok() {
    local result
    result=$(query "$@") || return 1
    grep -q 'status: NOERROR' <<<"$result" &&
    grep -Eq 'ANSWER: [1-9][0-9]*' <<<"$result"
  }
  ok example.com A
  ok example.com A +tcp
  query example.com A | grep 'Query time:'
fi

python3 - "$dns_host" "$dns_port" "$web_port" <<'PY'
import socket, sys
host, dns_port, web_port = sys.argv[1], int(sys.argv[2]), int(sys.argv[3])
for port in (dns_port, web_port):
    with socket.create_connection((host, port), timeout=2):
        pass
PY

systemctl show "$unit" -p ActiveState -p MemoryCurrent -p MemoryPeak -p CPUUsageNSec
echo 'PASS: AdGuard Home service, TX3_DNS IPv4 and IPv6 hooks, DNS :53 and Web UI :3003 verified'
