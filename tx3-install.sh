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
    install|update|repair|restore|health-check|uninstall|rollback|help|--help|-h)
        if [[ $# -gt 0 ]]; then shift; fi
        ;;
    *)
        echo "Usage: $0 <install|update|repair|restore|health-check|uninstall> [options]" >&2
        exit 2
        ;;
esac

SETUP_NAS=
SETUP_MAC=
SETUP_PREFIX=24
SETUP_ROUTER=
TARGET_USER=
LAN_IF=
COMPONENTS=panel,asf,monitor,adguard,tailscale,vnstat,backup,optimization
RESTORE_ARGS=()
SELECTION_EXPLICIT=0
RESUME=0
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
  tx3-install.sh update [--snapshot PANEL_RELEASE_TAG]
  tx3-install.sh repair [options]
  tx3-install.sh restore (--local FILE | --rclone-conf FILE) [recovery options]
  tx3-install.sh rollback
  tx3-install.sh install --interactive
  tx3-install.sh health-check
  tx3-install.sh uninstall --confirm

Options:
  --components LIST         Comma-separated panel,asf,monitor,adguard,tailscale,vnstat,backup,optimization
  --resume                  Retry a previous installation or restore
  --interactive             Prompt for components (default uses the full suite)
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

if [[ "$MODE" == help || "$MODE" == --help || "$MODE" == -h ]]; then
    usage
    exit 0
fi

while (( $# )); do
    case "$1" in
        --components) SELECTION_EXPLICIT=1; COMPONENTS=${2:?Missing --components}; shift 2 ;;
        --interactive)
            SELECTION_EXPLICIT=1
            read -r -p "Components [$COMPONENTS]: " answer
            COMPONENTS=${answer:-$COMPONENTS}
            if [[ $MODE == install && ! -e $MANIFEST_DIR/modules.json && ,$COMPONENTS, == *,panel,* ]]; then
                read -r -p "NAS IPv4 (optional, Enter to skip): " SETUP_NAS
                if [[ -n $SETUP_NAS ]]; then
                    read -r -p "NAS subnet prefix [24]: " prefix
                    SETUP_PREFIX=${prefix:-24}
                    read -r -p "NAS Ethernet MAC for WOL (optional): " SETUP_MAC
                fi
                read -r -p "Router IPv4 (Enter for automatic): " SETUP_ROUTER
                python3 -I -B - "$SCRIPT_DIR/control-panel" "$SETUP_NAS" "$SETUP_MAC" "$SETUP_PREFIX" "$SETUP_ROUTER" <<'CHECK'
import sys
sys.path.insert(0, sys.argv[1])
import panel_modules as m
cfg = dict(schema=1, complete=False, modes=dict.fromkeys(m.IDS, "off"), network=m.DEFAULTS.copy())
cfg["network"].update(ip=sys.argv[2] or m.DEFAULTS["ip"], mac=sys.argv[3], prefix=int(sys.argv[4]), router=sys.argv[5])
m.validate(cfg)
CHECK
            fi
            shift ;;
        --local|--remote|--password-file|--recovery-key)
            RESTORE_ARGS+=("$1" "${2:?Missing recovery option value}"); shift 2 ;;
        --resume) RESUME=1; RESTORE_ARGS+=("$1"); shift ;;
        --latest|--verify-only|--stage-only)
            RESTORE_ARGS+=("$1"); shift ;;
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

selected() {
    [[ ,$COMPONENTS, == *,"$1",* ]]
}

health_check() {
    local component unit state probe failures=0 pending=0
    local -a units
    IFS=, read -ra components <<< "$COMPONENTS"
    for component in "${components[@]}"; do
        state=Ready
        units=()
        case "$component" in
            panel)
                units=(tx3-panel.service tx3-panel-helper.socket tx3-maintenance.timer)
                curl --noproxy '*' -fsS --max-time 3 http://127.0.0.1:8780/admin.js >/dev/null || state=Failed
                if [[ ! -f /etc/tx3-panel-lan/config.json && $state == Ready ]]; then
                    state="Pending configuration"
                fi ;;
            asf)
                units=(asf.service)
                if python3 - "$SCRIPT_DIR/monitor" <<'PYASF'
import json
from pathlib import Path
import sys
sys.path.insert(0, sys.argv[1])
import asf

password = Path("/etc/tx3-panel-asf/ipc-password")
if not password.is_file():
    password = Path("/etc/tx3-asf-monitor/config.json")
    value = json.loads(password.read_text()).get("ipc_password") if password.is_file() else ""
else:
    value = password.read_text().strip()
result = asf.collect(value)
if any(bot.get("IsConnectedAndLoggedOn") is True for bot in result.get("bots") or []):
    sys.exit(0)
sys.exit(3 if result.get("Version") else 4)
PYASF
                then
                    state=Ready
                else
                    probe=$?
                    if (( probe == 3 )); then state="Pending authentication"; else state=Failed; fi
                fi ;;
            monitor)
                units=(tx3-asf-monitor.timer)
                [[ -s /var/lib/private/tx3-asf-monitor/state.json &&
                   $(systemctl show --property=Result --value tx3-asf-monitor.service) == success ]] || state=Failed ;;
            adguard)
                units=(AdGuardHome.service)
                if systemctl cat AdGuardHome.service | grep -Fq 'IPAddressDeny=any'; then
                    state="Pending configuration"
                else
                    units+=(tx3-adguard-firewall.service)
                fi ;;
            tailscale)
                units=(tailscaled.service)
                if ! tailscale status --json 2>/dev/null |
                    python3 -c 'import json,sys; sys.exit(json.load(sys.stdin).get("BackendState") != "Running")' 2>/dev/null; then
                    state="Pending authentication"
                fi ;;
            vnstat) units=(vnstat.service) ;;
            backup)
                if systemctl is-enabled --quiet tx3-backup.timer; then
                    units=(tx3-backup.timer tx3-backup-queue.timer)
                elif [[ -x /opt/tx3-backup/backup.sh ]]; then
                    state="Pending configuration"
                else
                    state=Failed
                fi ;;
            optimization)
                compgen -G '/sys/devices/system/cpu/cpufreq/policy*' >/dev/null || state=Unsupported ;;
        esac
        for unit in "${units[@]}"; do
            if ! systemctl is-active --quiet "$unit"; then state=Failed; fi
        done
        printf '  %-16s %s\n' "$component" "$state"
        case "$state" in
            Failed) failures=$((failures + 1)) ;;
            Pending*) pending=$((pending + 1)) ;;
        esac
    done
    if (( failures )); then return 1; fi
    if (( pending )); then return 3; fi
    echo 'Health check PASS.'
}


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

    [[ $(ps -p 1 -o comm=) == systemd ]] || { echo "systemd must be PID 1" >&2; exit 1; }
    for tool in apt-get dpkg-query df flock curl python3 ip ss systemctl sha256sum; do
        command -v "$tool" >/dev/null || { echo "Missing dependency: $tool" >&2; exit 1; }
    done
    if selected adguard && [[ ! -f /etc/systemd/system/AdGuardHome.service ]]; then
        [[ -z $(ss -H -lntu '( sport = :53 or sport = :3000 )') ]] || { echo "AdGuard port conflict (53 or 3000)" >&2; exit 1; }
    fi
    # Check port conflicts only against non-TX3 processes
    if selected asf && ! systemctl is-active --quiet asf.service; then
        [[ -z $(ss -H -ltn 'sport = :1242') ]] || { echo "ASF IPC port conflict (1242)" >&2; exit 1; }
    fi
    if selected panel; then
        local ss_out panel_pid
        panel_pid=$(systemctl show --property=MainPID --value tx3-panel.service)
        for port in 80 443 9443 8780; do
            ss_out=$(ss -H -ltnp "sport = :$port" 2>/dev/null || true)
            if [[ -n "$ss_out" ]]; then
                if [[ -z "$panel_pid" || "$panel_pid" == 0 ]] || grep -vF "pid=$panel_pid," <<< "$ss_out" >/dev/null; then
                    echo "Port $port is already bound by another process" >&2
                    exit 1
                fi
            fi
        done
    fi
    if selected monitor && [[ -z "$LAN_IF" && ! -e /etc/tx3-asf-monitor/config.json ]]; then
        echo "Unable to detect a network interface for monitor" >&2
        exit 1
    fi
}

install_dependencies() {
    local -a missing=() packages=(python3 ca-certificates curl iproute2)
    if selected asf; then packages+=(libicu72 unzip); fi
    if selected panel; then packages+=(openssl libpam0g); fi
    if selected backup; then packages+=(python3-venv rclone); fi
    if selected vnstat; then packages+=(vnstat); fi
    if selected adguard; then packages+=(iptables); fi
    for pkg in "${packages[@]}"; do
        if ! dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -qx 'install ok installed'; then
            missing+=("$pkg")
        fi
    done
    if (( ${#missing[@]} > 0 )); then
        DEBIAN_FRONTEND=noninteractive apt-get update
        DEBIAN_FRONTEND=noninteractive apt-get install -y --no-install-recommends "${missing[@]}"
    fi
    if selected vnstat; then systemctl enable --now vnstat.service; fi
}

install_asf_if_needed() {
    local asf_user
    asf_user=$(systemctl show --property=User --value asf.service)
    asf_user=${asf_user:-$TARGET_USER}
    [[ $(id -u "$asf_user") != 0 && "$asf_user" =~ ^[a-z_][a-z0-9_-]*$ ]]
    if [[ ! -x /opt/asf/ArchiSteamFarm ]]; then
        (
            tmp_asf=$(mktemp -d)
            trap 'rm -rf -- "$tmp_asf"' EXIT
            curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 --max-time 180 \
                https://github.com/JustArchiNET/ArchiSteamFarm/releases/download/6.3.11.7/ASF-linux-arm64.zip -o "$tmp_asf/asf.zip"
            printf '%s  %s\n' ef5384a6afa434c008dce9ee11184578b5027879165449e8360d9b09f08448e9 "$tmp_asf/asf.zip" | sha256sum -c -
            install -d -m 755 /opt/asf
            unzip -qn "$tmp_asf/asf.zip" -d /opt/asf
            chmod 755 /opt/asf/ArchiSteamFarm
            chown -R --no-dereference "$asf_user:$(id -gn "$asf_user")" /opt/asf
        )
    fi
    if [[ ! -e /opt/asf/config/ASF.json ]]; then
        install -d -m 700 -o "$asf_user" -g "$(id -gn "$asf_user")" /opt/asf/config
        printf '{"IPC":true,"AutoUpdates":false}\n' > /opt/asf/config/ASF.json
        chown "$asf_user:$(id -gn "$asf_user")" /opt/asf/config/ASF.json
    fi
    if [[ ! -f /etc/systemd/system/asf.service ]]; then
        cat > /etc/systemd/system/asf.service <<EOF
[Unit]
Description=ArchiSteamFarm
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$asf_user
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
    if ! command -v tailscale >/dev/null 2>&1; then
        (
            work=$(mktemp -d)
            trap 'rm -rf -- "$work"' EXIT
            curl --proto '=https' --proto-redir '=https' -fsSL --retry 2 \
                https://pkgs.tailscale.com/stable/debian/bookworm.noarmor.gpg -o "$work/tailscale.gpg"
            install -m 644 "$work/tailscale.gpg" /usr/share/keyrings/tailscale-archive-keyring.gpg
            printf '%s\n' 'deb [signed-by=/usr/share/keyrings/tailscale-archive-keyring.gpg] https://pkgs.tailscale.com/stable/debian bookworm main' > /etc/apt/sources.list.d/tailscale.list
            apt-get update
            DEBIAN_FRONTEND=noninteractive apt-get install -y tailscale
        )
    fi
    systemctl enable --now tailscaled.service
}

install_service_hardening() {
    local asf_dropin=/etc/systemd/system/asf.service.d
    local adguard_dropin=/etc/systemd/system/AdGuardHome.service.d
    if selected asf && [[ -x /opt/asf/ArchiSteamFarm ]]; then
        [[ ! -L $asf_dropin && ! -L $asf_dropin/tx3-hardening.conf ]] || return 1
        install -d -m 755 "$asf_dropin"
        install -m 644 "$SCRIPT_DIR/asf/systemd/asf.service.d/tx3-hardening.conf" "$asf_dropin/"
    fi
    if selected adguard && [[ -x /opt/AdGuardHome/AdGuardHome ]]; then
        [[ ! -L $adguard_dropin && ! -L $adguard_dropin/tx3-hardening.conf ]] || return 1
        install -d -m 755 "$adguard_dropin"
        install -m 644 "$SCRIPT_DIR/extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf" "$adguard_dropin/"
    fi
    systemctl daemon-reload
}

sync_recovery_tools() {
    [[ -f "$SCRIPT_DIR/recovery/recover.sh" && ! -L /opt/tx3-recovery ]] || return 0
    install -d -m 755 /opt/tx3-recovery/{recovery,backup,docs,extensions/home-server,extensions/home-server/AdGuardHome.service.d,armbian/ssh}
    install -m 644 "$SCRIPT_DIR"/recovery/{recover.sh,inventory.sh,stage.py,apply.sh,restore-data.py,restore-adguard.sh,adguard-vendor.sh,install-adguard.sh,verified-release.sh,install-suite.sh} /opt/tx3-recovery/recovery/
    install -m 644 "$SCRIPT_DIR"/backup/{registry.json,rclone-recovery.py,aes-install.sh,aes_archive.py,aes-requirements.txt} /opt/tx3-recovery/backup/
    for bf in "$SCRIPT_DIR"/backup/password_lifecycle.py "$SCRIPT_DIR"/backup/recovery_envelope.py; do
        if [[ -f "$bf" ]]; then install -m 644 "$bf" /opt/tx3-recovery/backup/; fi
    done
    install -m 644 "$SCRIPT_DIR/docs/07-RECOVERY.md" /opt/tx3-recovery/docs/
    install -m 644 "$SCRIPT_DIR"/extensions/home-server/{firewall.sh,install-lan.sh,stop-lan.sh,notify.py,status.py,lan_tools.py,tx3-adguard-firewall.service,tx3-management-firewall.service} /opt/tx3-recovery/extensions/home-server/
    install -m 644 "$SCRIPT_DIR"/extensions/home-server/AdGuardHome.service.d/*.conf /opt/tx3-recovery/extensions/home-server/AdGuardHome.service.d/
    install -m 644 "$SCRIPT_DIR/armbian/ssh/00-tx3-no-x11.conf" /opt/tx3-recovery/armbian/ssh/
}

write_manifest() {
    local panel_ver="unknown"
    [[ -f "$SCRIPT_DIR/control-panel/VERSION" ]] && panel_ver=$(tr -d '\r\n' < "$SCRIPT_DIR/control-panel/VERSION")
    install -d -m 755 "$MANIFEST_DIR"
    python3 - "$MANIFEST_PATH" "$MODE" "$panel_ver" "$TARGET_USER" "$LAN_IP" "$COMPONENTS" "${1:-running}" "${2:-}" <<'PY'
import datetime, json, os, subprocess, sys, tempfile
from pathlib import Path
path, mode, ver, user, lan_ip, components, checkpoint, health = sys.argv[1:]
vendor = {
    "asf": ("GitHub JustArchiNET/ArchiSteamFarm", "6.3.11.7"),
    "adguard": ("GitHub AdguardTeam/AdGuardHome", "v1.0.1"),
    "tailscale": ("Tailscale APT repository", None),
    "vnstat": ("Debian APT repository", None),
}
order = ["panel", "asf", "monitor", "adguard", "tailscale", "vnstat", "backup", "optimization"]
requested = [c for c in components.split(",") if c]
existing_set = set()
existing_details = {}
manifest_file = Path(path)
if mode in ("install", "repair") and manifest_file.is_file() and not manifest_file.is_symlink():
    try:
        previous = json.loads(manifest_file.read_text(encoding="utf-8"))
        if isinstance(previous, dict):
            existing_set = {c for c in str(previous.get("components", "")).split(",") if c}
            if isinstance(previous.get("component_details"), dict):
                existing_details = previous["component_details"]
    except (OSError, ValueError, TypeError):
        pass
merged_list = [c for c in order if c in (existing_set | set(requested))]
merged_components = ",".join(merged_list)
states = dict(line.strip().split(maxsplit=1) for line in health.splitlines() if line.startswith("  "))
runtime = {}
for component in merged_list:
    if component not in requested:
        prior = existing_details.get(component)
        if isinstance(prior, dict):
            runtime[component] = prior
            continue
    source, version = vendor.get(component, ("TX3 unified suite", ver))
    if component in ("tailscale", "vnstat") and checkpoint == "complete":
        try:
            package = subprocess.run(["dpkg-query", "-W", "-f=${Version}", component],
                                     capture_output=True, text=True)
            version = package.stdout if package.returncode == 0 else None
        except (OSError, subprocess.SubprocessError):
            version = None
    if component == "asf" and Path("/opt/asf/ArchiSteamFarm").is_file():
        version = None  # Existing deployments may carry their own vendor build.
    if component == "adguard" and checkpoint == "complete":
        if Path("/opt/AdGuardHome/AdGuardHome").is_file():
            try:
                vendor_version = subprocess.run(["/opt/AdGuardHome/AdGuardHome", "--version"],
                                                capture_output=True, text=True)
                version = vendor_version.stdout.strip() if vendor_version.returncode == 0 else None
            except (OSError, subprocess.SubprocessError):
                version = None
        else:
            version = None
    runtime[component] = {"source": source, "version": version, "status": states.get(component, "Pending")}

data = {
    "schema": 2,
    "components": merged_components,
    "component_details": runtime,
    "checkpoint": checkpoint,
    "panel_version": ver,
    "last_mode": mode,
    "user": user,
    "lan_ip": lan_ip,
    "updated_at": datetime.datetime.now(datetime.timezone.utc).isoformat(),
}
with tempfile.NamedTemporaryFile(mode="w", dir=Path(path).parent, delete=False, encoding="utf-8") as f:
    json.dump(data, f, indent=2)
    f.write("\n")
os.replace(f.name, path)
PY
}

if (( ! SELECTION_EXPLICIT )) && [[ -r $MANIFEST_PATH ]] &&
    [[ $MODE == health-check || $MODE == repair || $RESUME == 1 && $MODE == install ]]; then
    COMPONENTS=$(python3 -c 'import json,sys
try:
    print(json.load(open(sys.argv[1])).get("components", sys.argv[2]))
except Exception:
    print(sys.argv[2])' "$MANIFEST_PATH" "$COMPONENTS")
fi
[[ $COMPONENTS =~ ^(panel|asf|monitor|adguard|tailscale|vnstat|backup|optimization)(,(panel|asf|monitor|adguard|tailscale|vnstat|backup|optimization))*$ ]] || {
    echo "Invalid component selection" >&2
    exit 2
}
if [[ $MODE == health-check ]] && (( ! DRY_RUN )); then
    [[ $EUID == 0 ]] || { echo "Run health-check with sudo to read protected runtime state" >&2; exit 1; }
    health_check
    exit
fi
[[ $EUID == 0 ]] || { echo "Run with sudo/root" >&2; exit 1; }
detect_user
detect_network
LAN_IF=$(ip -4 route get "${ROUTER_IP:-1.1.1.1}" 2>/dev/null | awk '{for(i=1;i<=NF;i++) if($i=="dev"){print $(i+1); exit}}' || true)
if [[ -z "$LAN_IF" ]] && command -v ip >/dev/null 2>&1; then
    LAN_IF=$(ip -o link show up 2>/dev/null | awk -F': ' '$2 != "lo" && $2 != "tailscale0" {sub(/@.*/, "", $2); print $2; exit}' || true)
fi


if (( DRY_RUN )); then
    if [[ $MODE == restore ]]; then
        args=("${RESTORE_ARGS[@]}" --dry-run)
        if [[ -n $RCLONE_CONF ]]; then args+=(--rclone-conf "$RCLONE_CONF"); fi
        if [[ -n $SNAPSHOT ]]; then args+=(--snapshot "$SNAPSHOT"); fi
        if [[ -n $SNAPSHOT_SHA256 ]]; then args+=(--sha256 "$SNAPSHOT_SHA256"); fi
        if [[ -n $PASSWORD_REGISTRY ]]; then args+=(--password-registry "$PASSWORD_REGISTRY"); fi
        exec bash "$SCRIPT_DIR/recovery/recover.sh" "${args[@]}"
    fi
    if [[ "$MODE" != uninstall ]]; then preflight_checks; fi
    echo "DRY RUN: mode=$MODE user=$TARGET_USER lan_ip=${LAN_IP:-none} router_ip=${ROUTER_IP:-none}"
    uname -mr
    lscpu | sed -n '/Model name/p'
    free -h
    df -hT /
    printf 'LAN interface: %s\n' "${LAN_IF:-unknown}"
    ls /sys/class/{net,bluetooth,ieee80211} /sys/devices/system/cpu/cpufreq 2>/dev/null || true
    ss -H -lntu
    echo "Dependencies (missing packages will be installed):"
    for pkg in python3 python3-venv curl unzip openssl rclone vnstat ca-certificates iproute2 iptables libicu72; do
        dpkg-query -W -f='${Status}' "$pkg" 2>/dev/null | grep -qx "install ok installed" && echo "  $pkg installed" || echo "  $pkg missing"
    done
    exit 0
fi

exec 8>"$LOCK_FILE"
flock -n 8 || { echo "Another TX3 installation/update is already running" >&2; exit 1; }

if [[ "$MODE" == update || "$MODE" == rollback ]]; then
    if [[ $MODE == rollback ]]; then exec python3 -B /opt/tx3-panel/update.py --rollback; fi
    [[ -n $SNAPSHOT ]] || {
        SNAPSHOT=$(cd /opt/tx3-panel && python3 -B -c 'from update import release; print(release()[0])')
    }
    exec python3 -B /opt/tx3-panel/update.py "$SNAPSHOT"
fi

if [[ "$MODE" == uninstall ]]; then
    (( CONFIRM )) || { echo "Use: $0 uninstall --confirm" >&2; exit 2; }
    if [[ -f /opt/tx3-panel/install.sh ]]; then
        bash /opt/tx3-panel/install.sh uninstall --confirm
    fi
    for unit in tx3-panel-helper.socket tx3-maintenance.timer tx3-asf-monitor.timer tx3-backup.timer tx3-backup-queue.timer; do
        if [[ -f /etc/systemd/system/$unit ]]; then systemctl disable --now "$unit"; fi
    done
    rm -f -- /etc/systemd/system/tx3-maintenance.{service,timer} \
        /etc/systemd/system/tx3-asf-monitor.{service,timer} \
        /etc/systemd/system/tx3-backup.{service,timer} \
        /etc/systemd/system/tx3-backup-queue.{service,timer}
    rm -f -- /opt/tx3-asf-monitor/{collector,asf,metrics}.py \
        /opt/tx3-backup/{backup.sh,registry.json,rclone-recovery.py,aes_archive.py,password_lifecycle.py,recovery_envelope.py}
    rm -f -- "$MANIFEST_PATH"
    systemctl daemon-reload
    echo "TX3 components uninstalled. SSH, Tailscale, AdGuard, ASF data and /var/backups/tx3 preserved."
    exit 0
fi

if [[ "$MODE" == restore ]]; then
    args=("${RESTORE_ARGS[@]}")
    if [[ -n "$RCLONE_CONF" ]]; then args+=(--rclone-conf "$RCLONE_CONF"); fi
    if [[ -n "$SNAPSHOT" ]]; then args+=(--snapshot "$SNAPSHOT"); fi
    if [[ -n "$SNAPSHOT_SHA256" ]]; then args+=(--sha256 "$SNAPSHOT_SHA256"); fi
    if [[ -n "$PASSWORD_REGISTRY" ]]; then args+=(--password-registry "$PASSWORD_REGISTRY"); fi
    exec bash "$SCRIPT_DIR/recovery/recover.sh" "${args[@]}"
fi

# Install and repair converge by rerunning each idempotent component installer.
preflight_checks
write_manifest dependencies
install_dependencies

if selected asf; then
    write_manifest asf
    install_asf_if_needed
fi
if selected tailscale; then
    write_manifest tailscale
    install_tailscale_if_needed
fi
if selected adguard; then
    write_manifest adguard
    bash "$SCRIPT_DIR/recovery/install-adguard.sh"
fi
if selected monitor; then
    write_manifest monitor
    if [[ ! -e /etc/tx3-asf-monitor/config.json ]]; then
        install -d -m 700 /etc/tx3-asf-monitor
        python3 - "$(hostname -s)" "$LAN_IF" > /etc/tx3-asf-monitor/config.json <<'PYCONFIG'
import json
import sys
print(json.dumps(dict(device=sys.argv[1], interface=sys.argv[2], url="", secret="", ipc_password="")))
PYCONFIG
    fi
    bash "$SCRIPT_DIR/monitor/install.sh"
fi
if selected backup; then
    write_manifest backup
    if [[ -n $RCLONE_CONF ]]; then
        install -d -m 700 /etc/tx3-backup
        if [[ ! -e /etc/tx3-backup/rclone.conf && ! -L /etc/tx3-backup/rclone.conf ]]; then
            install -m 600 "$RCLONE_CONF" /etc/tx3-backup/rclone.conf
        elif ! cmp -s "$RCLONE_CONF" /etc/tx3-backup/rclone.conf; then
            echo "Existing rclone configuration differs; use Control Panel to manage it" >&2
            exit 1
        fi
    fi
    if [[ -d /opt/tx3-backup ]]; then
        bash "$SCRIPT_DIR/backup/install.sh"
    else
        bash "$SCRIPT_DIR/backup/install.sh" --fresh --no-start
    fi
fi
if selected panel; then
    write_manifest panel
    bash "$SCRIPT_DIR/control-panel/install.sh" install
    if [[ $MODE == install && ( -n $SETUP_NAS || -n $SETUP_ROUTER ) ]]; then
        runuser -u tx3-panel -- /usr/bin/python3 -I -B /opt/tx3-panel/panel_modules.py \
            "$SETUP_NAS" "$SETUP_MAC" "$SETUP_PREFIX" "$SETUP_ROUTER"
    fi
    if [[ -n ${TX3_VERIFIED_RELEASE_KEY:-} ]]; then
        fingerprint=$(openssl pkey -pubin -in "$TX3_VERIFIED_RELEASE_KEY" -outform DER | sha256sum)
        [[ ${fingerprint%% *} == daf23a3e71c7b7d344b3980a35e09c015eb5548a940201e598bd9c3853dc98fb ]]
        install -m 644 "$TX3_VERIFIED_RELEASE_KEY" /etc/tx3-panel-release.pub
    fi
    if [[ -n "$LAN_IP" && ! -f /etc/tx3-panel-lan/config.json ]]; then
        python3 -B /opt/tx3-panel/configure.py lan "$LAN_IP"
    fi
fi
if selected optimization; then
    write_manifest optimization
    install -d -m 755 /usr/local/libexec/tx3-optimization
    install -m 755 "$SCRIPT_DIR"/optimization/{tx3-cpufreq.sh,tx3-journal-persistent.sh,tx3-journal-nocow.sh,tx3-radio.sh} /usr/local/libexec/tx3-optimization/
fi
if (( WITH_HOME_TOOLS )); then
    install -D -m 755 "$SCRIPT_DIR/extensions/home-server/lan_tools.py" /opt/tx3-home-server/lan_tools.py
fi
if selected panel || selected backup; then
    sync_recovery_tools
fi

install_service_hardening
if selected asf; then systemctl enable --now asf.service; fi
if selected monitor; then systemctl start tx3-asf-monitor.service || echo "Monitor initial run failed; see health-check output" >&2; fi
health_rc=0
health_output=$(health_check) || health_rc=$?
printf '%s\n' "$health_output"
write_manifest complete "$health_output"
if (( health_rc != 1 )); then log_cmd "succeeded" 0 "tx3-install.sh $MODE completed"; fi
exit "$health_rc"
