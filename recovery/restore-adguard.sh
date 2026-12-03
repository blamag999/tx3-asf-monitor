#!/bin/bash
# Restore AdGuard Home from a verified snapshot staging directory.
set -Eeuo pipefail
umask 077

version=v1.0.1
archive_sha=65f64d207757b6335a79cae2c4de5576c61d42baefd09486dab4df8102ffd34e
archive_url=https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.1/AdGuardHome_linux_arm64.tar.gz
root=${TX3_RECOVERY_ROOT:-/}
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
stage=${1:-}
trusted=${2:-$script_dir/../extensions/home-server}
[[ ${3:-} == "" || ${3:-} == --preflight ]] || exit 2
[[ -n $stage && -d $stage && ! -L $stage ]] || { echo "Usage: $0 VERIFIED_STAGE [TRUSTED_HOME_SERVER_SOURCE] [--preflight]" >&2; exit 2; }
stage=$(realpath -- "$stage")
[[ -f $stage/.tx3/manifest.json && -f $stage/.tx3/registry.json ]] || {
    echo "Staging metadata is missing; run recovery/stage.py first" >&2; exit 1;
}
[[ $EUID == 0 ]] || { echo "AdGuard recovery requires root" >&2; exit 1; }
if [[ $root == / ]]; then
    [[ $(uname -m) == aarch64 ]] || { echo "AdGuard recovery requires ARM64" >&2; exit 1; }
    [[ -r /etc/armbian-release ]] || { echo "AdGuard recovery requires Armbian" >&2; exit 1; }
fi
for tool in curl python3 sha256sum systemctl install tar; do
    command -v "$tool" >/dev/null || { echo "Missing dependency: $tool" >&2; exit 1; }
done

src_yaml=$stage/opt/AdGuardHome/AdGuardHome.yaml
src_filters=$stage/opt/AdGuardHome/data/filters
[[ -f $src_yaml && ! -L $src_yaml ]] || { echo "Snapshot has no AdGuardHome.yaml" >&2; exit 1; }
[[ -d $src_filters && ! -L $src_filters ]] || { echo "Snapshot has no AdGuard filter directory" >&2; exit 1; }
trusted_paths=(firewall.sh tx3-adguard-firewall.service AdGuardHome.service.d/firewall.conf)
if [[ -e "$trusted/AdGuardHome.service.d/hardening.conf" || -L "$trusted/AdGuardHome.service.d/hardening.conf" ]]; then
    trusted_paths+=(AdGuardHome.service.d/hardening.conf)
fi
for path in "${trusted_paths[@]}"; do
    [[ -f "$trusted/$path" && ! -L "$trusted/$path" ]] || {
        echo "A verified bootstrap with the firewall program and units is required" >&2; exit 1;
    }
    if [[ "$root" == / ]]; then
        [[ -O "$trusted/$path" ]] || { echo "Trusted firewall source must be root-owned" >&2; exit 1; }
        python3 - "$trusted/$path" <<'SOURCE'
from pathlib import Path
import sys

for path in (Path(sys.argv[1]).resolve(), *Path(sys.argv[1]).resolve().parents):
    info = path.stat()
    if info.st_uid != 0 or info.st_mode & 0o022:
        sys.exit("Trusted firewall source must be protected from unprivileged changes")
SOURCE
    fi
done
firewall_config="$root/etc/tx3-adguard-firewall.conf"
[[ -f "$firewall_config" && ! -L "$firewall_config" && -O "$firewall_config" &&
    $(stat -c '%a' "$firewall_config") == 600 ]] || {
    echo "Provision the root-only LAN interface and router configuration before restoring DNS" >&2; exit 1;
}
python3 - "$firewall_config" <<'NETWORK'
import ipaddress
from pathlib import Path
import re
import sys

try:
    config = dict(line.split("=", 1) for line in Path(sys.argv[1]).read_text().splitlines() if line.strip())
    assert set(config) == {"TX3_LAN_IF", "TX3_ROUTER_IPV4"}
    assert re.fullmatch(r"[A-Za-z0-9_.-]{1,15}", config["TX3_LAN_IF"])
    router = ipaddress.IPv4Address(config["TX3_ROUTER_IPV4"])
    assert not (router.is_unspecified or router.is_loopback or router.is_multicast)
except (AssertionError, OSError, ValueError):
    sys.exit("Invalid DNS firewall configuration")
NETWORK

work=$(mktemp -d)
saved=$(mktemp -d)
trap 'rm -rf -- "$work" "$saved"' EXIT
archive=${TX3_ADGUARD_VENDOR_CACHE:-$work/adguard.tar.gz}
if [[ ! -f "$archive" ]]; then
    curl --proto '=https' --proto-redir '=https' -fLsS --retry 2 --connect-timeout 10 --max-time 180 \
    -o "$work/vendor.tar.gz" "$archive_url"
    mv -T "$work/vendor.tar.gz" "$archive"
fi
printf '%s  %s\n' "$archive_sha" "$archive" | sha256sum -c --status || {
    echo "AdGuard Home archive checksum mismatch" >&2; exit 1;
}
python3 - "$archive" "$work/unpack" <<'PY'
import pathlib
import sys
import tarfile

archive, destination = sys.argv[1:]
with tarfile.open(archive, "r:gz") as source:
    for item in source.getmembers():
        path = pathlib.PurePosixPath(item.name)
        if path.is_absolute() or ".." in path.parts or item.issym() or item.islnk() or not (item.isdir() or item.isfile()):
            raise SystemExit(f"Unsafe AdGuard release member: {item.name}")
    source.extractall(destination, filter="data")
PY
binary=$(find "$work/unpack" -type f -name AdGuardHome -print -quit)
[[ -n $binary ]] || { echo "AdGuard release has no binary" >&2; exit 1; }

install -m 700 "$binary" "$work/AdGuardHome"
if [[ "$root" == / ]]; then
    # Parse a disposable copy of the data with the pinned vendor binary.
    install -m 600 "$src_yaml" "$work/AdGuardHome.yaml"
    "$work/AdGuardHome" --check-config -c "$work/AdGuardHome.yaml" -w "$work" >/dev/null 2>&1 ||
        { echo "AdGuard snapshot configuration failed validation" >&2; exit 1; }
fi
[[ ${3:-} != --preflight ]] || exit 0

managed=(
    opt/AdGuardHome/AdGuardHome opt/AdGuardHome/AdGuardHome.yaml opt/AdGuardHome/data/filters
    etc/systemd/system/AdGuardHome.service etc/systemd/system/AdGuardHome.service.d
    etc/systemd/system/tx3-adguard-firewall.service etc/systemd/system/tx3-adguard-firewall.service.d
    usr/local/sbin/tx3-adguard-firewall
)
for path in "${managed[@]}"; do
    [[ ! -L $root/$path ]] || { echo "Refusing symlink restore target: /$path" >&2; exit 1; }
    if [[ -e $root/$path ]]; then cp -a --parents -- "$root/$path" "$saved"; fi
done
adguard_active=$(systemctl is-active AdGuardHome.service 2>/dev/null || true)
firewall_active=$(systemctl is-active tx3-adguard-firewall.service 2>/dev/null || true)
rollback_armed=1
rollback() {
    rc=$?
    trap - EXIT
    if (( rc && rollback_armed )); then
        systemctl stop AdGuardHome.service tx3-adguard-firewall.service >/dev/null 2>&1 || true
        for path in "${managed[@]}"; do rm -rf -- "$root/$path"; done
        if [[ -d $saved/$root ]]; then cp -a "$saved/$root/." "$root/"; fi
        systemctl daemon-reload >/dev/null 2>&1 || true
        [[ $firewall_active != active ]] || systemctl start tx3-adguard-firewall.service >/dev/null 2>&1 || true
        [[ $adguard_active != active ]] || systemctl start AdGuardHome.service >/dev/null 2>&1 || true
        echo "AdGuard recovery failed; previous files restored" >&2
    fi
    rm -rf -- "$work" "$saved"
    exit "$rc"
}
trap rollback EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

systemctl stop AdGuardHome.service
systemctl stop tx3-adguard-firewall.service
install -d -o root -g root -m 700 "$root/opt/AdGuardHome" "$root/opt/AdGuardHome/data" "$root/opt/AdGuardHome/data/filters"
install -o root -g root -m 755 "$binary" "$root/opt/AdGuardHome/AdGuardHome"
install -o root -g root -m 600 "$src_yaml" "$root/opt/AdGuardHome/AdGuardHome.yaml"
rm -rf -- "$root/opt/AdGuardHome/data/filters"
cp -a -- "$src_filters" "$root/opt/AdGuardHome/data/filters"
chown -R root:root "$root/opt/AdGuardHome/data/filters"
find "$root/opt/AdGuardHome/data/filters" -type d -exec chmod 700 {} +
find "$root/opt/AdGuardHome/data/filters" -type f -exec chmod 600 {} +
install -D -o root -g root -m 755 "$trusted/firewall.sh" "$root/usr/local/sbin/tx3-adguard-firewall"
install -D -o root -g root -m 644 "$trusted/tx3-adguard-firewall.service" "$root/etc/systemd/system/tx3-adguard-firewall.service"
install -d -o root -g root -m 755 "$root/etc/systemd/system"
cat > "$work/AdGuardHome.service" <<'UNIT'
[Unit]
Description=AdGuard Home
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/AdGuardHome
ExecStart=/opt/AdGuardHome/AdGuardHome -s run
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
install -o root -g root -m 644 "$work/AdGuardHome.service" "$root/etc/systemd/system/AdGuardHome.service"
for unit in AdGuardHome.service tx3-adguard-firewall.service; do
    # The saved drops are retained for rollback, never activated from an archive.
    rm -rf -- "$root/etc/systemd/system/$unit.d"
done
install -D -o root -g root -m 644 "$trusted/AdGuardHome.service.d/firewall.conf"     "$root/etc/systemd/system/AdGuardHome.service.d/firewall.conf"
if [[ -f "$trusted/AdGuardHome.service.d/hardening.conf" ]]; then
    install -o root -g root -m 644 "$trusted/AdGuardHome.service.d/hardening.conf"         "$root/etc/systemd/system/AdGuardHome.service.d/hardening.conf"
fi
if [[ $root == / ]]; then
    "$root/opt/AdGuardHome/AdGuardHome" --version | grep -Fq "$version"
    systemd-analyze verify /etc/systemd/system/tx3-adguard-firewall.service /etc/systemd/system/AdGuardHome.service
fi
systemctl daemon-reload
# Firewall must be established before DNS binds to the LAN address.
systemctl start tx3-adguard-firewall.service
systemctl is-active --quiet tx3-adguard-firewall.service
systemctl start AdGuardHome.service
systemctl is-active --quiet AdGuardHome.service
rollback_armed=0
printf 'AdGuard Home %s restored; firewall started before DNS.\n' "$version"
