#!/bin/bash
# Called by the Panel updater after the release signature and version checks.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
cd -- "$(dirname -- "$0")/.."
case "${1:-}" in
    "") [[ $# == 0 ]];;
    --rollback) [[ $# == 1 ]];;
    *) exit 2;;
esac
restore=
if [[ ${1:-} == --rollback ]]; then
    app=/opt/tx3-panel
    [[ -f "$app/suite-rollback-id" && ! -L "$app/suite-rollback-id" ]]
    read -r id < "$app/suite-rollback-id"
    [[ $id =~ ^tx3-suite-install\.[[:alnum:]]{6}$ ]]
    restore="/var/backups/$id"
    [[ -d $restore && ! -L $restore && $(stat -c '%u:%a' "$restore") == 0:700 ]]
    [[ -f "$restore/units" && -f "$restore/snapshot-ready" ]]
    cmp -s "$app/rollback-version" "$restore$app/VERSION"
else
    python3 - <<'PYTHON'
from pathlib import Path
import re

def version(path):
    tag = Path(path).read_text().strip()
    match = re.fullmatch(r"panel-v(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})\.(0|[1-9][0-9]{0,5})", tag)
    if not match:
        raise SystemExit("Invalid version")
    return tuple(map(int, match.groups()))

if version("control-panel/VERSION") <= version("/opt/tx3-panel/VERSION"):
    raise SystemExit("Suite must be newer than the installed version")
PYTHON
    if [[ -f control-panel/system_auth.py ]]; then /usr/bin/python3 -I -B control-panel/system_auth.py; fi
fi
exec 9>/run/lock/tx3-suite-install.lock
flock -n 9
jobs=$(systemctl list-units 'tx3-panel-helper@*.service' --state=activating,active,deactivating --no-legend --no-pager)
[[ -z $jobs ]] || { echo "Wait for the running Control Panel job" >&2; exit 1; }

asf_dropin=/etc/systemd/system/asf.service.d
adguard_dropin=/etc/systemd/system/AdGuardHome.service.d
home=/opt/tx3-home-server
fw=/usr/local/sbin
panel_units=(tx3-panel.service tx3-panel-helper.socket tx3-maintenance.timer)
panel_paths=(
    /opt/tx3-panel
    /etc/systemd/system/tx3-panel.service
    /etc/systemd/system/tx3-panel-helper.socket /etc/systemd/system/tx3-panel-helper@.service
    /etc/systemd/system/tx3-maintenance.{service,timer}
)
network_paths=(
    "$home"/{notify.py,status.py,lan_tools.py}
    /etc/systemd/system/tx3-home-status.{service,timer}
    "$fw"/{tx3-adguard-firewall,tx3-network-firewall}
    /etc/systemd/system/tx3-{adguard,management}-firewall.service
    "$adguard_dropin/firewall.conf"
    "$asf_dropin/tx3-hardening.conf" "$adguard_dropin/tx3-hardening.conf"
)
monitor_paths=(
    /opt/tx3-asf-monitor/{collector.py,asf.py,metrics.py}
    /etc/systemd/system/tx3-asf-monitor.{service,timer}
)
backup_paths=(
    /opt/tx3-backup/{backup.sh,registry.json,rclone-recovery.py,aes_archive.py,password_lifecycle.py,recovery_envelope.py}
    /etc/systemd/system/tx3-backup.{service,timer}
    /etc/systemd/system/tx3-backup-queue.{service,timer}
)
optimization_paths=(/usr/local/libexec/tx3-optimization)
recovery_paths=(/opt/tx3-recovery)

old=$(mktemp -d /var/backups/tx3-suite-install.XXXXXX)
if [[ -n $restore ]]; then
    # Snapshot metadata is root-owned. Validate groups again before any writes.
    [[ -f "$restore/groups" && ! -L "$restore/groups" ]]
    mapfile -t groups < "$restore/groups"
else
    python3 - "$old" <<'PYTHON'
import hashlib
import json
from pathlib import Path
import sys

snapshot = Path(sys.argv[1])
previous_file = Path("/opt/tx3-panel/suite-components.json")
components = {
    "panel": ["control-panel/*.py", "control-panel/install.sh", "control-panel/static/**", "control-panel/systemd/**"],
    "monitor": ["monitor/*.py", "monitor/*.sh", "monitor/config.example.json", "monitor/systemd/**",
                "control-panel/adguard.py"],
    "backup": ["backup/*.sh", "backup/*.py", "backup/registry.json", "backup/aes-requirements.txt",
               "backup/systemd/**"],
    "recovery": ["recovery/*.py", "recovery/*.sh", "backup/*.py", "backup/aes-install.sh",
                 "backup/aes-requirements.txt", "backup/registry.json", "docs/07-RECOVERY.md",
                 "extensions/home-server/*.py", "extensions/home-server/*.sh",
                 "extensions/home-server/*.service", "extensions/home-server/AdGuardHome.service.d/**",
                 "armbian/ssh/**"],
    "network": ["extensions/home-server/*.py", "extensions/home-server/*.sh",
                "extensions/home-server/*.service", "extensions/home-server/*.timer",
                "extensions/home-server/AdGuardHome.service.d/**", "asf/systemd/**", "armbian/ssh/**"],
    "optimization": ["optimization/*.sh"],
}
root = Path.cwd()
digests = {}
for group, patterns in components.items():
    paths = set()
    for pattern in patterns:
        # A recursive directory pattern needs the trailing wildcard for files.
        pattern = pattern + "/*" if pattern.endswith("/**") else pattern
        paths.update(path for path in root.glob(pattern) if path.is_file())
    entries = [(path.relative_to(root).as_posix(), hashlib.sha256(path.read_bytes()).hexdigest())
               for path in sorted(paths)]
    digests[group] = hashlib.sha256(json.dumps(entries).encode()).hexdigest()

previous = {}
try:
    if not previous_file.is_symlink():
        data = json.loads(previous_file.read_text())
        if data["schema"] == 1 and data["version"] == (previous_file.parent / "VERSION").read_text().strip():
            previous = data["components"]
except (OSError, ValueError, KeyError, TypeError):
    pass
if not isinstance(previous, dict):
    previous = {}
required_runtime = {
    "monitor": "/opt/tx3-asf-monitor/collector.py",
    "backup": "/opt/tx3-backup/aes_archive.py",
    "recovery": "/opt/tx3-recovery/recovery/install-suite.sh",
}
for group, path in required_runtime.items():
    if not Path(path).is_file():
        previous.pop(group, None)
(snapshot / "groups").write_text("".join(name + "\n" for name in digests if previous.get(name) != digests[name]))
(snapshot / "next-components.json").write_text(json.dumps({
    "schema": 1, "version": Path("control-panel/VERSION").read_text().strip(), "components": digests,
}) + "\n")
PYTHON
    mapfile -t groups < "$old/groups"
fi
declare -A changed=()
paths=("${panel_paths[@]}")
timers=()
services=()
for group in "${groups[@]}"; do
    [[ ! ${changed[$group]+present} ]] || exit 1
    changed[$group]=1
    case "$group" in
        panel) ;;
        backup)
            paths+=("${backup_paths[@]}")
            timers+=(tx3-backup.timer tx3-backup-queue.timer)
            services+=(tx3-backup.service tx3-backup-queue.service)
            ;;
        monitor)
            paths+=("${monitor_paths[@]}")
            timers+=(tx3-asf-monitor.timer)
            services+=(tx3-asf-monitor.service)
            ;;
        recovery) paths+=("${recovery_paths[@]}");;
        network) paths+=("${network_paths[@]}");;
        optimization) paths+=("${optimization_paths[@]}");;
        *) exit 1;;
    esac
done
if [[ -n $restore ]]; then cp -- "$restore/groups" "$old/groups"; fi
units=("${timers[@]}" "${panel_units[@]}")
[[ -f /etc/tx3-asf-monitor/config.json && -d /opt/tx3-asf-monitor ]]
for path in "${paths[@]}"; do
    [[ ! -L $path ]] || { echo "Managed path is a symlink: $path" >&2; exit 1; }
done
[[ ! -L /opt/tx3-asf-monitor && ! -L /opt/tx3-backup ]]
[[ ! -L $asf_dropin && ! -L $adguard_dropin && ! -L $home ]]
declare -A active enabled
for unit in "${units[@]}"; do
    active[$unit]=$(systemctl show -p ActiveState --value "$unit" 2>/dev/null || true)
    enabled[$unit]=$(systemctl is-enabled "$unit" 2>/dev/null || true)
    [[ ${active[$unit]} =~ ^(active|inactive|failed)?$ &&
       ${enabled[$unit]} =~ ^(enabled|disabled|static|not-found)?$ ]] ||
        { echo "Unsupported unit state: $unit" >&2; exit 1; }
    printf '%s %s %s\n' "$unit" "${active[$unit]:-inactive}" "${enabled[$unit]:-not-found}" >> "$old/units"
done
for path in "${paths[@]}"; do
    if [[ -e $path ]]; then
        mkdir -p -- "$old${path%/*}"
        cp -a -- "$path" "$old$path"
        [[ -e $old$path ]] || { echo "Snapshot failed for $path" >&2; exit 1; }
    fi
done
[[ -s "$old/units" ]] || { echo "Snapshot units missing" >&2; exit 1; }

apply_snapshot() {
    local source=$1 unit state mode path failed=0
    for unit in "${units[@]}"; do
        if systemctl is-active --quiet "$unit"; then systemctl stop "$unit" || failed=1; fi
    done
    for unit in "${services[@]}"; do
        if systemctl is-active --quiet "$unit"; then systemctl stop "$unit" || failed=1; fi
    done
    while read -r unit state mode; do
        [[ " ${units[*]} " == *" $unit "* ]] || return 1
        if [[ $mode == not-found && $(systemctl is-enabled "$unit" 2>/dev/null || true) == enabled ]]; then
            systemctl disable "$unit" || failed=1
        fi
    done < "$source/units"
    (( ! failed )) || return 1
    for path in "${paths[@]}"; do
        rm -rf -- "$path" || failed=1
        if [[ -e $source$path ]]; then cp -a -- "$source$path" "$path" || failed=1; fi
    done
    (( ! failed )) || return 1
    systemctl daemon-reload || return
    while read -r unit state mode; do
        [[ " ${units[*]} " == *" $unit "* ]] || return 1
        case "$mode" in
            enabled) systemctl enable "$unit" || failed=1 ;;
            disabled) systemctl disable "$unit" || failed=1 ;;
            static|not-found) ;;
            *) return 1 ;;
        esac
        if [[ $state == active ]]; then systemctl start "$unit" || failed=1; fi
    done < "$source/units"
    (( ! failed ))
}

rollback_armed=0
rollback() {
    local result=$?
    trap - EXIT
    trap '' INT TERM
    if (( result && rollback_armed )); then
        if apply_snapshot "$old"; then
            echo "Previous suite files restored: $old" >&2
        else
            echo "Suite rollback incomplete. Saved files: $old" >&2
        fi
    fi
    exit "$result"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ -n $restore ]]; then
    rollback_armed=1
    apply_snapshot "$restore"
    if [[ ${active[tx3-panel.service]} == active ]]; then
        curl --noproxy '*' -fsS --retry 5 --retry-connrefused --max-time 5 http://127.0.0.1:8780/admin.js -o /dev/null
    fi
    rollback_armed=0
    printf 'Previous TX3 suite restored. Saved replaced files: %s\n' "$old"
    exit 0
fi

# Ensure required host runtime packages and legacy 1.4.x backup config are ready.
if ! python3 -c 'import ensurepip' >/dev/null 2>&1 && command -v apt-get >/dev/null 2>&1; then
    py_ver=$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")' 2>/dev/null || true)
    DEBIAN_FRONTEND=noninteractive apt-get update -qq
    DEBIAN_FRONTEND=noninteractive apt-get install -y -qq "python${py_ver}-venv" python3-venv
fi
if [[ ! -e /etc/tx3-backup/rclone.conf ]]; then
    for candidate in /root/.config/rclone/rclone.conf /home/*/.config/rclone/rclone.conf; do
        if [[ -f $candidate && ! -L $candidate ]]; then
            install -d -m 700 /etc/tx3-backup
            install -m 600 "$candidate" /etc/tx3-backup/rclone.conf
            break
        fi
    done
fi

# Back up the affected files before replacing any component.
rollback_armed=1
if [[ ${changed[backup]+present} ]]; then
    if [[ -f /opt/tx3-backup/backup.sh ]]; then
        bash backup/install.sh --no-start
    else
        bash backup/install.sh --fresh --no-start
    fi
fi
if [[ ${changed[monitor]+present} ]]; then
    systemctl stop tx3-asf-monitor.timer tx3-asf-monitor.service
    bash monitor/install.sh --no-start
fi
if [[ ${changed[recovery]+present} ]]; then
    install -d -m 755 /opt/tx3-recovery/{recovery,backup,docs,extensions/home-server,armbian/ssh}
    install -m 644 recovery/{recover.sh,inventory.sh,stage.py,apply.sh,restore-data.py,restore-adguard.sh,install-suite.sh} /opt/tx3-recovery/recovery/
    if [[ -f recovery/cleanup-cockpit-pcp.sh ]]; then
        install -m 755 recovery/cleanup-cockpit-pcp.sh /opt/tx3-recovery/recovery/
    fi
    install -m 644 backup/{registry.json,rclone-recovery.py,aes-install.sh,aes_archive.py,aes-requirements.txt} /opt/tx3-recovery/backup/
    for bf in backup/password_lifecycle.py backup/recovery_envelope.py; do
        if [[ -f "$bf" ]]; then install -m 644 "$bf" /opt/tx3-recovery/backup/; fi
    done
    install -m 644 docs/07-RECOVERY.md /opt/tx3-recovery/docs/
    install -m 644 extensions/home-server/{firewall.sh,install-lan.sh,stop-lan.sh,notify.py,status.py,lan_tools.py,tx3-adguard-firewall.service,tx3-management-firewall.service} /opt/tx3-recovery/extensions/home-server/
    install -d -m 755 /opt/tx3-recovery/extensions/home-server/AdGuardHome.service.d
    install -m 644 extensions/home-server/AdGuardHome.service.d/*.conf /opt/tx3-recovery/extensions/home-server/AdGuardHome.service.d/
    install -m 644 armbian/ssh/00-tx3-no-x11.conf /opt/tx3-recovery/armbian/ssh/
    bash /opt/tx3-recovery/recovery/recover.sh --help >/dev/null
fi

if [[ ${changed[network]+present} ]]; then
    for file in notify.py status.py lan_tools.py; do
        if [[ -f "$home/$file" ]]; then install -m 644 "extensions/home-server/$file" "$home/"; fi
    done
    for unit in tx3-home-status.{service,timer}; do
        if [[ -f "/etc/systemd/system/$unit" ]]; then install -m 644 "extensions/home-server/$unit" /etc/systemd/system/; fi
    done
    # Only replace compatible firewall installations. The staged policy remains
    # available for explicit activation when a legacy site has no policy config.
    if [[ -x "$fw/tx3-adguard-firewall" && -f /etc/tx3-adguard-firewall.conf ]]; then
        install -m 755 extensions/home-server/firewall.sh "$fw/tx3-adguard-firewall"
        install -m 644 extensions/home-server/tx3-adguard-firewall.service /etc/systemd/system/
        install -d -m 755 "$adguard_dropin"
        install -m 644 extensions/home-server/AdGuardHome.service.d/firewall.conf "$adguard_dropin/"
    fi
    if [[ -x "$fw/tx3-network-firewall" && -f /etc/tx3-management-firewall.conf ]]; then
        install -m 755 extensions/home-server/firewall.sh "$fw/tx3-network-firewall"
        install -m 644 extensions/home-server/tx3-management-firewall.service /etc/systemd/system/
    fi
    if [[ -x /opt/asf/ArchiSteamFarm ]]; then
        install -d -m 755 "$asf_dropin"
        install -m 644 asf/systemd/asf.service.d/tx3-hardening.conf "$asf_dropin/"
    fi
    if [[ -x /opt/AdGuardHome/AdGuardHome ]]; then
        install -d -m 755 "$adguard_dropin"
        install -m 644 extensions/home-server/AdGuardHome.service.d/tx3-hardening.conf "$adguard_dropin/"
    fi
    systemctl daemon-reload
fi

if [[ ${changed[optimization]+present} && -d optimization ]]; then
    install -d -m 755 /usr/local/libexec/tx3-optimization
    install -m 755 optimization/{tx3-cpufreq.sh,tx3-journal-persistent.sh,tx3-journal-nocow.sh,tx3-radio.sh} /usr/local/libexec/tx3-optimization/
fi

for unit in "${timers[@]}"; do
    if [[ ${active[$unit]} == active ]]; then
        systemctl start "$unit"
        systemctl is-active --quiet "$unit"
    fi
done
# Publish the suite rollback pointer as part of the Panel's staged tree.
touch "$old/snapshot-ready"
if [[ ${changed[panel]+present} ]]; then
    TX3_SUITE_SNAPSHOT="$old" bash control-panel/install.sh
else
    # Only version metadata changes when the Panel runtime is identical.
    install -m 644 "$old/opt/tx3-panel/VERSION" /opt/tx3-panel/rollback-version
    rm -f -- /opt/tx3-panel/rollback-id
    printf '%s\n' "${old##*/}" > /opt/tx3-panel/suite-rollback-id
    install -m 644 "$old/next-components.json" /opt/tx3-panel/suite-components.json
    install -m 644 control-panel/VERSION /opt/tx3-panel/VERSION
fi
rollback_armed=0
printf 'TX3 Suite installed. Saved files: %s\n' "$old"
