# TX3 — kiểm kê trước khi triển khai Control Panel
Hồ sơ kiểm kê/UAT lịch sử ngày 02/12/2026; các checkpoint bên dưới không phải trạng thái hiện hành. Chạy trên TX3 qua SSH LAN đang hoạt động. Các lệnh dưới đây chỉ đọc; không chạy apt update, không sửa config, không restart dịch vụ. Không gửi mật khẩu, token, rclone.conf, ASF bot config, Monitor config.json hoặc Tailscale auth key. Kiểm tra và che IP/hostname/tên tài khoản nếu cần trước khi chia sẻ.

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
sudo passwd -S operator
sudo journalctl -u ssh -n 30 --no-pager
sudo ss -lntup
```
PASS (2026-12-02, owner UAT): Tailscale SSH user operator, ASF HTTPS, Web Client và router LAN đều hoạt động sau khi giới hạn grants theo tài khoản cá nhân (4/4). OpenSSH LAN giữ nguyên. Network backend/firewall và Windows UAT riêng chưa xác minh. Không gửi toàn bộ debug prefs.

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

## 6. Baseline Tailscale đã nghiệm thu — 2026-12-02
- v1.104.7, service active/enabled; MagicDNS, SSH, Web Client enabled; key expiry disabled theo xác nhận cấu hình. Subnet 192.168.50.0/24 đã duyệt, IPv4/IPv6 forwarding bật. Exit node/Funnel không dùng.
- ASF bind loopback 1242; Serve TLS-terminated TCP 8443, tailnet only; API HTTP 200; không IPCPassword theo quyết định owner. HTTP reverse proxy trước đó trả 403, không dùng lại cho ASF.
- Grants chỉ tài khoản owner; SSH root check, nonroot accept trên thiết bị sở hữu. Owner xác nhận 4/4: SSH, ASF, Web Client 5252, router LAN. Không ghi email, IP thiết bị hay hostname tailnet vào baseline repo. Chưa thử tài khoản bị từ chối, root reauth hoặc reboot. ASF phụ thuộc bảo mật thiết bị/tài khoản; không mở public.
- DERP Singapore, không ép direct/mở port router. RAM snapshot: 1.8 GiB tổng, 424 MiB used, 1.3 GiB available; daemon RSS 41652 KiB, SSH monitor child 24088 KiB (không cộng thành RAM riêng); CPU daemon 0.6% ở snapshot trước. Không có daemon trùng.
- Không cần lặp lại các kiểm tra PASS trừ khi thay đổi cấu hình liên quan. Còn thiếu mục 2, network backend/firewall và mục 4, đặc biệt script backup thực tế đã che secrets.

## 7. Kiểm kê capability thực tế — 2026-12-02
- /etc/armbian-release VERSION/REVISION 26.11.0 (thay cho snapshot 26.11.4 chưa xác minh); S905w meson-gxl arm64, kernel 6.12.120-ophub; Python 3.11.2, systemd 252.39, armbian-config 26.8.0-trunk.426.1201.102830.
- Cortex-A53 4 cores, 100–1200 MHz, schedutil; governors conservative ondemand userspace powersave performance schedutil; 49 C. eMMC 14.7G, root ext4 14G used 2.3G available 12G (17%), boot vfat 511M. zram0 swap 896.1M unused, lzo-rle; zram1 50M zstd.
- NetworkManager 1.42.4 active, networkd inactive, resolved active; use nmcli for network capability. apt/python3/armbian-config/nmcli/networkctl/rclone present; nft/ufw not returned by command -v (firewall state not established). Rclone 1.60.1.
- One failed unit, apparently tx3-backup.service (terminal truncation); backup timer still listed with next run tomorrow, monitor timer listed. Exact timer schedule, failure cause, script and restore evidence pending. Do not change timer or clear failure before diagnosis. TX3-00 remains in progress; TX3-01 prioritizes backup recovery and monthly retention.

## 8. Backup diagnosis — 2026-12-02
- tx3-backup.service failed at 03:00:15; local archive 158K created and tar listing passed; four local archives total 640K, root-only. Google Drive project-level HTTP 403 RATE_LIMIT_EXCEEDED during remote initialization; cloud verify/prune not reached. Shared client ID suspected, not confirmed. Do not publish credentials/project identifiers.
- Actual timer daily 03:00, Persistent=true, AccuracySec=1min; oneshot service Nice=19, idle IO, UMask=0077, timeout 30min. Script locks, stops ASF/monitor for archive, restores before cloud copy, checks via download, prunes local >7d and cloud >30d; duplicate retry flags. No prune on upload failure.
- TX3-01: replace age-based retention before monthly schedule; protect baseline and unverified/pending archives; retain 2 local/3 cloud periodic versions subject to owner confirmation; separate backup/sync/verify, sync must not stop ASF. Confirm service recovery, client ID configuration without revealing credentials, cloud connectivity and restore test. No live changes yet.

## 9. Backup recovery — 2026-12-02 10:30 +07
Owner confirmed ASF/monitor active, backup timer enabled, default Drive client ID; remote listing recovered. Manual copy and rclone check --one-way --download returned 4 matching files, 0 differences, exit 0. Local/cloud recovery PASS; restore not tested. Proposed protected baseline: tx3-2026-12-02_030000.tar.gz; keep all four until V2 retention and restore are verified. Monthly timer and V2 script not yet installed.

## 10. Baseline restore evidence — 2026-12-02
Owner downloaded/decrypted baseline tx3-2026-12-02_030000.tar.gz from backupcrypt, SHA256 local/cloud identical bd2c440f8de3ae5db05dd93852e0b24454a104eca1d7186c9927139fca927841, cmp passed, temporary extraction passed, all seven required paths present. Archive restore PASS; bare-metal recovery not tested. Protect baseline on both local/cloud. V2 implementation and monthly timer remain pending.

## 11. Backup V2 — TX3-01
- Checkpoint nguồn `0a44b8db77f4737f443de761750c837db0cd5e81` khớp HEAD và `origin/main` khi bắt đầu. Commit triển khai Backup V2: `db952733335c40f24d59f2cf90df3143048628dc`.
- Cloud PASS 10/10 với `python3 -B -m unittest discover -s backup/tests -v`. Sáu chu kỳ retention, baseline, quota/verify/inventory lỗi hoặc trùng tên, lock, khôi phục dịch vụ, rollback installer và Rclone Crypt trên kho tạm đều đã kiểm tra. Bash syntax và lịch systemd PASS; lịch cho ngày 1 lúc 03:00 (+07) trong ba tháng kế tiếp. Không dùng archive thật để thử xóa.
- Owner cài V2 trên TX3 ngày 02/12/2026. Targeted tests trên thiết bị PASS 10/10. Cấu hình V1 đã lưu tại `/var/backups/tx3-v1-config.Ti84YK`.
- Timer backup enabled và active, chạy ngày 1 hằng tháng lúc 03:00 (+07), `Persistent=yes`. Lần chạy kế tiếp được hệ thống báo là 01/01/2027 lúc 03:00 (+07). ASF và timer Monitor đều active.
- Client Drive mặc định tiếp tục gặp HTTP 403 do quota. Owner dùng OAuth client riêng ở chế độ Production, giữ scope `drive.file` và Rclone Crypt, chuyển cấu hình chính sang kho `TX3-Backup-V2` sau kiểm tra chỉ đọc. Cấu hình Rclone cũ được sao lưu trên TX3.
- Sync với retention bật và verify sau đồng bộ đều PASS trên cấu hình chính. Baseline `tx3-2026-12-02_030000.tar.gz` khớp SHA-256 và nội dung giữa hai kho. Local giữ baseline cùng các bản `004550`, `005047`. Cloud giữ thêm bản `003208`. Dùng lại bằng chứng restore baseline 7/7 ở mục 10.
- Journal xác nhận trạng thái failed còn lưu từ lỗi quota ngày 02/12 lúc 03:00 (+07). Owner reset trạng thái sau khi sync/verify PASS. Kết quả cuối: service `Type=oneshot`, `ActiveState=inactive`, `Result=success`. Danh sách unit backup chỉ có service static và timer enabled.
- **TX3-01 DONE** theo kết quả owner gửi từ TX3. Lượt chạy tự động đầu tiên theo lịch tháng vẫn ở tương lai. Checkpoint kế tiếp là **TX3-02 — Control Panel Core**.

## 12. Control Panel Core — TX3-02
- Owner cài commit `69ed6fb19e4c694e8b9ff76481598a0847474d1d` trên TX3 ngày 02/12/2026. Kiểm thử targeted PASS 4/4. Unit panel và socket helper active. Backend chỉ lắng nghe `127.0.0.1:8780`, tiến trình chạy dưới user `tx3-panel` (EUID 999).
- Kiểm tra API trên TX3 PASS: chặn truy cập chưa xác thực và POST thiếu CSRF, đăng nhập, tạo job, helper trả dung lượng journal 9.8M, đăng xuất. API trả HTTP 401 sau khi đăng xuất.
- RAM tại thời điểm đo: systemd MemoryCurrent 11.284.480 byte (10,8 MiB), RSS tiến trình 20.388 KiB (19,9 MiB). Cả hai dưới mục tiêu 30 MiB. ASF, timer Monitor và timer Backup đều active sau triển khai.
- Termux trên Android truy cập API qua SSH tunnel và nhận HTTP 401 như mong đợi khi chưa đăng nhập. Đăng nhập và job đã kiểm tra riêng trên TX3.
- **TX3-02 DONE**. Checkpoint kế tiếp là **TX3-03 — Dashboard tài nguyên responsive**.
