# Backup
Bản hardening tạo ZIP WinZip AES-256 AE-2, Deflate mức 3, một luồng. Lịch ngày 1 lúc 03:00, Persistent=true. Retention giữ hai bản AES local, ba bản AES cloud và baseline được ghim nếu có. ZIP thường và Crypt/TAR được giữ nguyên để phục hồi. [Security plan](../docs/SECURITY-IMPLEMENTATION-PLAN.md)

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

## Khởi tạo và đổi mật khẩu ZIP

Chuẩn bị `/etc/tx3-backup/rclone.conf` dạng file riêng của root (0600). Cấu hình thêm remote `tx3recovery` trỏ thẳng vào một thư mục Drive riêng chỉ có chủ sở hữu. Giữ mật khẩu ZIP ngẫu nhiên đủ mạnh trong trình quản lý mật khẩu, tách khỏi Drive. Mật khẩu nhập qua terminal ẩn, tối thiểu 24 byte UTF-8. Từ checkout đã xác minh, với gói `python3-venv` đã cài:

```bash
sudo install -d -m 700 /etc/tx3-backup /var/backups/tx3
sudo bash backup/aes-install.sh
AES_PYTHON=$(sudo bash backup/aes-install.sh --path)
sudo "$AES_PYTHON" backup/rclone-recovery.py /etc/tx3-backup/rclone.conf /var/backups/tx3 --rotate
```

Lệnh trên dùng cùng lock với backup. File `passwords.json.pending` giữ giao dịch chưa hoàn tất. Chạy lại lệnh để đối chiếu và hoàn tất với mật khẩu đã nhập. Lịch sử mật khẩu và các bundle cũ được giữ lại. Với archive lưu offline, dùng `--pin GENERATION` để ghi ghim vào lịch sử. Nếu di chuyển hoặc mất cấu hình, hãy tải bundle `tx3-recovery-*.zip` từ giao diện Drive bằng tài khoản chủ sở hữu, rồi giải mã qua terminal:

```bash
"$AES_PYTHON" backup/rclone-recovery.py TX3_RECOVERY_BUNDLE.zip RESTORED_DIRECTORY --unpack
```

Dùng Python của môi trường AES riêng do người dùng cài bằng `backup/aes-requirements.txt` nếu phục hồi trên máy khác không có đường dẫn root-only ở trên. Kết hợp `--rclone-conf RESTORED_DIRECTORY/rclone.conf` và `--password-registry RESTORED_DIRECTORY/passwords.json` khi chạy `recovery/recover.sh`. Bản TAR/ZIP cũ có thể dùng `--local` cùng SHA-256 tin cậy. Kiểm tra thủ công khóa SSH, systemd drop-in và cấu hình mạng cũ trong bản stage trước khi áp dụng. Phục hồi boot sạch cần một checkout đầy đủ đã xác minh hoặc signed suite có mã nguồn bootstrap và firewall, cùng cấu hình DNS firewall root-only trên máy mới.

## Vận hành
- Cài mới/cập nhật: [suite installer](../README.md), [Control Panel](../docs/CENTRALIZED-UPDATE.md).
- `sudo /opt/tx3-backup/backup.sh backup`: tạo, đồng bộ, xác minh, retention.
- `sudo /opt/tx3-backup/backup.sh sync`: đồng bộ archive sẵn có.
- `sudo /opt/tx3-backup/backup.sh verify`: xác minh chỉ đọc.
- `sudo env TX3_PRUNE=0 /opt/tx3-backup/backup.sh sync`: không prune.
- `systemctl list-timers tx3-backup.timer`; `sudo journalctl -u tx3-backup.service -n 30 --no-pager`.
- Quota/403: giữ local, retry sync sau khi API phục hồi; kiểm tra exit code và inventory.
- Thư mục local 0700, archive 0600. Giữ Drive riêng tư và bảo vệ cấu hình rclone, registry mật khẩu và dữ liệu giải nén. Từ panel-v1.6.2, đăng nhập Panel bằng tài khoản Armbian qua HTTPS. Mật khẩu sao lưu và Recovery Password được quản lý riêng.
- Test từ root: `"$AES_PYTHON" -B -m unittest discover -s backup/tests -v`.

[Recovery](../docs/07-RECOVERY.md) · [Evidence V2 lịch sử](../control-panel/SYSTEM-CHECK.md#11-backup-v2--tx3-01) · [Toàn văn hướng dẫn cũ](https://github.com/blamag999/tx3-asf-monitor/blob/0969292e4db4c7eb20998d66b4ef12ed618cd612/backup/README.md).
