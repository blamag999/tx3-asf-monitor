# Cập nhật, sửa và quay lại bản trước

## Cập nhật stable

Trong Control Panel, vào **Bảo trì → Cập nhật phần mềm → Kiểm tra GitHub → Cài bản mới**. OTA yêu cầu khóa tin cậy tại `/etc/tx3-panel-release.pub`, xác minh chữ ký của archive và tạo snapshot cục bộ. GitHub prerelease chỉ dùng để cài thủ công trên máy nghiệm thu.

Khi nâng cấp qua OTA (hoặc `sudo bash "$SUITE/tx3-install.sh" update`), bộ cài đặt suite tự động kiểm tra và bổ sung các thành phần quản lý còn thiếu trên máy hiện tại (`backup`, `recovery`, `optimization`, hardening drop-in cho ASF/AdGuard hoặc runtime `monitor` chưa có) mà không ghi đè cấu hình của chủ sở hữu.

## Repair và cài bổ sung

Dùng lại thư mục gói đã xác minh của đúng phiên bản đang chạy. [Xác minh gói](PORTABLE-INSTALL.md)

```bash
sudo bash "$SUITE/tx3-install.sh" repair --dry-run
sudo bash "$SUITE/tx3-install.sh" repair
sudo bash "$SUITE/tx3-install.sh" health-check
```

Để cài thêm dịch vụ tùy chọn còn thiếu trên máy đang chạy (như `adguard`, `tailscale`, `vnstat`, `optimization`), chạy `sudo bash "$SUITE/tx3-install.sh" install --components <danh_sách>` hoặc `repair --components <danh_sách>`. Installer gộp các thành phần mới vào `/var/lib/tx3-panel/install-manifest.json` và giữ nguyên cấu hình đang có. Dùng `install --resume` trên candidate để chạy lại sau khi bị gián đoạn. Kiểm tra checkpoint trong `/var/lib/tx3-panel/install-manifest.json`, cùng trạng thái systemd và xung đột cổng trước khi retry.

## Rollback

Dùng **Quay lại** trong menu ⋮ của thẻ cập nhật, hoặc chạy qua SSH khi đã có snapshot phiên bản trước.

```bash
sudo bash /opt/tx3-panel/install.sh --rollback
sudo systemctl is-active tx3-panel.service tx3-panel-helper.socket
curl --noproxy '*' -fsS http://127.0.0.1:8780/admin.js >/dev/null
```

Kiểm tra đăng nhập HTTPS, phiên bản và các timer theo [checklist](08-ACCEPTANCE.md).
