# TX3 ASF Monitor

Vận hành TX3 Mini chạy Armbian và ArchiSteamFarm. Control Panel quản trị qua HTTPS bằng tài khoản Armbian. Personal Hub hiển thị số liệu TX3, ASF và router.

## Dùng hằng ngày

- **Cập nhật:** vào **Bảo trì → Cập nhật phần mềm → Kiểm tra GitHub → Cài bản mới**. [GitHub Releases](https://github.com/blamag999/tx3-asf-monitor/releases)
- **Quay lại:** dùng menu ⋮ trong thẻ Cập nhật phần mềm hoặc chạy `sudo bash /opt/tx3-panel/install.sh --rollback` qua SSH.
- **Kiểm tra từ TX3:** chạy `systemctl is-active tx3-panel.service tx3-panel-helper.socket` và `curl --noproxy '*' -fsS http://127.0.0.1:8780/`. Mở địa chỉ HTTPS đã cấu hình để đăng nhập.

## Cấu trúc

| Thư mục | Vai trò |
|---|---|
| [control-panel/](control-panel/README.md) | Giao diện, API, đăng nhập PAM và cập nhật OTA |
| [monitor/](monitor/README.md), [dashboard/](dashboard/README.md) | Thu thập số liệu định kỳ và Personal Hub |
| [backup/](backup/README.md), [recovery/](docs/07-RECOVERY.md) | Sao lưu Drive, Recovery Key và phục hồi |
| [extensions/home-server/](extensions/home-server/README.md), [optimization/](optimization/) | AdGuard Home, firewall, WOL và tối ưu hệ thống |
| [armbian/](armbian/README.md), [asf/](asf/README.md), [tailscale/](tailscale/README.md) | Hướng dẫn nền tảng và truy cập |

[Cài mới](docs/PORTABLE-INSTALL.md) · [Phục hồi khi mất thiết bị](docs/07-RECOVERY.md) · [Cập nhật, sửa và rollback](docs/CENTRALIZED-UPDATE.md) · [Chỉ mục tài liệu](docs/README.md)
