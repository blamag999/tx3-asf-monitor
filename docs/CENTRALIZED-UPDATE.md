# Cài đặt và cập nhật TX3

## Máy đang chạy

Trong Control Panel, vào **Bảo trì → Cập nhật phần mềm → Kiểm tra GitHub → Cài bản mới**. OTA chỉ chọn bản stable, dùng khóa tin cậy tại `/etc/tx3-panel-release.pub` và tạo snapshot cục bộ để rollback.

## Máy mới

1. Cài [Armbian Bookworm ARM64](../armbian/README.md), cấu hình [SSH](../armbian/SSH.md) và tạo tài khoản quản trị thuộc nhóm `sudo`.
2. Dùng gói Control Panel đã ký từ [GitHub Releases](https://github.com/blamag999/tx3-asf-monitor/releases). Đối chiếu dấu vân tay khóa công khai qua kênh tin cậy riêng. Xác minh chữ ký trước khi giải nén.
3. Từ thư mục đã giải nén, chạy `sudo bash control-panel/suite/tx3-install.sh install --dry-run` để xem kế hoạch. Khi đã chuẩn bị cấu hình cần thiết, chạy lại với `install` thay cho `install --dry-run`. Xem `--help` cho tham số Rclone, registry và địa chỉ LAN.
4. [Cấu hình HTTPS cho Panel](../control-panel/README.md) rồi chạy [checklist vận hành](08-ACCEPTANCE.md).

Bản stable hiện hành dùng tên gói `tx3-control-panel-vX.Y.Z.tar.gz`. Nếu đã có khóa tin cậy trên TX3:

```bash
openssl dgst -sha256 -verify /etc/tx3-panel-release.pub \
  -signature tx3-control-panel-vX.Y.Z.tar.gz.sig tx3-control-panel-vX.Y.Z.tar.gz
```

Nếu chưa có khóa, kiểm tra SHA-256 của khóa DER bằng `openssl pkey -pubin -in tx3-release.pub -outform DER | sha256sum` rồi cài khóa đã xác minh bằng `sudo install -o root -g root -m 0644 tx3-release.pub /etc/tx3-panel-release.pub`.

## Rollback

Dùng mục **Quay lại** trong menu ⋮ của thẻ Cập nhật phần mềm hoặc chạy `sudo bash /opt/tx3-panel/install.sh --rollback` qua SSH. Kiểm tra lại phiên bản và đăng nhập HTTPS.
