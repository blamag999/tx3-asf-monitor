#!/bin/bash
# Safe Cockpit & PCP cleanup script for TX3.
# Default mode is --dry-run. Run with --apply --confirm only after Owner acceptance of CP V8.
set -Eeuo pipefail

MODE="dry-run"
CONFIRM=0
for arg in "$@"; do
    case "$arg" in
        --dry-run) MODE="dry-run" ;;
        --apply) MODE="apply" ;;
        --confirm) CONFIRM=1 ;;
        -h|--help)
            echo "Usage: $0 [--dry-run | --apply --confirm]"
            exit 0
            ;;
        *) echo "Unknown option: $arg" >&2; exit 2 ;;
    esac
done

if [[ "$MODE" == "apply" ]]; then
    [[ $EUID == 0 ]] || { echo "Run as root with --apply" >&2; exit 1; }
    [[ $CONFIRM == 1 ]] || { echo "Pass --confirm with --apply" >&2; exit 1; }
fi

run_cmd() {
    if [[ "$MODE" == "dry-run" ]]; then
        printf '[DRY-RUN] %s\n' "$*"
    else
        "$@"
    fi
}

echo "=== TX3 Cockpit & PCP Cleanup ($MODE) ==="

UNITS=(
    cockpit.socket
    cockpit.service
    pmcd.service
    pmlogger.service
    pmie.service
    pmproxy.service
    pmlogger_daily.timer
    pmie_daily.timer
)
for u in "${UNITS[@]}"; do
    if systemctl list-unit-files "$u" --no-legend 2>/dev/null | grep -q .; then
        run_cmd systemctl stop "$u" || true
        run_cmd systemctl disable "$u" || true
    fi
done

CUSTOM_PATHS=(
    /usr/local/share/cockpit/tx3-*
    /usr/share/cockpit/tx3-*
    /usr/local/libexec/tx3-cockpit*
    /etc/tx3-cockpit
    /var/lib/tx3-cockpit
)
for p in "${CUSTOM_PATHS[@]}"; do
    if [[ -e "$p" || -L "$p" ]]; then
        run_cmd rm -rf -- "$p"
    fi
done

# Check reverse dependencies before purging Cockpit/PCP packages; never run uncontrolled autoremove.
PKGS=(cockpit cockpit-ws cockpit-bridge cockpit-system pcp pcp-conf libpcp3)
PURGE_LIST=()
for pkg in "${PKGS[@]}"; do
    if dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -q "install ok installed"; then
        rdeps=$(apt-cache rdepends --installed "$pkg" 2>/dev/null | awk 'NR>2 {print $1}' | grep -Ev '^(cockpit|pcp|libpcp)' || true)
        if [[ -z "$rdeps" ]]; then
            PURGE_LIST+=("$pkg")
        else
            echo "[SKIP] $pkg has non-Cockpit/PCP reverse dependencies: $rdeps"
        fi
    fi
done

if (( ${#PURGE_LIST[@]} > 0 )); then
    run_cmd apt-get purge -y "${PURGE_LIST[@]}"
fi

for pcp_dir in /var/log/pcp /var/lib/pcp; do
    if [[ -d "$pcp_dir" ]]; then
        run_cmd rm -rf -- "$pcp_dir"
    fi
done

echo "Preserved: /opt/tx3-panel, /opt/tx3-backup, /opt/tx3-asf-monitor, /opt/tx3-recovery, /opt/asf, /opt/AdGuardHome, /etc/tx3-backup, /etc/tx3-panel, Tailscale, SSH, LAN."
