#!/bin/sh
# Explicit radio controls with wired Ethernet safety guard; no automatic execution at boot.
set -eu
STATE_DIR="${TX3_OPT_STATE_DIR:-/var/lib/tx3-system-optimization}"

wifi_status() {
  actual="unavailable"
  if command -v nmcli >/dev/null 2>&1; then
    w=$(LC_ALL=C nmcli radio wifi 2>/dev/null || true)
    case "$w" in
      enabled) actual="on" ;;
      disabled) actual="off" ;;
    esac
  elif command -v rfkill >/dev/null 2>&1; then
    rf=$(LC_ALL=C rfkill list wifi 2>/dev/null || true)
    if [ -n "$rf" ]; then
      if printf '%s\n' "$rf" | grep -Eq 'Soft blocked: yes|Hard blocked: yes'; then
        actual="off"
      else
        actual="on"
      fi
    fi
  fi
  if [ "$actual" = "unavailable" ]; then
    echo "actual_radio=unavailable"
    echo "state=unsupported"
  elif [ "$actual" = "off" ]; then
    echo "actual_radio=off"
    if [ -f "$STATE_DIR/wifi-prior" ]; then
      echo "state=applied"
    else
      echo "state=unmanaged"
    fi
  else
    echo "actual_radio=on"
    echo "state=not_applied"
  fi
}

bluetooth_status() {
  actual="unavailable"
  if command -v rfkill >/dev/null 2>&1; then
    rf=$(LC_ALL=C rfkill list bluetooth 2>/dev/null || true)
    if [ -n "$rf" ]; then
      if printf '%s\n' "$rf" | grep -Eq 'Soft blocked: yes|Hard blocked: yes'; then
        actual="off"
      else
        actual="on"
      fi
    fi
  fi
  if [ "$actual" = "unavailable" ]; then
    echo "actual_radio=unavailable"
    echo "state=unsupported"
  elif [ "$actual" = "off" ]; then
    echo "actual_radio=off"
    if [ -f "$STATE_DIR/bt-prior" ]; then
      echo "state=applied"
    else
      echo "state=unmanaged"
    fi
  else
    echo "actual_radio=on"
    echo "state=not_applied"
  fi
}

case "${1:-}" in
 status) nmcli radio; nmcli device status; rfkill list; exit 0 ;;
 status-wifi) wifi_status; exit 0 ;;
 status-bluetooth) bluetooth_status; exit 0 ;;
 wifi-on|wifi-off|bluetooth-on|bluetooth-off) ;;
 *) echo "Usage: sh tx3-radio.sh status|status-wifi|status-bluetooth|wifi-on|wifi-off|bluetooth-on|bluetooth-off" >&2; exit 2 ;;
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
