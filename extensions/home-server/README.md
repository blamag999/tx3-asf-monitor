# TX3 Home Server extension — AdGuard Home v1.0.1
Đã tích hợp vào main; phát hành chỉ theo yêu cầu owner. See `docs/ADGUARD-HOME-UAT.md` for hardware UAT baseline.

Runtime layout on TX3:
- AdGuard Home v1.0.1 binary & config: `/opt/AdGuardHome/AdGuardHome`, `/opt/AdGuardHome/AdGuardHome.yaml`
- DNS listener: `192.168.50.10:53` (TCP/UDP)
- Web UI & API: `http://192.168.50.10:3003`
- Firewall: `tx3-adguard-firewall.service` (`/usr/local/sbin/tx3-adguard-firewall`), `TX3_ADGUARD` iptables chain allowing router `192.168.50.1` on `eth0` and dropping other DNS clients
- Systemd drop-in: `/etc/systemd/system/AdGuardHome.service.d/firewall.conf`

Commands (run from this directory on TX3 only after operator authorization):
- `sudo bash install-lan.sh 192.168.50.10 192.168.50.1 --activate-lan`
- `bash test-device.sh`
- `python3 status.py`
- `python3 lan_tools.py --interface eth0 neighbors`
- `sh subnet-plan.sh ACTUAL_PRIVATE_LAN_CIDR` (prints commands only)
- `sudo bash stop-lan.sh`

Existing ASF, Tailscale, monitor and backup timers remain untouched. No credentials are stored in Git.
