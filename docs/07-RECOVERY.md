# Phục hồi TX3

## Chọn đúng kho

- Archive mới nằm trên remote Google Drive chính, thường là `backupdrive` hoặc remote Drive đã cấu hình. ZIP AES-256 cần registry mật khẩu. ZIP thường cũ có thể nằm cùng kho.
- `backupcrypt:` dùng cho archive cũ. Giữ cấu hình Crypt và mật khẩu của nó khi còn bản sao cần đọc.
- `tx3recovery:` lưu bundle khôi phục thông tin Rclone và registry. Xem [Backup](../backup/README.md) để giải mã bundle. Recovery Password của tính năng Recovery Key được quản lý riêng.

## Kiểm tra và trích xuất

Dùng bộ mã Recovery đã xác minh. Trên TX3 đã cài đặt, bộ mã nằm ở `/opt/tx3-recovery/recovery/`. Đặt `rclone.conf` và registry mật khẩu ở thư mục riêng với quyền `0600`.

```bash
sudo bash recovery/recover.sh \
  --rclone-conf /path/to/private/rclone.conf \
  --password-registry /path/to/private/passwords.json \
  --snapshot tx3-YYYY-MM-DD_HHMMSS.zip --stage-only
```

- Dùng `--verify-only` để kiểm tra mà không giải nén, hoặc `--dry-run` để xem kế hoạch.
- Có thể chọn kho bằng `--remote backupdrive:` hoặc `--remote backupcrypt:`. Dùng `--local /path/to/archive` cho bản local. Nếu có SHA-256 tin cậy, thêm `--sha256 DIGEST`. Với kho remote, chỉ định kèm tên snapshot.
- Kiểm tra đường dẫn staging mà lệnh in ra. Trích từng file cần dùng từ đó, giữ quyền sở hữu và quyền đọc thích hợp. Kiểm tra khóa SSH, unit và cấu hình mạng riêng trước khi áp dụng.

## Phục hồi toàn hệ thống

1. Chuẩn bị Armbian Bookworm ARM64 sạch và đường truy cập console. Giữ ảnh hệ thống hoặc thiết bị boot cũ ở ngoài máy đích để có đường lui.
2. Chạy `--stage-only` và kiểm tra dữ liệu trước. Khi đã chuẩn bị xong máy đích, chạy lệnh trên bỏ `--stage-only` để áp dụng snapshot.
3. Đăng nhập lại Steam Guard, Tailscale hoặc Google OAuth nếu cần và chạy [checklist vận hành](08-ACCEPTANCE.md). Dùng `--resume` chỉ để tiếp tục chính lần phục hồi bị gián đoạn.

Để chỉ phục hồi AdGuard Home, chạy `sudo bash recovery/restore-adguard.sh /path/to/verified-staging` trên Armbian ARM64. Kiểm tra dịch vụ và DNS sau khi chạy. [Home Server](../extensions/home-server/README.md)
