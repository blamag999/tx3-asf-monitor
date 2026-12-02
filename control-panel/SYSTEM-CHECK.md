# TX3 — kiểm kê trước khi triển khai Control Panel
Trạng thái: PENDING. Chạy trên TX3 qua SSH LAN đang hoạt động. Các lệnh dưới đây chỉ đọc; không chạy apt update, không sửa config, không restart dịch vụ. Không gửi mật khẩu, token, rclone.conf, ASF bot config, Monitor config.json hoặc Tailscale auth key. Kiểm tra và che IP/hostname/tên tài khoản nếu cần trước khi chia sẻ.

## 1. Baseline đã ghi nhận
Armbian 26.11.4 Bookworm aarch64; root /dev/mmcblk2p2 14G, dùng 2.3G (17%); RAM 1.8Gi, dùng 377Mi, available 1.4Gi; swap 896Mi chưa dùng; nhiệt độ 48°C. ASF 6.3.11.7 ARM64, /opt/asf; monitor timer 5 phút; Tailscale active; backup timer active/enabled. Đây là snapshot đã báo, không phải kiểm kê mới.

## 2. OS, phần cứng, storage và công cụ
```bash
cat /etc/os-release
uname -a
cat /etc/armbian-release 2>/dev/null
free -h
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS
df -h /
swapon --show
zramctl
for f in /sys/class/thermal/thermal_zone*/temp /sys/devices/system/cpu/cpufreq/policy*/scaling_available_governors /sys/devices/system/cpu/cpufreq/policy*/scaling_governor; do
  [ ! -r "$f" ] || { printf '%s: ' "$f"; cat "$f"; }
done
command -v armbian-config python3 apt apt-cache nmcli networkctl nft ufw rclone tailscale
dpkg-query -W armbian-config python3 systemd rclone tailscale network-manager 2>/dev/null
python3 --version
systemctl --version | head -n 1
```
PENDING: phiên bản armbian-config, command ID/API hỗ trợ (đọc tài liệu đúng phiên bản, không gọi chức năng ghi); governor, sensors, zram, thiết bị lưu trữ, package availability.

## 3. Mạng, SSH và Tailscale
```bash
ip -br link
ip -br addr
ip route
systemctl is-active NetworkManager systemd-networkd systemd-resolved ssh tailscaled
command -v nmcli >/dev/null && nmcli device status
tailscale version
tailscale ip -4
sudo tailscale debug prefs | grep -i RunSSH
sudo /usr/sbin/sshd -T | grep -Ei 'passwordauthentication|permitrootlogin|allowusers|kbdinteractiveauthentication|authenticationmethods|usepam'
sudo passwd -S hung
sudo journalctl -u ssh -n 30 --no-pager
sudo ss -lntup
```
PENDING: lỗi password denied qua Tailscale; phân biệt OpenSSH/Tailscale SSH, user và ACL; xác minh từ Windows/Android. Không tắt Tailscale hoặc sửa SSH trong đợt kiểm kê. Xác minh network backend, firewall và khả năng Serve HTTPS/identity ACL trước thiết kế auth. Không gửi toàn bộ debug prefs.

## 4. Dịch vụ và backup
```bash
systemctl list-timers --all --no-pager
systemctl list-units --type=service --state=running --no-pager
systemctl --failed --no-pager
systemctl is-active asf tailscaled tx3-asf-monitor.timer tx3-backup.timer
systemctl is-enabled asf tx3-asf-monitor.timer tx3-backup.timer
systemctl cat asf.service tx3-asf-monitor.service tx3-asf-monitor.timer tx3-backup.service tx3-backup.timer
sudo ls -lh /var/backups/tx3
sudo journalctl -u tx3-backup.service -n 30 --no-pager
```
Kiểm tra unit/log không chứa secrets trước khi gửi. Lấy nguyên văn script backup đã nghiệm thu bằng sudo cat /opt/tx3-backup/backup.sh (kiểm tra secrets trước). Không gửi rclone.conf. Cần xác nhận đường dẫn credential/state, retry flags thực tế (tránh trùng), retention, lịch đang chạy, quyền file, và trạng thái upload/verify. Backup trước đây đã verify 3 archive; restore đầy đủ và lần chạy lịch tự động chưa được xác nhận. Đổi lịch tháng chỉ sau khi có script/retention phù hợp; không giữ chính sách xóa theo 7/30 ngày cũ.

## 5. Các kiểm tra bổ sung trước UAT (không chạy trong kiểm kê)
- APT simulation và danh sách gói bảo vệ; kiểm tra kho tin cậy, dung lượng, package locks.
- Kiểm tra socket activation/idle exit, user/helper permissions, Tailscale HTTPS và ACL; không mở cổng public.
- Xác nhận cơ chế rollback mạng và đường SSH LAN cứu hộ.
- Xác nhận bản backup baseline, giữ khóa giải mã ngoài TX3, restore vào thư mục thử, không ghi đè hệ thống.
- Đo RAM/CPU trước và sau cài; xác nhận reboot, autostart, ASF farming, monitor gửi mẫu, backup định kỳ tháng.
- Ghi kết quả thực tế vào PLAN.md checkpoint, không đánh dấu PASS nếu chưa chạy.
