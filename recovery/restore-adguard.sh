#!/bin/bash
# Restore AdGuard Home from a verified snapshot staging directory.
set -Eeuo pipefail
umask 077

version=v1.0.1
archive_sha=65f64d207757b6335a79cae2c4de5576c61d42baefd09486dab4df8102ffd34e
archive_url=https://github.com/AdguardTeam/AdGuardHome/releases/download/v1.0.1/AdGuardHome_linux_arm64.tar.gz
root=${TX3_RECOVERY_ROOT:-/}
stage=${1:-}
[[ -n $stage && -d $stage && ! -L $stage ]] || { echo "Usage: $0 VERIFIED_STAGE" >&2; exit 2; }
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
for name in AdGuardHome.service tx3-adguard-firewall.service; do
    [[ -f $stage/etc/systemd/system/$name && ! -L $stage/etc/systemd/system/$name ]] || {
        echo "Snapshot has no $name" >&2; exit 1;
    }
done
[[ -f $stage/usr/local/sbin/tx3-adguard-firewall && ! -L $stage/usr/local/sbin/tx3-adguard-firewall ]] || {
    echo "Snapshot has no AdGuard firewall program" >&2; exit 1;
}

work=$(mktemp -d)
saved=$(mktemp -d)
trap 'rm -rf -- "$work" "$saved"' EXIT
archive=$work/adguard.tar.gz
curl --proto '=https' --proto-redir '=https' -fLsS --retry 2 --connect-timeout 10 --max-time 180 \
    -o "$archive" "$archive_url"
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
install -D -o root -g root -m 755 "$stage/usr/local/sbin/tx3-adguard-firewall" "$root/usr/local/sbin/tx3-adguard-firewall"
for unit in AdGuardHome.service tx3-adguard-firewall.service; do
    install -D -o root -g root -m 644 "$stage/etc/systemd/system/$unit" "$root/etc/systemd/system/$unit"
    source_dropin=$stage/etc/systemd/system/$unit.d
    if [[ -d $source_dropin ]]; then
        rm -rf -- "$root/etc/systemd/system/$unit.d"
        install -d -o root -g root -m 755 "$root/etc/systemd/system/$unit.d"
        find "$source_dropin" -maxdepth 1 -type f -name '*.conf' -exec install -o root -g root -m 644 {} "$root/etc/systemd/system/$unit.d/" \;
    fi
done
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
