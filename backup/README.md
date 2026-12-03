# Backup — vận hành hiện hành
Baseline trước security hardening: ZIP thường, upload Drive trực tiếp; Crypt/TAR là định dạng legacy. AES-256 là thay đổi đang triển khai, chưa được phát hành: [Security plan](../docs/SECURITY-IMPLEMENTATION-PLAN.md).
Backup cấu hình/state, không phải image eMMC. Lịch ngày 1 lúc 03:00, Persistent=true; baseline + 2 local/+3 cloud theo chính sách hiện có. Giữ archive khi upload/inventory/verify lỗi; không prune trước verify.

## Cấu hình Rclone
### Tạo remote `gdrive` với máy Windows có browser

```bash
rclone config
```

Chọn `n` (new remote), tên `gdrive`, storage `drive`, dùng tài khoản Google của bạn, cấp scope **drive.file** như cấu hình hiện tại. Vì TX3 headless, nếu rclone không thể mở browser, thực hiện hướng dẫn `rclone authorize "drive"` **trên Windows với Rclone cài sẵn** rồi paste token lên TX3 thông qua terminal; không paste token lên chat/GitHub. **Chỉ dùng đúng lệnh authorize và chuỗi scope do phiên rclone config trên TX3 yêu cầu**; các bản Rclone có thể yêu cầu tham số bổ sung.

TX3 dùng OAuth Client ID riêng loại Desktop app ở chế độ Production, với scope `drive.file`. Khi đổi OAuth client, scope này có thể không thấy thư mục do client cũ tạo. Tạo và liệt kê thư mục bằng chính remote đã cấp quyền:

```bash
rclone mkdir gdrive:TX3-Backup-V2
rclone lsd gdrive:
```

Ví dụ thư mục: `TX3-Backup-V2`. Khi chuyển kho, giữ kho cũ đến khi baseline và các archive cần giữ đều đã qua xác minh ở kho mới.


Crypt chỉ cần cho kho legacy; [hướng dẫn Crypt lịch sử](https://github.com/blamag999/tx3-asf-monitor/blob/0969292e4db4c7eb20998d66b4ef12ed618cd612/backup/README.md#3-thêm-remote-mã-hóa-backupcrypt). Không chuyển/xóa kho cũ khi chưa xác minh.

## Vận hành
- Cài mới/cập nhật: [suite installer](../README.md), [Control Panel](../docs/CENTRALIZED-UPDATE.md).
- `sudo /opt/tx3-backup/backup.sh backup`: tạo, đồng bộ, xác minh, retention.
- `sudo /opt/tx3-backup/backup.sh sync`: đồng bộ archive sẵn có.
- `sudo /opt/tx3-backup/backup.sh verify`: xác minh chỉ đọc.
- `sudo env TX3_PRUNE=0 /opt/tx3-backup/backup.sh sync`: không prune.
- `systemctl list-timers tx3-backup.timer`; `sudo journalctl -u tx3-backup.service -n 30 --no-pager`.
- Quota/403: giữ local, retry sync sau khi API phục hồi; kiểm tra exit code và inventory.
- Thư mục local 0700, archive 0600. ZIP thường không mã hóa; giữ Drive riêng tư, bảo vệ rclone.conf (token/crypt credentials), không commit.
- Test từ root: `python3 -B -m unittest discover -s backup/tests -v`.

[Recovery](../docs/07-RECOVERY.md) · [Evidence V2 lịch sử](../control-panel/SYSTEM-CHECK.md#11-backup-v2--tx3-01) · [Toàn văn hướng dẫn cũ](https://github.com/blamag999/tx3-asf-monitor/blob/0969292e4db4c7eb20998d66b4ef12ed618cd612/backup/README.md).
