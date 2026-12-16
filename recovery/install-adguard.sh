#!/bin/bash
set -Eeuo pipefail
umask 077
[[ $EUID == 0 && $(uname -m) == aarch64 ]]
source "$(dirname -- "$0")/adguard-vendor.sh"
work=$(mktemp -d)
trap 'rm -rf -- "$work"' EXIT
home=/opt/AdGuardHome
unit=/etc/systemd/system/AdGuardHome.service
if [[ ! -f $home/AdGuardHome.yaml && ! -f $unit ]]; then
    [[ -z $(ss -H -lntu '( sport = :53 or sport = :3000 )') ]] || {
        echo "AdGuard requires free DNS (53) and setup (3000) ports" >&2
        exit 1
    }
fi
if [[ ! -x $home/AdGuardHome ]]; then
    adguard_vendor "$work"
    install -D -m 755 "$binary" "$home/AdGuardHome"
fi
if [[ ! -f $unit ]]; then
    if [[ -f $home/AdGuardHome.yaml ]]; then
        echo "Found existing AdGuard configuration without a unit. Use verified AdGuard recovery." >&2
        exit 1
    fi
    install -d -m 700 "$home"
    cat > "$work/AdGuardHome.service" <<'UNIT'
[Unit]
Description=AdGuard Home (local setup)
After=network-online.target
Wants=network-online.target

[Service]
WorkingDirectory=/opt/AdGuardHome
ExecStart=/opt/AdGuardHome/AdGuardHome --web-addr 127.0.0.1:3000
IPAddressDeny=any
IPAddressAllow=localhost
Restart=on-failure

[Install]
WantedBy=multi-user.target
UNIT
    install -m 644 "$work/AdGuardHome.service" "$unit"
fi
systemctl daemon-reload
systemctl enable --now AdGuardHome.service
