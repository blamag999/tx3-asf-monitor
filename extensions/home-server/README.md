# Home Server trên TX3

Đường dẫn thường dùng trên TX3:
- AdGuard Home và cấu hình: `/opt/AdGuardHome/AdGuardHome`, `/opt/AdGuardHome/AdGuardHome.yaml`
- DNS listener: `192.168.31.11:53` (TCP/UDP)
- Web UI & API: `http://192.168.31.11:3003`
- Firewall: `tx3-adguard-firewall.service` (`/usr/local/sbin/tx3-adguard-firewall`), `TX3_DNS` in IPv4 and IPv6 mangle INPUT. The configured router can use IPv4 DNS over the discovered LAN interface. Local stubs retain loopback access. See [staged network activation](../../tailscale/README.md#6-staged-network-hardening)
- Systemd drop-in: `/etc/systemd/system/AdGuardHome.service.d/firewall.conf`

Lệnh chạy từ thư mục này trên TX3:
- `sudo bash install-lan.sh 192.168.31.11 192.168.31.1 --activate-lan`
- `sudo bash test-device.sh TX3_PRIVATE_IPV4`
- `python3 status.py`
- `python3 lan_tools.py --interface eth0 neighbors`
- `sh subnet-plan.sh ACTUAL_PRIVATE_LAN_CIDR` (prints commands only)
- `sudo bash stop-lan.sh`

Nếu Personal Hub báo TCP 53 lỗi nhưng AdGuard đang lắng nghe, kiểm tra `ip route get 192.168.31.11` và firewall đang chạy. Chuỗi cũ `TX3_ADGUARD` chỉ cho router có thể chặn truy vấn nội bộ qua `lo`. Firewall hiện hành dùng `TX3_DNS` với ngoại lệ loopback. Nếu `dig` trả `REFUSED`, kiểm tra quyền client trong AdGuard Home. Thay địa chỉ ví dụ bằng IP thực tế nếu khác.
