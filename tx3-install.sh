#!/bin/bash
# TX3 Unified Installer & Lifecycle Manager
# Supports: install, update, repair, restore, health-check, uninstall
set -Eeuo pipefail
umask 077

SCRIPT_DIR=$(cd -- "$(dirname -- "$0")" && pwd)
MANIFEST_DIR=${TX3_MANIFEST_DIR:-/var/lib/tx3-panel}
MANIFEST_PATH="$MANIFEST_DIR/install-manifest.json"
LOCK_FILE=${TX3_INSTALL_LOCK:-/run/lock/tx3-unified-install.lock}

MODE=${1:-install}
case "$MODE" in
    install|update|repair|restore|health-check|uninstall|--help|-h)
        if [[ $# -gt 0 ]]; then shift; fi
        ;;
    *)
        echo "Usage: $0 <install|update|repair|restore|health-check|uninstall> [options]" >&2
        exit 2
        ;;
esac

TARGET_USER=
LAN_IP=
ROUTER_IP=
RCLONE_CONF=
PASSWORD_REGISTRY=
SNAPSHOT_SHA256=
SNAPSHOT=
WITH_HOME_TOOLS=0
DRY_RUN=0
CONFIRM=0

usage() {
    cat <<'HELP'
TX3 System Unified Installer (Armbian Bookworm ARM64)
Usage:
  tx3-install.sh install [options]
  tx3-install.sh update [options]
  tx3-install.sh repair [options]
  tx3-install.sh restore --rclone-conf FILE [--snapshot NAME] [options]
  tx3-install.sh health-check
  tx3-install.sh uninstall --confirm

Options:
  --user USER               Non-root owner user (auto-detected if omitted)
  --lan-ip IP               TX3 LAN IPv4 address (auto-detected if omitted)
  --router-ip IP            LAN gateway/router IPv4 for AdGuard firewall (auto-detected)
  --rclone-conf FILE        Path to rclone.conf for backup/restore
  --password-registry FILE  Protected password history from the verified recovery bundle
  --snapshot NAME           Specific backup snapshot for restore
  --sha256 DIGEST           Trusted SHA-256 for the named snapshot
  --with-home-server-tools  Install optional Home Server LAN/WOL tools
  --dry-run                 Validate environment and print planned actions
  --confirm                 Required for uninstall
HELP
}

if [[ "$MODE" == --help || "$MODE" == -h ]]; then
    usage
    exit 0
fi

while (( $# )); do
    case "$1" in
        --user) TARGET_USER=${2:?Missing --user}; shift 2 ;;
        --lan-ip) LAN_IP=${2:?Missing --lan-ip}; shift 2 ;;
        --router-ip) ROUTER_IP=${2:?Missing --router-ip}; shift 2 ;;
        --rclone-conf) RCLONE_CONF=${2:?Missing --rclone-conf}; shift 2 ;;
        --password-registry) PASSWORD_REGISTRY=${2:?Missing --password-registry}; shift 2 ;;
        --sha256) SNAPSHOT_SHA256=${2:?Missing --sha256}; shift 2 ;;
        --snapshot) SNAPSHOT=${2:?Missing --snapshot}; shift 2 ;;
        --with-home-server-tools) WITH_HOME_TOOLS=1; shift ;;
        --dry-run) DRY_RUN=1; shift ;;
        --confirm) CONFIRM=1; shift ;;
        --help|-h) usage; exit 0 ;;
        *) echo "Unknown option: $1" >&2; usage >&2; exit 2 ;;
    esac
done

log_cmd() {
    local status=$1 code=$2 msg=$3
    if [[ -x /opt/tx3-panel/cmdlog.py ]] || [[ -f "$SCRIPT_DIR/control-panel/cmdlog.py" ]]; then
        local tool=/opt/tx3-panel/cmdlog.py
        [[ -f "$tool" ]] || tool="$SCRIPT_DIR/control-panel/cmdlog.py"
        python3 -B "$tool" log --action "installer-$MODE" --status "$status" \
            --exit-code "$code" --command "tx3-install.sh $MODE" --output "$msg" >/dev/null 2>&1 || true
    fi
}

detect_user() {
    if [[ -n "$TARGET_USER" ]]; then
        id -u "$TARGET_USER" >/dev/null 2>&1 || { echo "User not found: $TARGET_USER" >&2; exit 1; }
        return
    fi
    if [[ -n "${SUDO_USER:-}" && "$SUDO_USER" != root ]]; then
        TARGET_USER=$SUDO_USER
        return
    fi
    TARGET_USER=$(awk -F: '$3 >= 1000 && $3 < 65000 && $1 != "nobody" {print $1; exit}' /etc/passwd || true)
    [[ -n "$TARGET_USER" ]] || { echo "Create an authorized non-root administrator first" >&2; exit 1; }
}

detect_network() {
    if [[ -z "$LAN_IP" ]] && command -v ip >/dev/null 2>&1; then
        LAN_IP=$(ip -4 route get 1.1.1.1 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="src"){print $(i+1); exit}}' || true)
    fi
    if [[ -z "$ROUTER_IP" ]] && command -v ip >/dev/null 2>&1; then
        ROUTER_IP=$(ip -4 route show default 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="via"){print $(i+1); exit}}' || true)
    fi
}

health_check() {
    local failures=0
    local services=(asf.service AdGuardHome.service tx3-adguard-firewall.service tailscaled.service tx3-panel.service tx3-panel-helper.socket vnstat.service)
    local timers=(tx3-asf-monitor.timer tx3-maintenance.timer)
    if [[ -r /etc/tx3-backup/passwords.json ]]; then
        timers+=(tx3-backup.timer)
    elif [[ -f /opt/tx3-backup/backup.sh ]]; then
        echo "Backup staged. Initialize and verify backup credentials before enabling its timers."
    fi
    echo "=== TX3 Health Check ==="
    for svc in "${services[@]}"; do
        local state
        state=$(systemctl is-active "$svc" 2>/dev/null || echo "inactive")
        printf "  %-32s %s\n" "$svc" "$state"
        if [[ "$state" != active ]]; then failures=$((failures + 1)); fi
    done
    for tmr in "${timers[@]}"; do
        local state enabled
        state=$(systemctl is-active "$tmr" 2>/dev/null || echo "inactive")
        enabled=$(systemctl is-enabled "$tmr" 2>/dev/null || echo "disabled")
        printf "  %-32s %s (%s)\n" "$tmr" "$state" "$enabled"
        if [[ "$state" != active || "$enabled" != enabled ]]; then failures=$((failures + 1)); fi
    done
    if command -v ss >/dev/null 2>&1; then
        local listening
        listening=$(ss -H -ltnu 2>/dev/null || true)
        for port in 22 53 8780; do
            if grep -qE ":${port}\b" <<< "$listening"; then
                printf "  port %-27s OK\n" "$port"
            else
                printf "  port %-27s MISSING\n" "$port"
                failures=$((failures + 1))
            fi
        done
        for port in 80 443 9443 3003 1242; do
            if grep -qE ":${port}\b" <<< "$listening"; then
                printf "  port %-27s OK\n" "$port"
            else
                printf "  port %-27s INACTIVE (optional/if configured)\n" "$port"
            fi
        done
    fi
    local failed_units
    failed_units=$(systemctl list-units --state=failed --no-legend --no-pager 2>/dev/null || true)
    if [[ -n "$failed_units" ]]; then
        echo "Failed systemd units:"
        echo "$failed_units"
        failures=$((failures + 1))
    fi
    if (( failures > 0 )); then
        echo "Health check finished with $failures issue(s)." >&2
        return 1
    fi
    echo "Health check PASS."
    return 0
}

if [[ "$MODE" == health-check ]]; then
    health_check
    exit $?
fi

[[ $EUID == 0 ]] || { echo "Run with sudo/root" >&2; exit 1; }

preflight_checks() {
    local arch codename free_mb
    arch=$(uname -m)
    if [[ "$arch" != aarch64 ]]; then
        echo "Unsupported architecture: $arch (expected aarch64)" >&2
        exit 1
    fi
    [[ -r /etc/armbian-release && -r /etc/os-release ]] || { echo "Armbian is required" >&2; exit 1; }
    if [[ -r /etc/os-release ]]; then
        codename=$(. /etc/os-release; printf '%s' "${VERSION_CODENAME:-}")
        if [[ "$codename" != bookworm ]]; then
            echo "Unsupported OS: expected Armbian Bookworm, detected $codename" >&2
            exit 1
        fi
    fi
    [[ $(id -u "$TARGET_USER") != 0 ]] && id -nG "$TARGET_USER" | tr " " "\n" | grep -qx sudo || { echo "An existing non-root sudo administrator is required" >&2; exit 1; }
    free_mb=$(df -PM / | awk 'END {print $4}')
    (( free_mb >= 512 )) || { echo "Insufficient disk space on /: ${free_mb} MiB (need >= 512 MiB)" >&2; exit 1; }

    # Check port conflicts only against non-TX3 processes
    if command -v ss >/dev/null 2>&1; then
        local ss_out
        ss_out=$(ss -H -ltnp 2>/dev/null || true)
        for port in 80 443 9443 8780; do
            if grep -qE ":${port}\b" <<< "$ss_out"; then
                if ! grep -E ":${port}\b" <<< "$ss_out" | grep -qE "tx3-panel|server\.py"; then
                    echo "Port $port is already bound by another process" >&2
                    exit 1
                fi
            fi
        done
    fi
}

install_dependencies() {
    local missing=()
    for pkg in python3 python3-venv curl unzip openssl rclone vnstat ca-certificates iproute2 iptables; do
        command -v "${pkg%%2}" >/dev/null 2>&1 || dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -qx 'install ok installed' || missing+=("$pkg")
    done
    if ! dpkg-query -W -f='${Status}' libicu72 2>/dev/null | grep -qx 'install ok installed'; then
        missing+=(libicu72)
    fi
    if (( ${#missing[@]} > 0 )); then
        DEBIAN_FRONTEND=noninteractive apt-get update
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
    fi
    systemctl enable --now vnstat.service >/dev/null 2>&1 || true
}

install_asf_if_needed() {
    if [[ -x /opt/asf/ArchiSteamFarm ]]; then
        return 0
    fi
    echo "Installing ArchiSteamFarm ARM64..."
    local tmp_asf
    tmp_asf=$(mktemp -d)
    trap 'rm -rf -- "$tmp_asf"' RETURN
    local asf_url="https://github.com/JustArchiNET/ArchiSteamFarm/releases/download/6.3.11.7/ASF-linux-arm64.zip"
    curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 --max-time 180 "$asf_url" -o "$tmp_asf/asf.zip"
    printf '%s  %s\n' ef5384a6afa434c008dce9ee11184578b5027879165449e8360d9b09f08448e9 "$tmp_asf/asf.zip" | sha256sum -c -
    install -d -m 755 /opt/asf /opt/asf/config
    unzip -q -o "$tmp_asf/asf.zip" -d /opt/asf
    chmod 755 /opt/asf/ArchiSteamFarm
    chown -R "$TARGET_USER:$(id -gn "$TARGET_USER")" /opt/asf
    if [[ ! -f /etc/systemd/system/asf.service ]]; then
        cat > /etc/systemd/system/asf.service <<EOF
[Unit]
Description=ArchiSteamFarm
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$TARGET_USER
WorkingDirectory=/opt/asf
ExecStart=/opt/asf/ArchiSteamFarm --no-restart
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
EOF
        systemctl daemon-reload
        systemctl enable asf.service
    fi
}

install_tailscale_if_needed() {
    if command -v tailscale >/dev/null 2>&1; then
        systemctl enable --now tailscaled.service >/dev/null 2>&1 || true
        return 0
    fi
    echo "Tailscale not found; install via https://tailscale.com/download/linux and run 'sudo tailscale up' manually."
}

install_service_hardening() {
    local asf_dropin=/etc/systemd/system/asf.service.d
    local adguard_dropin=/etc/systemd/system/AdGuardHome.service.d
    if [[ -x /opt/asf/ArchiSteamFarm ]]; then
        [[ ! -L $asf_dropin && ! -L $asf_dropin/tx3-hardening.conf ]] || return 1
        install -d -m 755 "$asf_dropin"
        install -m 644 "$SCRIPT_DIR/asf/systemd/asf.service.d/tx3-hardening.conf" "$asf_dropin/"
    fi
    if [[ -x /opt/AdGuardHome/AdGuardHome ]]; then
        [[ ! -L $adguard_dropin && ! -L $adguard_dropin/tx3-hardening.conf ]] || return 1
        install -d -m 755 "$adguard_dropin"
        install -m 644 "$SCRIPT_DIR/extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf" "$adguard_dropin/"
    fi
    systemctl daemon-reload
}

write_manifest() {
    local panel_ver="unknown"
    [[ -f "$SCRIPT_DIR/control-panel/VERSION" ]] && panel_ver=$(tr -d '\r\n' < "$SCRIPT_DIR/control-panel/VERSION")
    install -d -m 755 "$MANIFEST_DIR"
    python3 - "$MANIFEST_PATH" "$MODE" "$panel_ver" "$TARGET_USER" "$LAN_IP" <<'PY'
import datetime, json, sys
path, mode, ver, user, lan_ip = sys.argv[1:]
data = {
    "schema": 1,
    "panel_version": ver,
    "last_mode": mode,
    "user": user,
    "lan_ip": lan_ip,
    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
with open(path, "w", encoding="utf-8") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
PY
}

detect_user
detect_network

if (( DRY_RUN )); then
    if [[ "$MODE" != uninstall ]]; then preflight_checks; fi
    echo "DRY RUN: mode=$MODE user=$TARGET_USER lan_ip=${LAN_IP:-none} router_ip=${ROUTER_IP:-none}"
    uname -m
    df -h /
    echo "Dependencies (missing packages will be installed):"
    for pkg in python3 python3-venv curl unzip openssl rclone vnstat ca-certificates iproute2 iptables libicu72; do
        dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -qx "install ok installed" && echo "  $pkg installed" || echo "  $pkg missing"
    done
    exit 0
fi

exec 9>"$LOCK_FILE"
flock -n 9 || { echo "Another TX3 installation/update is already running" >&2; exit 1; }

if [[ "$MODE" == uninstall ]]; then
    (( CONFIRM )) || { echo "Use: $0 uninstall --confirm" >&2; exit 2; }
    if [[ -f "$SCRIPT_DIR/control-panel/install.sh" ]]; then
        bash "$SCRIPT_DIR/control-panel/install.sh" uninstall --confirm || true
    fi
    systemctl disable --now tx3-maintenance.timer tx3-asf-monitor.timer tx3-backup.timer tx3-backup-queue.timer 2>/dev/null || true
    rm -f -- /etc/systemd/system/tx3-maintenance.{service,timer} \
        /etc/systemd/system/tx3-asf-monitor.{service,timer} \
        /etc/systemd/system/tx3-backup.{service,timer} \
        /etc/systemd/system/tx3-backup-queue.{service,timer}
    rm -rf -- /opt/tx3-asf-monitor /opt/tx3-backup /opt/tx3-recovery
    systemctl daemon-reload
    echo "TX3 components uninstalled. SSH, Tailscale, AdGuard, ASF data and /var/backups/tx3 preserved."
    exit 0
fi

if [[ "$MODE" == restore ]]; then
    RCLONE_CONF=${RCLONE_CONF:-/etc/tx3-backup/rclone.conf}
    if [[ ! -r "$RCLONE_CONF" ]]; then
        echo "Supply the protected root-owned rclone configuration with --rclone-conf." >&2
        exit 1
    fi
    if [[ -z "$PASSWORD_REGISTRY" && -r /etc/tx3-backup/passwords.json ]]; then
        PASSWORD_REGISTRY=/etc/tx3-backup/passwords.json
    fi
    args=(--rclone-conf "$RCLONE_CONF")
    [[ -z "$SNAPSHOT" ]] || args+=(--snapshot "$SNAPSHOT")
    [[ -z "$SNAPSHOT_SHA256" ]] || args+=(--sha256 "$SNAPSHOT_SHA256")
    [[ -z "$PASSWORD_REGISTRY" ]] || args+=(--password-registry "$PASSWORD_REGISTRY")
    bash "$SCRIPT_DIR/recovery/recover.sh" "${args[@]}"
    write_manifest
    log_cmd "succeeded" 0 "Restore completed"
    echo "Restore complete. Sign in with your authorized Armbian account; re-authenticate Tailscale if needed."
    exit 0
fi

# install / update / repair
preflight_checks
install_dependencies
install_asf_if_needed
install_tailscale_if_needed

if [[ -f "$SCRIPT_DIR/monitor/install.sh" ]]; then
    bash "$SCRIPT_DIR/monitor/install.sh"
fi
if [[ -f "$SCRIPT_DIR/backup/install.sh" ]]; then
    if [[ -f /opt/tx3-backup/backup.sh ]]; then
        if systemctl is-active --quiet tx3-backup.timer; then
            bash "$SCRIPT_DIR/backup/install.sh"
        else
            echo "Backup already staged; preserving inactive schedule and configuration."
        fi
    else
        bash "$SCRIPT_DIR/backup/install.sh" --fresh --no-start
    fi
fi
if [[ -f "$SCRIPT_DIR/control-panel/install.sh" ]]; then
    bash "$SCRIPT_DIR/control-panel/install.sh" install
fi

install -d -m 755 /usr/local/libexec/tx3-optimization
install -m 755 "$SCRIPT_DIR"/optimization/{tx3-cpufreq.sh,tx3-journal-persistent.sh,tx3-journal-nocow.sh,tx3-radio.sh} /usr/local/libexec/tx3-optimization/

# Optional Home Server tools (do NOT enable tx3-home-status.timer)
if (( WITH_HOME_TOOLS )) && [[ -f "$SCRIPT_DIR/extensions/home-server/lan_tools.py" ]]; then
    install -d -m 755 /opt/tx3-home-server
    install -m 755 "$SCRIPT_DIR/extensions/home-server/lan_tools.py" /opt/tx3-home-server/
fi

install_service_hardening
systemctl enable --now asf.service

if [[ -n "$LAN_IP" && ! -f /etc/tx3-panel-lan/config.json && -f /opt/tx3-panel/configure.py ]]; then
    python3 -B /opt/tx3-panel/configure.py lan "$LAN_IP" || echo "LAN HTTPS setup skipped (configure manually with configure.py lan $LAN_IP)" >&2
fi

write_manifest
log_cmd "succeeded" 0 "tx3-install.sh $MODE completed"
health_check
