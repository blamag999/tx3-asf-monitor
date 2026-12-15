# Cài mới TX3 trên Armbian Bookworm ARM64

Chuẩn bị một máy Armbian Debian 12 ARM64 sạch, một tài khoản thuộc nhóm `sudo`, SSH và ít nhất 512 MiB trống. Để nghiệm thu candidate, dùng máy thử riêng. Cài gói từ [GitHub Releases](https://github.com/blamag999/tx3-asf-monitor/releases).

## Tải và xác minh

Chạy khối lệnh trong Bash. Chọn tag stable đã được duyệt, hoặc đổi cả hai biến như trong phần nghiệm thu khi có bản RC đã ký.

```bash
set -euo pipefail
umask 077
TAG=panel-v1.6.5
VERSION=${TAG%-rc.*}
WORK=$(mktemp -d)
cd "$WORK"
BASE="https://github.com/blamag999/tx3-asf-monitor/releases/download/$TAG"
ARTIFACT="tx3-control-$VERSION.tar.gz"
for ASSET in tx3-release.pub "$ARTIFACT" "$ARTIFACT.sig" "tx3-$VERSION.sha256"; do
  curl --proto '=https' --proto-redir '=https' -fsSL "$BASE/$ASSET" -o "$ASSET"
done
FINGERPRINT=$(openssl pkey -pubin -in tx3-release.pub -outform DER | sha256sum)
test "${FINGERPRINT%% *}" = daf23a3e71c7b7d344b3980a35e09c015eb5548a940201e598bd9c3853dc98fb
openssl dgst -sha256 -verify tx3-release.pub -signature "$ARTIFACT.sig" "$ARTIFACT"
grep -Fx "$(sha256sum "$ARTIFACT")" "tx3-$VERSION.sha256"
tar -xzf "$ARTIFACT"
SUITE="$WORK/control-panel/suite"
test "$(cat control-panel/VERSION)" = "$VERSION"
test "$(cat "$SUITE/control-panel/VERSION")" = "$VERSION"
test -f "$SUITE/tx3-install.sh"
test -f "$SUITE/recovery/recover.sh"
sudo install -o root -g root -m 0644 tx3-release.pub /etc/tx3-panel-release.pub
```

## Cài hệ thống

```bash
sudo bash "$SUITE/tx3-install.sh" install --dry-run
sudo bash "$SUITE/tx3-install.sh" install
sudo bash "$SUITE/tx3-install.sh" health-check
```

Candidate `panel-v1.6.6` (hoặc bản thử nghiệm `panel-v1.6.6-rc.1` khi nghiệm thu) hỗ trợ `--components panel,asf,monitor,adguard,tailscale,vnstat,backup,optimization`, `--interactive`, `--user`, `--lan-ip` và `--resume`. Xem `help` để kiểm tra các tùy chọn trong bản đang dùng. Bản stable `panel-v1.6.5` sử dụng installer đời trước; các thay đổi mô tả bên dưới thuộc candidate `panel-v1.6.6`.

- Đăng nhập HTTPS qua địa chỉ LAN được in khi cài. Xác minh chứng thư CA của máy qua SSH trước khi nhập vào máy khách. Dùng tài khoản Armbian đã được cấp quyền.
- Trên candidate, AdGuard khởi động ở chế độ thiết lập cục bộ. Mở SSH tunnel bằng `ssh -L 3000:127.0.0.1:3000 USER@LAN_IP` rồi truy cập `http://127.0.0.1:3000`. Giữ DNS và quản trị trên loopback khi thiết lập. Để chuyển sang phục vụ router, xác minh mạng đích và làm theo hướng dẫn cấu hình mạng của Home Server. [AdGuard và firewall](../extensions/home-server/README.md)
- Thêm bot và xác thực Steam. Chạy `sudo tailscale up` khi sẵn sàng xác thực thiết bị.
- Monitor thu thập số liệu cục bộ trước khi có endpoint. Điền URL và khóa Personal Hub của chính thiết bị nếu muốn gửi telemetry.
- Cấu hình Rclone và chế độ mã hóa trong Control Panel. Khi bật mã hóa, đặt mật khẩu do bạn quản lý và lưu Recovery Key ở nơi có thể truy cập khi mất thiết bị. Bật lịch sao lưu sau khi xác minh cấu hình.

## Cập nhật hoặc bổ sung chức năng trên máy đang chạy

- **Cập nhật qua OTA** (`Control Panel → Bảo trì → Cập nhật phần mềm` hoặc `sudo bash "$SUITE/tx3-install.sh" update`): tự động cập nhật phần mềm và tự bổ sung các thành phần quản lý còn thiếu (`backup`, `recovery`, `optimization`, các systemd drop-in bảo mật, hoặc runtime `monitor` chưa có) mà không ghi đè cấu hình đang chạy của chủ sở hữu.
- **Sửa hoặc cài bổ sung dịch vụ còn thiếu** (khi máy cũ thiếu dịch vụ tùy chọn như `adguard`, `tailscale`, `vnstat`, `optimization` hoặc từng file runtime): chạy `sudo bash "$SUITE/tx3-install.sh" repair` hoặc `sudo bash "$SUITE/tx3-install.sh" install --components adguard,optimization`. Manifest `/var/lib/tx3-panel/install-manifest.json` giữ lại danh sách các thành phần đã cài trước đó và bảo toàn toàn bộ cấu hình hiện có (`config.json`, `ASF.json`, `rclone.conf`, `AdGuardHome.yaml`). [Cập nhật và sửa](CENTRALIZED-UPDATE.md)

Health-check trên candidate trả về `0` khi các kiểm tra đã sẵn sàng, `1` khi có lỗi, và `3` khi dịch vụ đã chạy nhưng còn cần cấu hình hoặc đăng nhập. [Checklist nghiệm thu](08-ACCEPTANCE.md)
