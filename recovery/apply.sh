#!/bin/bash
# Restore to a freshly booted TX3. recover.sh holds the recovery lock.
set -Eeuo pipefail
umask 077
[[ $EUID == 0 ]]
stage=$1
state=$2
conf=$3
snapshot=$4
password_registry=${5:-}
# Update this pin only when an owner-approved signed bundle is available.
suite_tag=${TX3_RECOVERY_SUITE_TAG:-panel-v1.6.4}
[[ $suite_tag =~ ^panel-v[0-9]+\.[0-9]+\.[0-9]+$ ]]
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
case "$suite_tag" in
    panel-v1.6.*) suite="tx3-control-${suite_tag}.tar.gz" ;;
    panel-v1.2.2) suite="tx3-control-$suite_tag.tar.gz" ;;
    *)
        if [[ $(printf '%s\n' panel-v1.4.8 "$suite_tag" | sort -V | tail -n1) == "$suite_tag" ]]; then
            suite="tx3-control-$suite_tag.tar.gz"
        else
            suite="tx3-suite-$suite_tag.tar.gz"
        fi
        ;;
esac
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
bundle_suite="$bundle"
if [[ -d "$bundle/control-panel/suite" ]]; then
    bundle_suite="$bundle/control-panel/suite"
fi
[[ $(cat "$bundle_suite/control-panel/VERSION") == "$suite_tag" ]]
trusted_home="$bundle_suite/extensions/home-server"
if [[ ! -f "$trusted_home/firewall.sh" ]]; then
    trusted_home="$script_dir/../extensions/home-server"
fi
export TX3_ADGUARD_VENDOR_CACHE="$sources/adguard.tar.gz"
if [[ -f "$stage/opt/AdGuardHome/AdGuardHome.yaml" ]]; then
    bash "$script_dir/restore-adguard.sh" "$stage" "$trusted_home" --preflight
fi
asf_user=${TX3_RECOVERY_ASF_USER:-$(sed -nE 's/^User=([a-z_][a-z0-9_-]*)$/\1/p' "$stage/etc/systemd/system/asf.service")}
[[ $asf_user != root && $asf_user =~ ^[a-z_][a-z0-9_-]*$ ]]
python3 "$script_dir/restore-data.py" "$stage" "$asf_user" "$asf_user" --validate
if id "$asf_user" >/dev/null 2>&1; then
    [[ $(id -u "$asf_user") != 0 && $(id -g "$asf_user") != 0 ]] ||
        { echo "ASF recovery requires an unprivileged user and group" >&2; exit 1; }
else
    useradd --system --user-group --no-create-home --shell /usr/sbin/nologin "$asf_user"
fi
asf_group=$(id -gn "$asf_user")
[[ $asf_group =~ ^[a-z_][a-z0-9_-]*$ ]]

# Validate and provision the executable dependency before stopping anything.
backup_source="$bundle_suite/backup"
if [[ -f "$script_dir/../backup/install.sh" && -f "$script_dir/../backup/aes-install.sh" ]]; then
    backup_source="$script_dir/../backup"
fi
[[ -f "$backup_source/aes-install.sh" && -f "$backup_source/install.sh" ]] ||
    { echo "Use a complete verified modern recovery bootstrap" >&2; exit 1; }
bash "$backup_source/aes-install.sh"
aes_python=$(bash "$backup_source/aes-install.sh" --path)
if [[ -n $password_registry ]]; then
    "$aes_python" "$backup_source/aes_archive.py" check "$password_registry"
fi
if [[ -n $conf ]]; then
    [[ -f "$conf" && ! -L "$conf" && -O "$conf" && $(stat -c '%a' "$conf") == 600 ]] ||
        { echo "Supply a root-only rclone configuration (mode 600)" >&2; exit 1; }
fi
for unit in tx3-backup.timer tx3-backup-queue.timer tx3-backup.service tx3-backup-queue.service asf.service tx3-asf-monitor.timer tx3-asf-monitor.service tx3-panel.service tx3-panel-helper.socket; do
    if systemctl is-active --quiet "$unit"; then systemctl stop "$unit"; fi
done
install -d -m 755 /opt/asf /opt/tx3-asf-monitor
unzip -oq "$sources/asf.zip" -d /opt/asf
chmod 755 /opt/asf/ArchiSteamFarm
# Generate ASF's unit from trusted code and the validated unprivileged identity.
cat > "$sources/asf.service" <<UNIT
[Unit]
Description=ArchiSteamFarm
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=$asf_user
Group=$asf_group
WorkingDirectory=/opt/asf
ExecStart=/opt/asf/ArchiSteamFarm --no-restart
Restart=on-failure
RestartSec=10

[Install]
WantedBy=multi-user.target
UNIT
install -m 644 "$sources/asf.service" /etc/systemd/system/asf.service
bash "$bundle_suite/monitor/install.sh" --no-start
install -m 600 "$stage/etc/tx3-asf-monitor/config.json" /etc/tx3-asf-monitor/config.json
bash "$bundle_suite/control-panel/install.sh" --no-start
install -d -m 700 /var/backups/tx3 /etc/tx3-backup
if [[ ${snapshot##*/} =~ ^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.(zip|tar\.gz)$ &&
      ! "$snapshot" -ef "/var/backups/tx3/${snapshot##*/}" ]]; then
    install -m 600 "$snapshot" "/var/backups/tx3/${snapshot##*/}"
fi
if [[ -n $conf && ! "$conf" -ef /etc/tx3-backup/rclone.conf ]]; then
    install -m 600 "$conf" /etc/tx3-backup/rclone.conf
fi
if [[ -n $password_registry && ! "$password_registry" -ef /etc/tx3-backup/passwords.json ]]; then
    install -m 600 "$password_registry" /etc/tx3-backup/passwords.json
fi
if [[ ! -f /opt/tx3-backup/backup.sh ]]; then
    bash "$backup_source/install.sh" --fresh --no-start
fi
python3 "$script_dir/restore-data.py" "$stage" "$asf_user" "$asf_group"
install -d -m 755 /opt/tx3-recovery/{backup,recovery}
if [[ "$script_dir" != /opt/tx3-recovery/recovery ]]; then
    install -m 644 "$script_dir"/{recover.sh,apply.sh,stage.py,restore-data.py,restore-adguard.sh,inventory.sh} /opt/tx3-recovery/recovery/
    install -m 644 "$backup_source"/{registry.json,aes_archive.py,aes-install.sh,aes-requirements.txt,rclone-recovery.py} /opt/tx3-recovery/backup/
fi
install -m 644 "$sources/release.pub" /etc/tx3-panel-release.pub
enablement_options=()
if [[ -r /etc/tx3-backup/passwords.json && -r /etc/tx3-backup/rclone.conf ]]; then
    /opt/tx3-backup/backup.sh verify
    enablement_options+=(--backup-ready)
fi

systemd-analyze verify /etc/systemd/system/{asf.service,tx3-asf-monitor.service,tx3-asf-monitor.timer,tx3-panel.service,tx3-backup.timer}
systemctl daemon-reload
if [[ -f "$stage/opt/AdGuardHome/AdGuardHome.yaml" ]]; then
    bash "$script_dir/restore-adguard.sh" "$stage" "$trusted_home"
fi
systemctl start asf.service tx3-panel-helper.socket tx3-panel.service
systemctl is-active --quiet asf.service
systemctl is-active --quiet tx3-panel.service
curl --noproxy '*' -fsS --retry 5 --retry-connrefused --max-time 5 http://127.0.0.1:8780/admin.js >/dev/null
# Starting the DynamicUser service allows systemd to assign state ownership.
systemctl start tx3-asf-monitor.service
python3 "$script_dir/restore-data.py" "$stage" "$asf_user" "$asf_group" --enablement "${enablement_options[@]}"
if [[ -f /opt/tx3-panel/system_auth.py ]]; then
    printf '%s\n' 'Open Control Panel over HTTPS and sign in with an authorized Armbian account.'
else
    printf '%s\n' 'The selected snapshot lacks a Panel password. The new credential is in /etc/tx3-panel/panel-password.'
fi
printf '%s\n' 'Check Steam Guard, Tailscale sign-in and Google OAuth if requested by the services.'
printf '%s\n' 'Review archived SSH keys, network overrides and custom unit drop-ins before reapplying them.'
