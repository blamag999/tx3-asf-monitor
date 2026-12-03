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
- [Control Panel — kế hoạch](control-panel/PLAN.md) · [Kiểm kê TX3](control-panel/SYSTEM-CHECK.md)
- [Phục hồi toàn hệ thống](docs/07-RECOVERY.md) · [Nghiệm thu](docs/08-ACCEPTANCE.md)

Toàn bộ mã nguồn, bộ cài, Apps Script, systemd và kiểm thử Monitor nằm trong `monitor/`. Các thư mục tài liệu ASF, Armbian, Tailscale và Backup không phải bộ cài phần mềm.

## Cài đặt & nâng cấp nhanh

[SSH alias, tunnel và lệnh cứu hộ](armbian/SSH.md#6-lệnh-nhanh-truy-cập-và-cứu-hộ).

- **Cài mới toàn hệ thống (Armbian Bookworm ARM64):**
  ```bash
  curl -fsSL https://github.com/blamag999/tx3-asf-monitor/archive/refs/heads/main.tar.gz | tar -xz && sudo bash tx3-asf-monitor-main/tx3-install.sh install
  ```
- **Nâng cấp TX3 hiện tại:** Control Panel → Cài đặt → Cập nhật → Kiểm tra → Cài bản mới. Xem [quy chuẩn cập nhật](docs/CENTRALIZED-UPDATE.md).
- **Kiểm tra sức khỏe hệ thống:**
  ```bash
  sudo bash tx3-install.sh health-check
  ```
