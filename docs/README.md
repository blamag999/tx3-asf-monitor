# Hướng dẫn hoàn chỉnh TX3 Mini — từ máy mới đến vận hành 24/7

> Tài liệu tiếng Việt dành cho người chưa sử dụng Linux. Cập nhật theo cấu hình thực tế ngày **02/12/2026**. Repo chứa Monitor, Backup V2 và Control Panel. Armbian và ASF được lấy từ nguồn phát hành tương ứng.

## Đọc theo thứ tự

1. [01 — Chuẩn bị và cài Armbian](../armbian/README.md) — phần cứng, Windows, microSD, boot, eMMC.
2. [02 — Thiết lập Linux, mạng và SSH](../armbian/SSH.md) — lệnh cơ bản, bảo mật, kiểm tra RAM/nhiệt độ.
3. [03 — Cài ArchiSteamFarm gốc](../asf/README.md) — ARM64, systemd, Steam, truy cập giao diện an toàn.
4. [04 — Giám sát Google Sheets](../monitor/README.md) — 2 Apps Script, triển khai và cấu hình dịch vụ.
5. [05 — Truy cập từ xa bằng Tailscale](../tailscale/README.md) — Windows và Android, không mở cổng router.
6. [06 — Backup Google Drive mã hóa](../backup/README.md) — Rclone Crypt, systemd, nhật ký, retry.
7. [07 — Bảo trì, sự cố và phục hồi](07-RECOVERY.md) — kiểm tra mỗi ngày, restore có kiểm soát.
8. [08 — Cấu hình đã nghiệm thu và checklist](08-ACCEPTANCE.md) — đối chiếu trên TX3 thật.
9. [09 — Thiết kế sao lưu và phục hồi tự động](09-TX3-RECOVERY-DESIGN.md) — thiết kế đã duyệt, chưa triển khai. [Prompt bàn giao phiên mới](TX3-RECOVERY-HANDOFF.md).

**Dùng trên thiết bị mới:** làm theo chương 01 → 08. **Máy đang chạy tốt:** không chạy lại các bước cài đặt, chỉ dùng chương 07 và 08.

## Tra cứu nhanh

- [SSH bằng tên thiết bị, tunnel Control Panel/ASF và lệnh chẩn đoán](../armbian/SSH.md#6-lệnh-nhanh-truy-cập-và-cứu-hộ).
- [Cập nhật tập trung qua Control Panel](CENTRALIZED-UPDATE.md).

## Các quy ước để tránh nhầm

- Lệnh nhãn **Windows PowerShell** chạy trên PC; lệnh nhãn **TX3 SSH** chạy sau khi kết nối bằng SSH. Không dán lệnh Linux vào PowerShell.
- Ký hiệu `<...>` là phần phải thay bằng giá trị của bạn; không nhập nguyên dấu ngoặc.
- Tài khoản minh họa `operator`, hostname `tx3-example`, IPv4 LAN `192.168.50.10` là **giá trị minh họa**, thay bằng thông tin thiết bị của bạn; không commit thông tin thật.
- Đối với microSD/eMMC, chọn **đúng model/SOC/DTB** trước khi ghi. Sai image có thể không boot.
- Không commit `rclone.conf`, `config.json` thật, `bot` Steam, file backup, recovery code, Google OAuth token, API token, hoặc nhật ký chứa thông tin đăng nhập.
- Quy trình cài Armbian từ image phù hợp và chuyển sang eMMC dưới đây là **hướng dẫn chung**, không phải bản ghi chính xác từng thao tác đã thực hiện trên hộp hiện tại; cần kiểm chứng tương thích trước khi ghi eMMC.
- Trong các đoạn cấu hình, chỉ thay trường được nhắc đến, giữ nguyên cú pháp JSON/INI/unit file.
- Không cần Docker. Khuyến nghị người mới đi từng bước, kiểm tra thành công rồi mới sang bước tiếp theo.

## Cấu trúc và nguồn

- Code monitor: `monitor/collector.py`, `monitor/asf.py`, `monitor/metrics.py`.
- Google Apps Script ingest: `monitor/apps/ingest/`; Dashboard: `monitor/apps/dashboard/`.
- Unit monitor: `monitor/systemd/`; trình cài: `monitor/install.sh`.
- [Tài liệu kỹ thuật Monitor](../monitor/TECHNICAL.md) giải thích protocol, metric và thiết lập monitor chi tiết. Các chương ở đây mở rộng tới toàn bộ máy TX3.
- Dữ liệu thực tế là căn cứ cho chương 08; các lệnh minh họa phải được đối chiếu khi áp dụng trên máy khác.
