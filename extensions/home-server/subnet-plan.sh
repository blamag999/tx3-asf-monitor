#!/bin/sh
# Prints commands, does not modify sysctl, routes, or Tailscale preferences.
set -eu
[ "$#" -eq 1 ] || { echo 'Usage: sh subnet-plan.sh LAN_CIDR' >&2; exit 2; }
python3 - "$1" <<'PY'
import ipaddress, sys
n = ipaddress.IPv4Network(sys.argv[1], strict=True)
if not any(n.subnet_of(ipaddress.IPv4Network(x)) for x in ("10.0.0.0/8","172.16.0.0/12","192.168.0.0/16")) or n.prefixlen < 16:
    raise SystemExit("Expected explicit private LAN subnet /16 or smaller")
print("Review existing advertised routes and ACL before applying:")
print("sudo sysctl -w net.ipv4.ip_forward=1")
print("sudo tailscale set --advertise-routes=" + str(n))
print("Approve route in tailnet admin console; verify access ACL and test over mobile data.")
print("Rollback: restore previous advertised routes and previous forwarding setting.")
PY
