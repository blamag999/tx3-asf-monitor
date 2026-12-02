#!/bin/bash
# Restore to a freshly booted TX3. recover.sh holds the recovery lock.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
stage=$1
state=$2
conf=$3
baseline_file=$4
suite_tag=panel-v1.2.2
fingerprint=daf23a3e71c7b7d344b3980a35e09c015eb5548a940201e598bd9c3853dc98fb
asf_hash=ef5384a6afa434c008dce9ee11184578b5027879165449e8360d9b09f08448e9
script_dir=$(cd -- "$(dirname -- "$0")" && pwd)
sources="$state/sources"
mkdir -p "$sources"

get() {
    local dest=$1 url=$2
    curl --proto '=https' --proto-redir '=https' -fLsS --retry 2         --connect-timeout 10 --max-time 180 -o "$dest.partial" "$url"
    mv -T -- "$dest.partial" "$dest"
}
release="https://github.com/blamag999/tx3-asf-monitor/releases/download/$suite_tag"
suite="tx3-control-$suite_tag.tar.gz"
get "$sources/release.pub" "$release/tx3-release.pub"
actual=$(openssl pkey -pubin -in "$sources/release.pub" -outform DER | sha256sum)
[[ ${actual%% *} == "$fingerprint" ]] || { echo "Unexpected release signing key" >&2; exit 1; }
get "$sources/$suite" "$release/$suite"
get "$sources/$suite.sig" "$release/$suite.sig"
openssl dgst -sha256 -verify "$sources/release.pub" -signature "$sources/$suite.sig" "$sources/$suite"
get "$sources/asf.zip" https://github.com/JustArchiNET/ArchiSteamFarm/releases/download/6.3.11.7/ASF-linux-arm64.zip
printf '%s  %s\n' "$asf_hash" "$sources/asf.zip" | sha256sum -c -

bundle=$(mktemp -d "$sources/bundle.XXXXXX")
trap 'rm -rf -- "$bundle"' EXIT
python3 - "$bundle" "$sources/$suite" <<'PY'
import sys
import tarfile

with tarfile.open(sys.argv[2], "r:gz") as archive:
    archive.extractall(sys.argv[1], filter="data")
PY
[[ $(cat "$bundle/control-panel/VERSION") == "$suite_tag" ]]
bundle_suite="$bundle/control-panel/suite"
[[ $(cat "$bundle_suite/control-panel/VERSION") == "$suite_tag" ]]
asf_user=$(sed -nE 's/^User=([a-z_][a-z0-9_-]*)$/\1/p' "$stage/etc/systemd/system/asf.service")
[[ $asf_user != root && $asf_user =~ ^[a-z_][a-z0-9_-]*$ ]]
id "$asf_user" >/dev/null || useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$asf_user"
asf_group=$(sed -nE 's/^Group=([a-z_][a-z0-9_-]*)$/\1/p' "$stage/etc/systemd/system/asf.service")
asf_group=${asf_group:-$(id -gn "$asf_user")}
getent group "$asf_group" >/dev/null || groupadd --system "$asf_group"
for unit in tx3-backup.timer tx3-backup-queue.timer tx3-backup.service tx3-backup-queue.service asf.service tx3-asf-monitor.timer tx3-asf-monitor.service tx3-panel.service tx3-panel-helper.socket; do
    if systemctl is-active --quiet "$unit"; then systemctl stop "$unit"; fi
done
install -d -m 755 /opt/asf /opt/tx3-asf-monitor
unzip -oq "$sources/asf.zip" -d /opt/asf
chmod 755 /opt/asf/ArchiSteamFarm
# The verified snapshot retains exact Monitor code for installations without
# a recorded source commit. Run the shipped installer before copying that code.
bash "$bundle_suite/monitor/install.sh" --no-start
bash "$bundle_suite/control-panel/install.sh" --no-start
install -d -m 700 /var/backups/tx3 /etc/tx3-backup
install -m 600 "$baseline_file" "/var/backups/tx3/${baseline_file##*/}"
if [[ ! "$conf" -ef /etc/tx3-backup/rclone.conf ]]; then
    install -m 600 "$conf" /etc/tx3-backup/rclone.conf
fi
if [[ ! -f /opt/tx3-backup/backup.sh ]]; then
    backup_source="$bundle_suite/backup"
    if [[ -f "$script_dir/../backup/install.sh" ]]; then
        backup_source="$script_dir/../backup"
    fi
    bash "$backup_source/install.sh" --fresh --no-start
fi
python3 "$script_dir/restore-data.py" "$stage" "$asf_user" "$asf_group"
install -d -m 755 /opt/tx3-recovery/{backup,recovery}
if [[ "$script_dir" != /opt/tx3-recovery/recovery ]]; then
    install -m 644 "$script_dir"/{recover.sh,apply.sh,stage.py,restore-data.py,inventory.sh} /opt/tx3-recovery/recovery/
    install -m 644 "$script_dir/../backup/registry.json" /opt/tx3-recovery/backup/
fi
if [[ -f "$script_dir/../backup/rclone-recovery.py" ]]; then
    if [[ "$script_dir" != /opt/tx3-recovery/recovery ]]; then
        install -m 644 "$script_dir/../backup/rclone-recovery.py" /opt/tx3-recovery/backup/
    fi
    install -m 644 "$script_dir/../backup/rclone-recovery.py" /opt/tx3-backup/
fi
install -m 644 "$sources/release.pub" /etc/tx3-panel-release.pub
for unit in tx3-backup.service tx3-backup-queue.service; do
    dropin="/etc/systemd/system/$unit.d"
    install -d -m 755 "$dropin"
    printf '[Service]\nEnvironment=TX3_RCLONE_CONF=/etc/tx3-backup/rclone.conf\n' > "$dropin/99-recovery-rclone.conf"
    chmod 644 "$dropin/99-recovery-rclone.conf"
done
TX3_RCLONE_CONF=/etc/tx3-backup/rclone.conf /opt/tx3-backup/backup.sh verify

systemd-analyze verify /etc/systemd/system/{asf.service,tx3-asf-monitor.service,tx3-asf-monitor.timer,tx3-panel.service,tx3-backup.timer}
systemctl daemon-reload
if [[ -f "$stage/opt/AdGuardHome/AdGuardHome.yaml" ]]; then
    bash "$script_dir/restore-adguard.sh" "$stage"
fi
systemctl start asf.service tx3-panel.service
systemctl is-active --quiet asf.service
systemctl is-active --quiet tx3-panel.service
curl --noproxy '*' -fsS --retry 5 --retry-connrefused --max-time 5 http://127.0.0.1:8780/admin.js >/dev/null
# Starting the DynamicUser service allows systemd to assign state ownership.
systemctl start tx3-asf-monitor.service
python3 "$script_dir/restore-data.py" "$stage" "$asf_user" "$asf_group" --enablement
if [[ ! -f "$stage/etc/tx3-panel/panel-password" ]]; then
    printf '%s\n' 'The selected snapshot lacks a Panel password. The new credential is in /etc/tx3-panel/panel-password.'
fi
printf '%s\n' 'Check Steam Guard, Tailscale sign-in and Google OAuth if requested by the services.'
