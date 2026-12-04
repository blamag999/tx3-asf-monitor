#!/bin/sh
# Explicit radio controls with wired Ethernet safety guard; no automatic execution at boot.
set -eu
STATE_DIR="/var/lib/tx3-system-optimization"
case "${1:-}" in
 status) nmcli radio; nmcli device status; rfkill list; exit 0 ;;
 wifi-on|wifi-off|bluetooth-on|bluetooth-off) ;;
 *) echo "Usage: sh tx3-radio.sh status|wifi-on|wifi-off|bluetooth-on|bluetooth-off" >&2; exit 2 ;;
esac
[ "$(id -u)" = 0 ] || { echo "Root required" >&2; exit 1; }
install -d -m 700 "$STATE_DIR"
case "$1" in
 wifi-off)
   devices=$(LC_ALL=C nmcli -t -f TYPE,STATE device status)
   printf '%s\n' "$devices" | grep -qx 'ethernet:connected' || { echo "No connected Ethernet; refusing" >&2; exit 1; }
   if printf '%s\n' "$devices" | grep -Eq '^(wifi|wifi-p2p):(connected|connecting)'; then
     echo "Wi-Fi in use; refusing" >&2; exit 1
   fi
   nmcli radio wifi > "$STATE_DIR/wifi-prior" 2>/dev/null || true
   nmcli radio wifi off ;;
 wifi-on) nmcli radio wifi on ;;
 bluetooth-off)
   rfkill list bluetooth > "$STATE_DIR/bt-prior" 2>/dev/null || true
   rfkill block bluetooth ;;
 bluetooth-on) rfkill unblock bluetooth ;;
esac
nmcli radio
rfkill list
