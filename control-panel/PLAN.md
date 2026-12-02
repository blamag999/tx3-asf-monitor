# Armbian Control Panel — kế hoạch và trạng thái
Ngày lập: 2026-12-02. Trạng thái: Core đã nghiệm thu trên TX3. Bản quản trị tích hợp chờ nghiệm thu thiết bị. Thiết bị mục tiêu đầu tiên: Tanix TX3 Mini S905W, Armbian Bookworm ARM64.

## 1. Quyết định và phạm vi
- Đã chốt: backup ngày 1 mỗi tháng lúc 03:00 (giờ địa phương); giữ khả năng backup thủ công khi thay đổi cấu hình. Lịch V2 đã được cài và nghiệm thu trên TX3.
- Đã chốt: giữ baseline cố định và 2 bản gần nhất local, baseline và 3 bản gần nhất cloud; mã hóa Rclone Crypt, kiểm tra toàn vẹn trước khi prune, upload bù khi lỗi.
- Control Panel là giao diện quản trị Armbian tổng quát, ASF/Monitor/Backup là module bổ sung. Google Dashboard lịch sử và ASF UI tiếp tục độc lập.
- Ưu tiên native, không Docker, không Node runtime, Python stdlib + HTML/CSS/JS thuần, không CDN/database mới. Tiếng Việt/Anh, responsive desktop/mobile, một bộ cài. Mục tiêu RAM backend dưới 30 MiB khi hoạt động, đo thực tế; socket activation và idle exit là phương án cần xác minh.
- Không làm thay đổi hệ thống đang ổn định khi chỉ cài panel. Không triển khai lên TX3 trước khi kiểm tra tương thích và được chủ thiết bị đồng ý.

## 2. Danh mục chức năng
| Module | Phạm vi |
|---|---|
| Tổng quan | CPU/core, RAM, swap/ZRAM, nhiệt độ, eMMC, uptime, IP, trạng thái dịch vụ |
| Hệ thống | hostname, timezone, locale, NTP, reboot/shutdown có xác nhận |
| Mạng | Ethernet, Wi-Fi nếu có, DHCP/static IP, DNS, IPv6, Tailscale status; thay đổi kết nối cần rollback |
| Phần cứng | CPU frequency/governor nếu hỗ trợ, nhiệt độ, ZRAM; mặc định chỉ đọc cho thao tác chưa xác minh |
| Lưu trữ | dung lượng, phân vùng, USB/SD, mount/unmount ổ phụ, disk usage; không format root |
| Software Center | danh mục native phổ biến, tìm APT, gói đã cài/cập nhật, mô phỏng dependency/dung lượng trước khi cài/gỡ, tiến trình và lỗi; không tự thêm repo tùy ý |
| Dịch vụ | tự phát hiện systemd units, phân biệt active/enabled, start/stop/restart/enable/disable theo allowlist |
| ASF | trạng thái, start/stop/restart/autostart, link ASF UI; không lộ bot secrets |
| Monitor | timer on/off, chu kỳ có validation, link Google Dashboard |
| Backup | lịch, retention, baseline, chạy ngay, danh sách local/cloud, verify, trạng thái/log; tải archive chỉ qua cơ chế bảo mật |
| Bảo mật | SSH/firewall/users/ports; đọc trước, chỉ cho phép thay đổi an toàn đã kiểm chứng |
| Bảo trì | APT cache, journal retention, failed units, DNS/gateway/connectivity, cập nhật bảo mật, timers, báo cáo/log đã lọc |

## 3. Kiến trúc và giới hạn an toàn
- Backend loopback, ưu tiên Tailscale Serve HTTPS riêng tư (không Funnel); xác minh identity/ACL và chặn truy cập trực tiếp giả mạo header. SSH tunnel là phương án dự phòng. LAN chỉ mở khi có thiết kế xác thực/TLS phù hợp.
- User riêng không root; privileged helper root-owned với action allowlist và kiểm tra tham số chặt chẽ; không shell tùy ý, không sudo wildcard. APT chỉ dùng kho tin cậy, gói được phép, bảo vệ gói hệ thống, hiển thị kế hoạch thay đổi và yêu cầu xác nhận.
- POST cho mutation, CSRF, kiểm tra origin/session, xác nhận thao tác nguy hiểm, audit log không chứa secrets. Tác vụ dài có job status, khóa chống đồng thời (APT/backup), giới hạn output.
- Không tắt SSH/Tailscale/network đang phục vụ quản trị từ xa; không flash eMMC, bootloader, DTB, format root. Kernel/OS upgrade chỉ đọc hoặc defer cho đến khi có quy trình recovery riêng. Không tự mở port router.
- Dùng systemctl, journalctl, apt/dpkg, hostnamectl, timedatectl, network backend thực tế, /proc và /sys; chỉ dùng armbian-config command ID/API nếu phiên bản thực tế hỗ trợ. Không giả định menu tương tác có API ổn định.
- Cấu trúc dự kiến: control-panel/{server.py,services.py,settings.py,backup.py,static/,systemd/,install.sh,tests/}; backup/{backup.sh,install.sh,systemd/}. Tách module theo chức năng, mã nguồn Monitor nằm trong monitor/; giữ nguyên đường dẫn runtime /opt/tx3-asf-monitor và các unit hiện hành.

### Tailscale Manager — phạm vi đã chốt
- Tích hợp trong module Mạng: trạng thái, IP/hostname, peers, direct/relay, ping theo yêu cầu, SSH, subnet và Serve; link Web Client/Admin Console/ASF/router. Tận dụng App Monitor cho tài nguyên; không thêm daemon hoặc polling nền liên tục.
- Dành HTTPS 443 cho panel, giữ ASF TLS-terminated TCP 8443 và Web Client 5252. Panel cần auth/CSRF riêng theo mục 3; không suy diễn cơ chế ASF là đủ an toàn cho panel. Không Funnel, không mở port router, không thay đổi ACL đã nghiệm thu.
- Không tái triển khai chức năng quản trị có sẵn. Restart Tailscale từ panel chỉ xem xét khi có đường cứu hộ và xác nhận; không làm mất kết nối quản trị.

## 4. Roadmap / checklist
| ID | Công việc | Trạng thái | Gate |
|---|---|---|---|
| TX3-00 | Kiểm kê hệ thống theo SYSTEM-CHECK.md | IN PROGRESS (Tailscale PASS) | Có output thực tế, không secrets |
| TX3-01 | Backup V2, installer, lịch tháng, baseline/retention | DONE — nghiệm thu trên TX3 | Timer, ASF/Monitor, sync/verify, baseline, retention và trạng thái lỗi thực tế |
| TX3-02 | Core backend, auth, privileged helper, job/audit | DONE — nghiệm thu trên TX3 | Unauthorized/CSRF/injection bị chặn; không root web |
| TX3-03 | Dashboard tài nguyên responsive | Owner đăng nhập và xem dashboard trên S25; còn đối chiếu TX3/desktop | Số đo đối chiếu Linux; desktop/mobile |
| TX3-04 | Quản lý systemd | Có inventory và allowlist ASF/Monitor; chờ UAT | Active/enabled đúng; protected units không bị tắt |
| TX3-05 | Cấu hình Armbian/mạng/phần cứng/lưu trữ | Có hostname/timezone/NTP và inventory; còn rollback mạng và thao tác thiết bị | Capability detection; rollback mạng; unsupported ẩn/disable |
| TX3-06 | Software Center | Có APT plan/cài/gỡ theo allowlist; còn UAT APT trên TX3 | APT simulation, lock, install/remove gói thử an toàn, bảo vệ dependency |
| TX3-07 | ASF/Monitor/Backup integration | Có ASF/Monitor và tác vụ Backup V2; còn lịch Monitor và các liên kết | Không thay đổi config/secret ngoài ý muốn; lịch và trạng thái đúng |
| TX3-08 | Maintenance/logs | Có journal và unit lỗi; còn phần chẩn đoán mở rộng | Redaction, giới hạn log, xác nhận cleanup |
| TX3-09 | Installer/uninstaller, tối ưu, UAT, docs/release | Có một bộ cài/gỡ; còn kiểm thử rollback, reboot và release trên TX3 | Cài lại idempotent; gỡ panel không ảnh hưởng dịch vụ; reboot/remote/mobile/RAM thực tế |

Có thể song song phần UI và backend sau khi TX3-00 xác định capability. Không đánh dấu DONE chỉ dựa trên mã nguồn: ghi commit, test, kết quả và giới hạn vào bảng/checkpoint. Ưu tiên test theo phạm vi thay đổi; không chạy build/deploy không cần thiết. Phiên bản release đề xuất v1.1.0, chưa chốt.

## 5. Tiêu chí nghiệm thu chung
- ASF tiếp tục farm, monitor gửi Google Sheets, backup chạy độc lập khi panel dừng.
- Truy cập Windows/Android qua Tailscale; Tailscale SSH hoạt động; giữ OpenSSH LAN làm đường cứu hộ; không public Internet.
- UI compact, trạng thái thật, lỗi dễ hiểu, không báo thành công trước khi job hoàn tất.
- Đo RAM khi idle/active và CPU; không coi ước tính là số đo.
- Kiểm thử mất kết nối, lỗi APT/Rclone, restart/reboot và rollback; không thực hiện thao tác phá hủy để thử.
- Cập nhật tài liệu từng module và ghi rõ việc chưa nghiệm thu.

## 6. Checkpoint
2026-12-02: lập kế hoạch từ yêu cầu chủ thiết bị. Chưa có code Control Panel, chưa đổi timer backup, chưa xác minh lỗi SSH Tailscale. Bước tiếp theo: TX3-00, sau đó TX3-01 và core. Xem [kiểm kê hệ thống](SYSTEM-CHECK.md).

2026-12-02: Tailscale baseline và owner UAT 4/4 PASS, xem SYSTEM-CHECK.md mục 6 (commit e071b8c). TX3-00 còn kiểm kê OS/capabilities, network backend/firewall, units/timers và script backup thực tế. Tiếp theo hoàn tất các mục còn thiếu, rồi TX3-01 (lịch tháng, retention/verify/restore) và TX3-02. Không đổi timer hoặc triển khai panel lên thiết bị trước gate tương ứng. Không lặp lại Tailscale UAT nếu cấu hình không đổi.

2026-12-02: **TX3-01 DONE**. Owner triển khai Backup V2 từ commit `db952733335c40f24d59f2cf90df3143048628dc`. Targeted tests PASS 10/10 trên cloud và TX3. Timer tháng, sync/verify, baseline, retention và trạng thái service thực tế đều PASS. TX3 dùng Rclone Crypt với OAuth client riêng và scope `drive.file` sau lỗi quota của client mặc định. [Bằng chứng nghiệm thu](SYSTEM-CHECK.md#11-backup-v2--tx3-01).

2026-12-02: **TX3-02 DONE**. Owner triển khai và nghiệm thu Control Panel Core từ commit `69ed6fb19e4c694e8b9ff76481598a0847474d1d`. Kiểm thử targeted PASS 4/4. API, helper, tiến trình không root, RAM trên TX3 và đường truy cập SSH tunnel từ S25 đều đã kiểm tra. [Bằng chứng nghiệm thu](SYSTEM-CHECK.md#12-control-panel-core--tx3-02).

2026-12-02: **TX3-03 — Dashboard tài nguyên responsive**. Đã có dashboard VI/EN, API số liệu Linux chỉ đọc sau xác thực và bố cục 1/2/3 cột. Kiểm thử targeted PASS 7/7; Chromium headless kiểm tra đăng nhập, đăng xuất, tiếp tục session, đối chiếu RAM/dung lượng/uptime với Linux và bố cục 390/768/1440 px. Còn cài và đối chiếu số liệu trên TX3, thử từ S25 và desktop qua SSH tunnel. [Hướng dẫn](README.md#dashboard).

2026-12-02: Owner xác nhận đăng nhập và xem dashboard trên S25. Bản tích hợp bổ sung Cài đặt và thao tác quản trị giới hạn cho TX3-04 đến TX3-09 trong một gói. Targeted tests PASS 11/11, Chromium PASS cho điều hướng Cài đặt, APT plan giả lập và journal job. Chờ cài, đối chiếu và nghiệm thu chung trên TX3. Xem [phạm vi còn mở](README.md#cài-đặt).

2026-12-02: Điều chỉnh giao diện theo phản hồi owner. Mạng/Tailscale và lưu trữ/phần cứng nằm ở Tổng quan. Cài đặt có kết quả theo thẻ và nhãn trạng thái. Bổ sung kiểm tra và cài GitHub Release đã ký bằng khóa owner. Chờ repo public, bản phát hành có chữ ký và nghiệm thu cập nhật trên TX3.
