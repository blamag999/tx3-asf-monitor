# 08 — Nhật ký cấu hình và tiêu chí nghiệm thu

Dữ liệu dưới đây đã được người vận hành quan sát trên **TX3 Mini vào 02/12/2026**, không suy rộng sang các máy khác.

| Thành phần | Đã quan sát |
|---|---|
| Thiết bị | Tanix TX3 Mini, Amlogic S905W, RAM 2 GB |
| OS | Armbian 26.11.4 Bookworm, kernel riêng của bản image, aarch64 |
| Boot/root | eMMC, `/dev/mmcblk2p2`, root 14 GB |
| Root used/free | 2,3 GB / 12 GB; 17% sử dụng |
| RAM | 1,8 GiB total; 377 MiB used; 1,4 GiB available |
| ZRAM swap | 896 MiB; đang sử dụng 0 B |
| Nhiệt độ CPU | 48,0°C trong lần kiểm tra |
| ASF | Chính thức v6.3.11.7 ARM64 self-contained (.NET 10), `asf.service` active |
| ASF config | `/opt/asf/config`, bot `Main`; IPC loopback :1242 |
| Monitor | `tx3-asf-monitor.timer` active; 5 phút/lượt, Python stdlib |
| Google Sheets | 2 dự án Apps Script ingest/dashboard; dashboard đã sử dụng |
| Tailscale | `tailscaled` active |
| Backup | `tx3-backup.timer` active+enabled, lịch 03:00 |
| Local | `/var/backups/tx3`, retention 7 ngày theo script |
| Cloud | `backupcrypt:` → `gdrive:TX3-Backup`, retention 30 ngày theo script |
| Kiểm toàn vẹn | Lúc 00:51:54: `0 differences found`, `3 matching files` |
| Service backup | Lúc 00:52:48: `BACKUP SUCCESS`; systemd `Deactivated successfully` |
| Thời gian job thành công | 00:50:47–00:52:48 (2 phút 1 giây), CPU 5,055 giây |

## Các kiểm chứng người mới nên hoàn thành

- [ ] Armbian boot được **không cần microSD** sau khi cài eMMC.
- [ ] SSH login qua LAN bằng user thường có sudo; root SSH bị chặn.
- [ ] `uname -m` đúng kiến trúc, `df -h /` có dung lượng trống đủ.
- [ ] ASF active sau reboot **và** bot hiển thị farming hợp lệ trên ASF UI.
- [ ] Google Sheets `HISTORY` có mẫu mới và dashboard đọc được.
- [ ] Monitor timer active, không có lỗi gửi dữ liệu đang treo.
- [ ] Tailscale login từ mạng ngoài (4G/5G), không mở port router.
- [ ] Backup service log `BACKUP SUCCESS`; Google Drive có file mới đã mã hóa.
- [ ] Rclone `check --one-way --download` trả **0 differences**.
- [ ] Timer backup active + enabled, có lịch 03:00.
- [ ] Đã lưu `rclone.conf`, mật khẩu Crypt/salt và Steam recovery code trong kho bảo mật **không nằm trên TX3**.
- [ ] Đã thử tải/giải nén một archive vào thư mục cách ly.
- [ ] Đã xác minh lần backup tự động theo lịch xảy ra sau 03:00.

## Trạng thái chưa kiểm chứng qua dữ liệu chia sẻ

- Hình ảnh/version/DTB **chính xác** dùng ở lần flash Armbian ban đầu.
- Phục hồi toàn bộ sau hỏng eMMC **chưa được thử thực tế**.
- Sự cố mất điện đột ngột và khởi động lại sau đó **chưa được thử**.
- Lần timer backup đầu tiên lúc 03:00 **chưa có log đối chiếu**; đã xác minh timer active + enabled và job **chạy thủ công** thành công.
- Trạng thái `sshd -T` và SSH từ mạng 4G/5G chưa có log nghiệm thu đính kèm.
- Script backup/root service hiện tại chưa nằm trong repo, cần thu thập/kiểm chứng trên thiết bị trước khi công bố là bộ cài có thể tái tạo hoàn toàn.

**Nguyên tắc:** một lệnh `systemctl is-active` là trạng thái service tại một thời điểm, không thay thế chứng cứ functional test. Không xem mục chưa kiểm chứng là PASS.

## Recovery

- Phần chuẩn bị gồm registry, metadata snapshot, kiểm tra và giải nén staging
  cùng chế độ cài đặt không khởi động dịch vụ.
- Kiểm kê trực tiếp còn chờ kết nối SSH tới TX3. Bản kê hiện dựa trên tài liệu
  bàn giao và cần đối chiếu với cấu hình thực tế.
- **FULL DEVICE RECOVERY UAT DEFERRED**. Chưa chạy phục hồi trên thiết bị hoặc ổ thử.

Quy trình Recovery cài từ snapshot đã có mã cho Armbian Bookworm ARM64 và
checkpoint riêng. Luồng tải, kiểm SHA-256, retry, Suite rollback và luân
phiên cấu hình Rclone được kiểm thử với dữ liệu giả lập. Chưa có kiểm kê
SSH trực tiếp, thư mục Drive của chủ máy để kiểm tra quyền qua API thật,
hoặc thiết bị/ổ thử cho phục hồi đầu cuối.
