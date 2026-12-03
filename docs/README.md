# TX3 — chỉ mục tài liệu
Chọn đúng nhiệm vụ, không đọc toàn bộ docs.

| Nhiệm vụ | Nguồn chính |
|---|---|
| Máy mới | [Armbian](../armbian/README.md), [SSH](../armbian/SSH.md), [ASF](../asf/README.md), [Monitor](../monitor/README.md), [Tailscale](../tailscale/README.md) |
| Cài/nâng cấp suite | [README gốc](../README.md), [Centralized update](CENTRALIZED-UPDATE.md) |
| Quản trị | [Control Panel](../control-panel/README.md), [Home server](../extensions/home-server/README.md) |
| Backup/restore | [Backup](../backup/README.md), [Recovery](07-RECOVERY.md) |
| Telemetry | [Monitor setup](../monitor/README.md), [Protocol/metrics](../monitor/TECHNICAL.md), [Personal Hub](../dashboard/README.md), [AdGuard Hub](ADGUARD-HUB.md) |
| Evidence (chỉ tra cứu) | [Acceptance](08-ACCEPTANCE.md), [System check](../control-panel/SYSTEM-CHECK.md), [AdGuard UAT](ADGUARD-HOME-UAT.md) |
| Security đang triển khai | [Execution contract](SECURITY-IMPLEMENTATION-PLAN.md); [evidence index](SECURITY-REVIEW.md) chỉ khi cần |

Lệnh PowerShell chạy trên PC; Bash chạy trên TX3. Thay placeholder bằng giá trị thực, không commit thông tin thiết bị/secret. Kiểm tra model/SOC/DTB trước khi ghi eMMC. Máy đang hoạt động không cần cài lại; dùng Panel để cập nhật thường lệ, SSH để bootstrap/cứu hộ. Tài liệu evidence là snapshot lịch sử, không phải trạng thái hiện tại.
