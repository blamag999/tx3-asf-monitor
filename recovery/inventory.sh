#!/bin/bash
# Run on TX3 as root to include metadata from private directories.
set -Eeuo pipefail
export LC_ALL=C
printf '\n== Platform ==\n'
uname -m
sed -nE '/^(PRETTY_NAME|VERSION_ID|VERSION_CODENAME)=/p' /etc/os-release
if [[ -r /etc/armbian-release ]]; then
    sed -nE '/^(VERSION|BOARD|BRANCH)=/p' /etc/armbian-release
fi
df -h /
printf '\n== Installed packages and origins ==\n'
for package in openvpn vnstat tailscale rclone; do
    apt-cache policy "$package"
done
printf '\n== Services and schedules ==\n'
systemctl list-timers --all --no-pager
systemctl list-unit-files --no-pager asf.service AdGuardHome.service 'tx3-*' 'openvpn*' vnstat.service tailscaled.service cron.service rc-local.service
for unit in asf.service tx3-asf-monitor.service tx3-asf-monitor.timer \
    AdGuardHome.service tx3-adguard-firewall.service tx3-backup.timer tx3-panel.service \
    tailscaled.service openvpn.service vnstat.service cron.service rc-local.service; do
    systemctl show --no-pager -p Id,LoadState,FragmentPath,DropInPaths,UnitFileState,ActiveState,User,DynamicUser,StateDirectory "$unit" || true
done
printf '\n== Application, configuration and state metadata ==\n'
for path in /opt /etc/openvpn /etc/vnstat.conf /var/lib/vnstat \
    /var/lib/tailscale /etc/tx3-panel /etc/tx3-panel-lan /etc/tx3-panel-release.pub \
    /etc/tx3-asf-monitor /var/lib/private/tx3-asf-monitor /etc/cron.d /var/spool/cron/crontabs \
    /etc/crontab /etc/rc.local /usr/local/bin /usr/local/sbin; do
    [[ -e "$path" || -L "$path" ]] || continue
    find -P "$path" -maxdepth 1 -printf '%y %m %u:%g %p\n'
done
if [[ -r /opt/tx3-panel/VERSION ]]; then
    awk '/^panel-v[0-9]+\.[0-9]+\.[0-9]+$/ {print}' /opt/tx3-panel/VERSION
fi
