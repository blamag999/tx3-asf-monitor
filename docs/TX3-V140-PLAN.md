# TX3 System v1.4.0 — Kế hoạch triển khai tập trung

- **Baseline HEAD**: `f554cd0a57e36293cda37c1f8d5342636058ed5c` (`panel-v1.3.0`)
- **Target Release**: `panel-v1.4.0`
- **Target Platform**: Armbian Bookworm ARM64 (tương thích ngược với cấu hình TX3 hiện tại, không hardcode user/IP)

## 1. Phạm vi & Phân công 5 luồng

| Stream | Tasks | Phạm vi chính | File sở hữu chính |
|---|---|---|---|
| **A — Networking & UI** | TX3-CP-01, TX3-CP-06 | HTTP 80 -> HTTPS 443 redirect, HTTPS 443 LAN bind, giữ 9443 & 8780, `CAP_NET_BIND_SERVICE`, bỏ Software Center | `control-panel/access.py`, `control-panel/configure.py`, `control-panel/systemd/tx3-panel.service`, `control-panel/static/*`, `control-panel/tests/test_access.py` |
| **B — Backup ZIP & Recovery** | TX3-CP-02, TX3-CP-05 (data) | Backup ZIP không mã hóa archive, upload Drive trực tiếp qua rclone, đọc được tar.gz/Crypt cũ, manifest/checksum, retention 2 local / 3 cloud + baseline | `backup/backup.sh`, `backup/registry.json`, `backup/install.sh`, `recovery/recover.sh`, `recovery/stage.py`, `recovery/restore-data.py`, `backup/tests/*`, `recovery/tests/*` |
| **C — Command Log & Maintenance** | TX3-CP-03, TX3-CP-07 | Command Log xoay vòng 1 MiB x 3 + redaction + UI, `tx3-maintenance.service` & `.timer` (04:00 hằng ngày), lock chống xung đột | `control-panel/cmdlog.py`, `control-panel/maintenance.py`, `control-panel/systemd/tx3-maintenance.*`, `control-panel/tests/test_cmdlog.py`, `control-panel/tests/test_maintenance.py` |
| **D — Unified Installer** | TX3-CP-04, TX3-CP-05 (integration) | Bộ cài thống nhất `install/update/repair/restore/health-check/uninstall`, phát hiện hệ thống hiện tại, rollback, manifest | `tx3-install.sh`, `recovery/install-suite.sh`, `control-panel/install.sh`, `monitor/install.sh`, `recovery/tests/test_unified_installer.py` |
| **E — Cleanup, Docs & Release** | TX3-CP-08, TX3-CP-09 | Dọn Blocky legacy/Software Center dư thừa, cập nhật tài liệu, tối ưu workflow release giữ tương thích updater v1.3.0 | `README.md`, `control-panel/README.md`, `control-panel/PLAN.md`, `docs/07-RECOVERY.md`, `.github/workflows/tx3-panel-release.yml`, `control-panel/VERSION` |

**Quy tắc sở hữu file dùng chung (Lead Integrator ghi cuối cùng / điều phối):**
- `control-panel/server.py`, `control-panel/admin.py`, `control-panel/helper.py`, `control-panel/static/index.html`, `control-panel/static/admin.js`, `control-panel/static/dashboard.css`.

## 2. Giao diện dùng chung (Shared Interface Contracts)

1. **Command Log (`control-panel/cmdlog.py`)**:
   - Thư mục mặc định: `/var/lib/tx3-panel/logs/commands.jsonl` (override qua `TX3_PANEL_LOG_DIR`).
   - Xoay vòng: tối đa `1 MiB` (`1048576` bytes), giữ 3 file cũ (`.1`, `.2`, `.3`).
   - Redaction tự động: password, token, authorization header, `rclone.conf` secret, `KEY_*`.
   - API: `GET /api/logs?errors_only=0|1&limit=100`, `GET /api/logs/download`.
2. **Maintenance (`control-panel/maintenance.py`)**:
   - Lock: `/run/lock/tx3-maintenance.lock` + kiểm tra lock backup/installer/updater.
   - API: `GET /api/maintenance`, jobs `maintenance-check`, `maintenance-run`, `maintenance-toggle`.
   - Status file: `/var/lib/tx3-panel/maintenance-status.json`.
3. **Backup Inventory (`admin.py`)**:
   - Hỗ trợ cả `tx3-YYYY-MM-DD_HHMMSS.zip` và legacy `tx3-YYYY-MM-DD_HHMMSS.tar.gz`.
4. **Release Assets (tương thích updater v1.3.0)**:
   - `tx3-control-panel-v1.4.0.tar.gz`, `.sig`, `tx3-panel-v1.4.0.sha256`, `tx3-release.pub`, cộng thêm `tx3-suite-panel-v1.4.0.tar.gz` (nếu cần cho unified installer).

## 3. Tiến độ thực hiện

- [x] Khởi tạo kế hoạch và interface contracts (`docs/TX3-V140-PLAN.md`)
- [x] Stream A — Control Panel Networking & UI
- [x] Stream B — Backup ZIP & Recovery
- [x] Stream C — Command Log & Automatic Maintenance
- [x] Stream D — Unified Installer & System Lifecycle
- [x] Stream E — Cleanup, Docs & Release Engineering
- [x] Integration Gates & GitHub Release `panel-v1.4.0`
