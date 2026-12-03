#!/bin/bash
# TX3 owns only these chains and their INPUT jumps. Tailscale's filter runs later.
set -Eeuo pipefail
[[ $EUID == 0 && $# == 1 ]]
case "$1" in
    start|stop) chain=TX3_DNS ;;
    management-start|management-stop) chain=TX3_MGMT ;;
    *) exit 2 ;;
esac
action=$1
exec 9>/run/lock/tx3-network-guard.lock
flock -x 9

if [[ $action == *start ]]; then
    if [[ $chain == TX3_DNS ]]; then
        : "${TX3_LAN_IF:?Missing LAN interface}" "${TX3_ROUTER_IPV4:?Missing router address}"
    else
        : "${TX3_LAN_IF:?Missing LAN interface}" "${TX3_MANAGEMENT_IPV4:?Missing LAN rescue network}"
    fi
    # EnvironmentFile values become restore input, so validate each token first.
    python3 - "$chain" <<'PY'
import ipaddress
import os
import re
import sys

interface = os.environ["TX3_LAN_IF"]
if not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.-]{0,14}", interface) or interface in ("lo", "tailscale0"):
    sys.exit("Invalid LAN interface")
try:
    if sys.argv[1] == "TX3_DNS":
        ipaddress.IPv4Address(os.environ["TX3_ROUTER_IPV4"])
    else:
        lan4 = ipaddress.IPv4Network(os.environ["TX3_MANAGEMENT_IPV4"])
        lan6 = os.environ.get("TX3_MANAGEMENT_IPV6")
        if lan4.prefixlen == 0 or (lan6 and ipaddress.IPv6Network(lan6).prefixlen == 0):
            raise ValueError
except ValueError:
    sys.exit("Invalid address or network for TX3 firewall")
PY
fi

rules() {
    local family=$1 interface=${TX3_LAN_IF:-} subnet
    if [[ $chain == TX3_DNS ]]; then
        printf '%s\n' "-A $chain -i lo -j RETURN"
        if [[ $family == 4 ]]; then
            printf '%s\n' "-A $chain -i $interface -s $TX3_ROUTER_IPV4/32 -j RETURN"
        fi
        printf '%s\n' "-A $chain -p tcp --dport 53 -j DROP" "-A $chain -p udp --dport 53 -j DROP"
    else
        printf '%s\n' "-A $chain -i lo -j RETURN" "-A $chain -i tailscale0 -j RETURN"
        if [[ $family == 4 ]]; then
            subnet=$TX3_MANAGEMENT_IPV4
        else
            subnet=${TX3_MANAGEMENT_IPV6:-}
        fi
        if [[ -n $subnet ]]; then
            printf '%s\n' "-A $chain -i $interface -s $subnet -j RETURN"
        fi
        printf '%s\n' "-A $chain -p tcp -m multiport --dports 22,1242,3003,8780 -j DROP"
    fi
}

plan() {
    local cmd=$1 family=$2 current line present=0
    current=$("$cmd" -w 5 -t mangle -S) || return
    printf '%s\n' '*mangle'
    while IFS= read -r line; do
        case "$line" in
            "-N $chain") present=1 ;;
            "-A INPUT -j $chain") printf '%s\n' "-D INPUT -j $chain" ;;
        esac
    done <<< "$current"
    if [[ $action == *start ]]; then
        if (( present )); then
            printf '%s\n' "-F $chain"
        else
            printf '%s\n' "-N $chain"
        fi
        rules "$family"
        printf '%s\n' "-I INPUT 1 -j $chain"
    elif (( present )); then
        printf '%s\n' "-F $chain" "-X $chain"
    fi
    printf '%s\n' COMMIT
}

for cmd in iptables ip6tables; do
    version=$("$cmd" --version)
    [[ $version == *'(nf_tables)' ]] || { echo 'TX3 firewall requires iptables-nft' >&2; exit 1; }
done
v4_plan=$(plan iptables 4)
v6_plan=$(plan ip6tables 6)
iptables-restore -w 5 --noflush --test <<< "$v4_plan"
ip6tables-restore -w 5 --noflush --test <<< "$v6_plan"
iptables-restore -w 5 --noflush <<< "$v4_plan"
ip6tables-restore -w 5 --noflush <<< "$v6_plan"

if [[ $action == start ]]; then
    # Retire only jumps installed by the old DNS service, after both new guards exist.
    # Retain the old chain for an operator rolling back to the prior release.
    current=$(iptables -w 5 -t filter -S INPUT)
    legacy_jumps=$(awk '
        /^-A INPUT -d [0-9.]+\/32 -p tcp -m tcp --dport 53 -j TX3_ADGUARD$/ ||
        /^-A INPUT -d [0-9.]+\/32 -p udp -m udp --dport 53 -j TX3_ADGUARD$/ {
            sub(/^-A /, "-D ")
            print
        }
    ' <<< "$current")
    if [[ -n $legacy_jumps ]]; then
        printf '%s\n' '*filter' "$legacy_jumps" COMMIT | iptables-restore -w 5 --noflush
    fi
fi
