#!/bin/bash
# Dedicated DNS protection for AdGuard Home. No global flush, no Tailscale modifications.
set -Eeuo pipefail
[[ $EUID == 0 && $# == 1 ]]
chain=TX3_ADGUARD
tx=192.168.31.11
router=192.168.31.1
ipt() { iptables -w 5 "$@"; }
exec 9>/run/lock/tx3-adguard-firewall.lock
flock -x 9
case "$1" in
 start)
    # This chain is reserved exclusively for this module.
    if ! ipt -S "$chain" >/dev/null 2>&1; then ipt -N "$chain"; fi
    # Install a deny guard before rebuilding any rules.
    ipt -I "$chain" 1 -j DROP
    for proto in tcp udp; do
        ipt -I INPUT 1 -d "$tx/32" -p "$proto" --dport 53 -j "$chain"
    done
    # Rebuild atomically using iptables-restore --noflush; if it fails, guard remains.
    iptables-restore -w 5 --noflush <<EOF
*filter
-F $chain
-A $chain -i eth0 -s $router/32 -j RETURN
-A $chain -j DROP
COMMIT
EOF
    ;;
 stop)
    # Only invoke after AdGuard Home has stopped.
    for proto in tcp udp; do
        while ipt -C INPUT -d "$tx/32" -p "$proto" --dport 53 -j "$chain" 2>/dev/null; do
            ipt -D INPUT -d "$tx/32" -p "$proto" --dport 53 -j "$chain"
        done
    done
    if ipt -S "$chain" >/dev/null 2>&1; then
        ipt -F "$chain"
        ipt -X "$chain"
    fi
    ;;
 *) exit 2;;
esac
