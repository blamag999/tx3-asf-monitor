# TX3 ASF Monitor

Giám sát TX3 Mini chạy Armbian và ArchiSteamFarm qua Google Sheets.

## Dashboard chung

- [Personal Monitoring Hub (TX3 + CR8806, Apps Script)](dashboard/README.md) — mã nguồn và hướng dẫn mở rộng nguồn dữ liệu.

## Tài liệu theo module

- [Bắt đầu từ A–Z](docs/README.md)
- [Armbian](armbian/README.md) · [Linux và SSH](armbian/SSH.md)
- [ArchiSteamFarm](asf/README.md)
- [Monitor và Google Sheets](monitor/README.md) · [Hướng dẫn kỹ thuật](monitor/TECHNICAL.md)
- [Tailscale](tailscale/README.md)
- [Rclone Backup](backup/README.md)
- [Control Panel](control-panel/README.md) · [Kiểm kê TX3](control-panel/SYSTEM-CHECK.md)
- [Phục hồi toàn hệ thống](docs/07-RECOVERY.md) · [Nghiệm thu](docs/08-ACCEPTANCE.md)

Monitor nằm trong `monitor/`; Backup, Control Panel và Recovery có mã/bộ cài riêng. Armbian và ASF lấy từ nguồn phát hành tương ứng. Agent chọn tài liệu theo [chỉ mục](docs/README.md).

## Cài đặt & nâng cấp nhanh

[SSH alias, tunnel và lệnh cứu hộ](armbian/SSH.md#6-lệnh-nhanh-truy-cập-và-cứu-hộ).

- **Cài mới toàn hệ thống (Armbian Bookworm ARM64):** Từ bản phát hành đã chọn trên [GitHub Releases](https://github.com/blamag999/tx3-asf-monitor/releases), tải gói `tx3-suite-panel-vX.Y.Z.tar.gz`, chữ ký `.sig` và khóa `tx3-release.pub` vào thư mục riêng. Lấy dấu vân tay SHA-256 của khóa DER từ chủ hệ thống qua kênh tin cậy độc lập với trang tải.
  ```bash
  set -euo pipefail
  tag=panel-vX.Y.Z  # Thay bằng phiên bản đã chọn.
  fingerprint=SHA256_DA_XAC_MINH
  archive="tx3-suite-${tag}.tar.gz"
  actual=$(openssl pkey -pubin -in tx3-release.pub -outform DER | sha256sum)
  [[ "$fingerprint" =~ ^[0-9a-f]{64}$ && "${actual%% *}" == "$fingerprint" ]]
  openssl dgst -sha256 -verify tx3-release.pub -signature "$archive.sig" "$archive"
  stage=$(mktemp -d)
  trap 'rm -rf -- "$stage"' EXIT
  tar -xzf "$archive" --no-same-owner --no-same-permissions -C "$stage"
  [[ "$(cat "$stage/control-panel/VERSION")" == "$tag" ]]
  sudo install -o root -g root -m 0644 tx3-release.pub /etc/tx3-panel-release.pub
  sudo bash "$stage/tx3-install.sh" install
  ```
- **Nâng cấp TX3 hiện tại:** Control Panel → Cài đặt → Cập nhật → Kiểm tra → Cài bản mới. Xem [quy chuẩn cập nhật](docs/CENTRALIZED-UPDATE.md).
- **Kiểm tra sức khỏe hệ thống:**
  ```bash
  sudo bash tx3-install.sh health-check
  ```
