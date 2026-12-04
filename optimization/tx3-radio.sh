#!/bin/sh
# Explicit wireless radio controls; independent of optimization provenance or restore points.
set -eu

wifi_status() {
  actual="unavailable"
  wifi_active="false"
  ethernet_connected="false"
  if command -v nmcli >/dev/null 2>&1; then
    w=$(LC_ALL=C nmcli radio wifi 2>/dev/null || true)
    case "$w" in
      enabled) actual="on" ;;
      disabled) actual="off" ;;
    esac
    devices=$(LC_ALL=C nmcli -t -f TYPE,STATE device status 2>/dev/null || true)
    if printf '%s\n' "$devices" | grep -Eq '^ethernet:connected'; then
      ethernet_connected="true"
    fi
    if printf '%s\n' "$devices" | grep -Eq '^(wifi|wifi-p2p):(connected|connecting)'; then
      wifi_active="true"
    fi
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
  echo "actual_radio=$actual"
  echo "wifi_active=$wifi_active"
  echo "ethernet_connected=$ethernet_connected"
}

bluetooth_status() {
  actual="unavailable"
  bt_connected="false"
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
  if [ "$actual" = "on" ] && command -v bluetoothctl >/dev/null 2>&1; then
    if [ -n "$(LC_ALL=C bluetoothctl devices Connected 2>/dev/null || true)" ]; then
      bt_connected="true"
    fi
  fi
  echo "actual_radio=$actual"
  echo "bt_connected=$bt_connected"
}

case "${1:-}" in
  status) nmcli radio 2>/dev/null || true; nmcli device status 2>/dev/null || true; rfkill list 2>/dev/null || true; exit 0 ;;
  status-wifi) wifi_status; exit 0 ;;
  status-bluetooth) bluetooth_status; exit 0 ;;
  wifi-on|wifi-off|bluetooth-on|bluetooth-off) ;;
  *) echo "Usage: sh tx3-radio.sh status|status-wifi|status-bluetooth|wifi-on|wifi-off [--force]|bluetooth-on|bluetooth-off" >&2; exit 2 ;;
esac

[ "$(id -u)" = 0 ] || { echo "Root required" >&2; exit 1; }

case "$1" in
  wifi-off)
    if [ "${2:-}" != "--force" ] && command -v nmcli >/dev/null 2>&1; then
      devices=$(LC_ALL=C nmcli -t -f TYPE,STATE device status 2>/dev/null || true)
      if printf '%s\n' "$devices" | grep -Eq '^(wifi|wifi-p2p):(connected|connecting)' && ! printf '%s\n' "$devices" | grep -qx 'ethernet:connected'; then
        echo "Wi-Fi is currently active without wired Ethernet; pass --force to confirm" >&2
        exit 1
      fi
    fi
    if command -v nmcli >/dev/null 2>&1; then
      nmcli radio wifi off
    elif command -v rfkill >/dev/null 2>&1; then
      rfkill block wifi
    else
      echo "No Wi-Fi control tool available" >&2
      exit 1
    fi
    wifi_status
    ;;
  wifi-on)
    if command -v nmcli >/dev/null 2>&1; then
      nmcli radio wifi on
    elif command -v rfkill >/dev/null 2>&1; then
      rfkill unblock wifi
    else
      echo "No Wi-Fi control tool available" >&2
      exit 1
    fi
    wifi_status
    ;;
  bluetooth-off)
    command -v rfkill >/dev/null 2>&1 || { echo "rfkill not available" >&2; exit 1; }
    rfkill block bluetooth
    bluetooth_status
    ;;
  bluetooth-on)
    command -v rfkill >/dev/null 2>&1 || { echo "rfkill not available" >&2; exit 1; }
    rfkill unblock bluetooth
    bluetooth_status
    ;;
esac
