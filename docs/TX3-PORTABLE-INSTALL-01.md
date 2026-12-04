# TX3-PORTABLE-INSTALL-01

Baseline main `e710daeb57a29317bdaf3738ff2b36360b6cd4e5`. Checkpoint được kế thừa `52c46cb9a5015f1efd4446d88eeac88e06f92f43`. Candidate dùng version `panel-v1.6.5`, còn bản đang phát hành stable là `panel-v1.6.4`.

| Gate | Tiến độ |
|---|---|
| T01 | Chọn component, dry-run, lock, manifest checkpoint và retry theo component đã chọn. |
| T02 | ASF pin và IPC cục bộ, Tailscale qua APT, AdGuard setup qua SSH tunnel, Monitor cục bộ và cấu hình telemetry tùy chọn. Cần nghiệm thu chuyển AdGuard sang DNS LAN. |
| T03 | Dùng PAM và luồng cấp CA HTTPS hiện có. Cần thử đăng nhập từ máy khách. |
| T04 | Backup repair giữ lịch đã tắt. Tách Recovery Key và bundle thông tin Rclone. |
| T05 | CLI dùng local hoặc cloud, verify/stage/resume, nhập Recovery Key có che ký tự, tải bundle đã ký, xác minh interface/router. Cần thử snapshot trên phần cứng khác nguồn. |
| T06 | Preflight báo khả năng phần cứng, đặt script tối ưu ở chế độ chờ vận hành. |
| T07 | Xác minh chữ ký, fingerprint, checksum và inventory. Stable OTA và manual RC dùng hai channel riêng. |
| T08 | Repair cài lại file thiếu, update/rollback theo đường dẫn OTA hiện có, uninstall giữ dữ liệu và credential. Cần nghiệm thu các lỗi giữa chừng trên máy thử. |
| T09 | Live UAT cài mới chờ Armbian Bookworm ARM64 sạch. |
| T10 | Live UAT disaster recovery chờ Armbian Bookworm ARM64 sạch và snapshot kiểm thử. |

[Cài mới](PORTABLE-INSTALL.md) · [Phục hồi](07-RECOVERY.md) · [Cập nhật và rollback](CENTRALIZED-UPDATE.md)
