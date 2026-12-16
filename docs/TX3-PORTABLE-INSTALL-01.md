# TX3-PORTABLE-INSTALL-01

Baseline main `20ba529341406830de9a9e34fa0901f93e8a61d3`. Candidate dùng version `panel-v1.6.6`, còn bản đang phát hành stable là `panel-v1.6.5`.

| Gate | Tiến độ |
|---|---|
| T01 | Chọn component, dry-run, lock, manifest checkpoint gộp component tăng dần và retry theo component đã chọn. |
| T02 | ASF pin và IPC cục bộ, Tailscale qua APT, AdGuard setup qua SSH tunnel, Monitor cục bộ (probe DNS theo IP LAN của interface rồi fallback `127.0.0.1`) và cấu hình telemetry tùy chọn. Cần nghiệm thu chuyển AdGuard sang DNS LAN trên phần cứng thật. |
| T03 | Dùng PAM và luồng cấp CA HTTPS hiện có. Cần thử đăng nhập từ máy khách trên máy thật. |
| T04 | Backup repair giữ lịch đã tắt. Tách Recovery Key và bundle thông tin Rclone. Đã kiểm tra local bằng unit test. |
| T05 | CLI dùng local hoặc cloud, verify/stage/resume, nhập Recovery Key có che ký tự, tải bundle đã ký, xác minh interface/router (có fallback an toàn khi thiếu route mặc định). Cần thử snapshot trên phần cứng khác nguồn. |
| T06 | Preflight báo khả năng phần cứng, đặt script tối ưu ở chế độ chờ vận hành. |
| T07 | Xác minh chữ ký, fingerprint, checksum và inventory. Stable OTA và manual RC (`panel-v1.6.6-rc.1`) dùng hai channel riêng. |
| T08 | OTA tự bổ sung file/chức năng quản lý còn thiếu trên bản cài sẵn mà không ghi đè cấu hình chủ sở hữu; repair/install bổ sung dịch vụ thiếu, update/rollback theo đường dẫn OTA hiện có, uninstall giữ dữ liệu và credential. Cần nghiệm thu thực tế các lỗi giữa chừng trên máy thử Armbian. |
| T09 | Live UAT cài mới chờ Armbian Bookworm ARM64 sạch. |
| T10 | Live UAT disaster recovery chờ Armbian Bookworm ARM64 sạch và snapshot kiểm thử. |

[Cài mới](PORTABLE-INSTALL.md) · [Phục hồi](07-RECOVERY.md) · [Cập nhật và rollback](CENTRALIZED-UPDATE.md)
