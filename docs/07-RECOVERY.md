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

## Khi mất hoàn toàn thiết bị nguồn

Chuẩn bị Armbian mới và tải suite theo quy trình [xác minh gói](PORTABLE-INSTALL.md). Giữ bản sao archive và SHA-256 từ nguồn tin cậy. Nếu dùng cloud, lấy cấu hình Rclone quyền `0600` từ kho bí mật của bạn. Recovery Key chứa các thế hệ mật khẩu ZIP, còn thông tin Rclone được lưu riêng hoặc lấy qua bundle Rclone đã mã hóa.

Nếu đã tải bundle Rclone, giải mã bundle vào một thư mục mới và đặt quyền truy cập riêng. Công cụ hiện hành nhận mật khẩu bundle qua prompt.

```bash
sudo apt-get install -y python3-venv
sudo bash "$SUITE/backup/aes-install.sh"
AES_PYTHON=$(sudo bash "$SUITE/backup/aes-install.sh" --path)
sudo "$AES_PYTHON" "$SUITE/backup/rclone-recovery.py" /path/to/protected-bundle.zip /root/tx3-credentials --unpack
```

Trên candidate, dùng `--recovery-key /path/to/key` để nhập mật khẩu có che ký tự trước khi mở snapshot. Có thể dùng `--password-registry` với registry từ bundle ở trên. Archive ZIP thường dùng được khi bỏ tùy chọn mật khẩu.

```bash
SNAPSHOT=/path/to/tx3-YYYY-MM-DD_HHMMSS.zip
DIGEST=SHA256_FROM_TRUSTED_INVENTORY
ARGS=(--local "$SNAPSHOT" --sha256 "$DIGEST" --recovery-key /path/to/key)
sudo bash "$SUITE/tx3-install.sh" restore "${ARGS[@]}" --verify-only
sudo bash "$SUITE/tx3-install.sh" restore "${ARGS[@]}" --stage-only
sudo env TX3_RECOVERY_SUITE_TAG="$TAG" bash "$SUITE/tx3-install.sh" restore "${ARGS[@]}"
sudo bash "$SUITE/tx3-install.sh" health-check
```

Với cloud, dùng `--rclone-conf /root/tx3-credentials/rclone.conf --snapshot TÊN_ARCHIVE` thay `--local`. Trước khi áp dụng snapshot chứa AdGuard, xác minh interface đang lên và IP router cùng subnet trên máy mới. Tạo `/etc/tx3-adguard-firewall.conf` do root sở hữu, quyền `0600`, gồm `TX3_LAN_IF=...` và `TX3_ROUTER_IPV4=...`. Giữ console mở và xác nhận mạng trên thiết bị trước khi bật DNS cho router. Dùng `--resume` với chính archive và tùy chọn đã dùng nếu apply bị gián đoạn.
