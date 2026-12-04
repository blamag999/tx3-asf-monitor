# Cập nhật, sửa và quay lại bản trước

## Cập nhật stable

Trong Control Panel, vào **Bảo trì → Cập nhật phần mềm → Kiểm tra GitHub → Cài bản mới**. OTA yêu cầu khóa tin cậy tại `/etc/tx3-panel-release.pub`, xác minh chữ ký của archive và tạo snapshot cục bộ. GitHub prerelease chỉ dùng để cài thủ công trên máy nghiệm thu.

Trên candidate, lệnh SSH tương đương là `sudo bash "$SUITE/tx3-install.sh" update`.

## Repair

Dùng lại thư mục gói đã xác minh của đúng phiên bản đang chạy. [Xác minh gói](PORTABLE-INSTALL.md)

```bash
sudo bash "$SUITE/tx3-install.sh" repair --dry-run
sudo bash "$SUITE/tx3-install.sh" repair
sudo bash "$SUITE/tx3-install.sh" health-check
```

Dùng `install --resume` trên candidate để chạy lại sau khi bị gián đoạn. Kiểm tra checkpoint trong `/var/lib/tx3-panel/install-manifest.json`, cùng trạng thái systemd và xung đột cổng trước khi retry.

## Rollback

Dùng **Quay lại** trong menu ⋮ của thẻ cập nhật, hoặc chạy qua SSH khi đã có snapshot phiên bản trước.

```bash
sudo bash /opt/tx3-panel/install.sh --rollback
sudo systemctl is-active tx3-panel.service tx3-panel-helper.socket
curl --noproxy '*' -fsS http://127.0.0.1:8780/admin.js >/dev/null
```

Kiểm tra đăng nhập HTTPS, phiên bản và các timer theo [checklist](08-ACCEPTANCE.md).
