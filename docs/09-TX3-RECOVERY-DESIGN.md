# 09 — Sao lưu hiện trạng và phục hồi TX3 tự động

**Chốt ngày 02/12/2026 (+07). Trạng thái: thiết kế đã duyệt, chưa triển khai.**

Mục tiêu là dựng lại **trạng thái vận hành hiện tại** của TX3 sau khi phải cài lại Armbian. Lấy máy đang chạy làm nguồn kiểm kê. Phần mềm có thể tải lại sẽ được cài từ nguồn online. Snapshot lưu dữ liệu quan trọng, cấu hình và các khóa cần để phục hồi. Sau khi Armbian đã boot và owner đưa `rclone.conf` vào máy, owner chạy một lệnh, phần còn lại thực hiện tự động trên TX3.

## Hiện trạng đã có bằng chứng

- Bản kiểm kê owner gửi ngày 02/12 báo Armbian 26.11.4 Bookworm, ARM64. Dưới `/opt` có ASF, Monitor, Backup V2 và Control Panel. Phiên bản panel trên máy là `panel-v1.1.5`; Rclone `1.60.1+dfsg-2+b5`; Tailscale `1.104.7`.
- `asf.service`, `tx3-asf-monitor.timer`, `tx3-backup.timer`, `tx3-panel.service` và `tailscaled.service` đều được đánh dấu `enabled` trong bản kiểm kê. Danh sách còn có OpenVPN, vnStat, cron và rc-local; cần kiểm tra có cấu hình hay dữ liệu riêng hữu ích hay chỉ là unit có sẵn.
- Repo có mã và unit của Monitor, Backup V2, Control Panel. Panel có GitHub Release đã ký. ASF dùng bản ARM64 ổn định tương thích từ nguồn chính thức khi phục hồi; owner không yêu cầu chốt phiên bản ASF hiện chạy. Tránh chạy `ArchiSteamFarm --version` trên máy đang farm vì binary này đã thử khởi chạy thêm tiến trình trong lần kiểm kê.
- Backup V2 đã được nghiệm thu với Rclone Crypt, lịch ngày 1 hằng tháng lúc 03:00 giờ TX3 và `Persistent=true`. Baseline là `tx3-2026-12-02_030000.tar.gz`. Chính sách đã nghiệm thu là baseline + 2 bản local, baseline + 3 bản cloud; lỗi upload/verify phải giữ archive và chặn prune.
- Backup hiện lấy cả một số thư mục mã. Cấu hình riêng của Control Panel chưa nằm trong danh sách lấy. Phiên này không đọc nội dung bí mật, không xác minh mã đang cài bằng checksum và không truy cập được TX3 trực tiếp qua SSH từ cloud.

Xem [script Backup V2](../backup/backup.sh), [hồ sơ nghiệm thu](../control-panel/SYSTEM-CHECK.md) và [phục hồi hiện hành](07-RECOVERY.md).

## Phạm vi dữ liệu và nguồn cài

| Thành phần | Cài lại từ | Giữ trong snapshot |
|---|---|---|
| ASF | ASF Linux ARM64 chính thức, bản ổn định tương thích | Cấu hình chung/bot và thông tin xác thực Steam cần thiết. Xác định đúng file trên TX3 mà không xuất nội dung. Bỏ binary, log, cache và lịch sử farm. |
| Monitor | Repo và installer | Cấu hình, khóa kết nối và hàng đợi chưa gửi nếu cần. Bỏ mã tải lại được, log và file tạm sau khi đối chiếu mã trên TX3. |
| Backup V2 | Repo và installer | Tùy chỉnh unit và lịch, cấu hình triển khai cần giữ. Baseline là archive riêng được bảo vệ. |
| Control Panel | Release đã ký | Mật khẩu đã băm, cấu hình HTTPS LAN, khóa công khai xác minh Release. Khi chọn giữ chứng chỉ cũ, lưu CA, khóa riêng CA và dữ liệu TLS cần thiết để phục hồi cùng danh tính. |
| APT, Tailscale và dịch vụ bổ sung | Kho chính thức hoặc nguồn được đăng ký | Chỉ cấu hình/state riêng có ích. Tailscale có thể cần đăng nhập lại. Xác minh OpenVPN, vnStat, cron và rc-local trước khi đưa dữ liệu riêng vào danh sách. |

- Bản kê cho mỗi thành phần cần có nguồn cài, phiên bản hoặc chính sách chọn bản, đường dẫn dữ liệu bắt buộc/tùy chọn, chủ sở hữu/quyền, tên unit và thứ tự phục hồi. Lưu bản kê cùng mỗi snapshot. Danh sách `apt-mark showmanual` là bằng chứng đối chiếu, vì nó chứa cả gói nền. Danh sách cài lại chỉ chọn ứng dụng và gói bổ sung đã xác định.
- Mã tự viết chỉ có trên máy phải được đối chiếu và đưa vào nguồn lưu trữ đã loại bí mật trước khi bỏ khỏi archive. Nếu một thành phần chưa có nguồn cài lại đáng tin cậy, giữ phần tối thiểu không thể tải lại hoặc ghi rõ là còn thiếu trong báo cáo.
- Lưu lịch systemd timer, cron do owner cấu hình, drop-in và trạng thái tự khởi động. Phân biệt `enabled` bền vững với `enabled-runtime`, `static`, `masked` và việc dịch vụ đang chạy tạm thời. Phục hồi lịch và lựa chọn tự khởi động sau khi nạp cấu hình.
- `rclone.conf` lưu **riêng** trong thư mục Google Drive riêng tư ngoài `backupcrypt:`, dưới dạng file gốc theo lựa chọn owner, để có thể tải trước khi mở Crypt. Kiểm tra quyền chia sẻ, xác minh bản trên Drive và giữ bản phục hồi tốt khi cập nhật thất bại. File chứa token Drive và thông tin mở Crypt; không đưa vào GitHub hoặc log. Các khóa ứng dụng khác nằm trong snapshot cloud mã hóa. Archive local cần thư mục/quyền chỉ root đọc. Khóa ký Release riêng vẫn ở nơi ký, không đưa lên TX3.

## Vận hành tự động trên TX3

1. Dùng timer Backup V2 đang có cho lần chạy định kỳ. Thiết kế thêm cơ chế yêu cầu snapshot sau khi bộ cài hoặc Control Panel hoàn thành một thay đổi quan trọng, tận dụng systemd oneshot/khóa hiện có, tránh chạy trùng.
2. Mỗi lượt cập nhật bản kê, lấy dữ liệu theo danh sách cho phép, bỏ cache/log/file tạm và ghi thời điểm. Dịch vụ cài tay chưa có quy tắc được đưa vào báo cáo để owner bổ sung.
3. Tải lên Crypt và xác minh nội dung. Đánh dấu snapshot dùng được để phục hồi khi kiểm tra thành công. Giữ bảo vệ baseline và thứ tự an toàn upload → verify → prune của V2.
4. Cập nhật bản riêng của `rclone.conf` khi nội dung thay đổi. Theo dõi kết quả riêng với snapshot. Trường hợp Drive giới hạn quyền hoặc token hết hiệu lực, giữ các bản tốt và báo bước cần owner xử lý.
5. Khi tích hợp Control Panel, ưu tiên hiện thời điểm snapshot đã xác minh gần nhất, trạng thái file phục hồi Rclone và lỗi cần xử lý. Các thao tác tay dành cho sự cố hoặc phục hồi.

## Phục hồi bằng một lệnh

**Điều kiện đầu vào:** Armbian tương thích đã boot, có quyền sudo, nguồn tải online truy cập được và owner đã đặt `rclone.conf` tải từ Drive riêng lên TX3. Việc cài/boot Armbian và lấy file riêng nằm trước lệnh phục hồi. Không cần cài lại máy để chuẩn bị bộ phục hồi hiện trạng.

Trình phục hồi chạy trên TX3 theo thứ tự:

1. Kiểm tra kiến trúc, dung lượng, quyền và phiên bản schema. Cài Rclone tối thiểu, đặt `rclone.conf` đúng đường dẫn với quyền `0600`, rồi thử đọc remote Crypt.
2. Chọn snapshot đã xác minh gần nhất, hoặc snapshot owner đã chỉ định. Tải và kiểm checksum/danh sách file, giải nén ở staging và xác định điểm đến theo quy tắc đã đăng ký. Lấy baseline cố định khi cần khởi động lại Backup V2.
3. Cài ứng dụng từ nguồn tin cậy theo bản kê. Khôi phục dữ liệu với đúng quyền, tài khoản chạy service và `StateDirectory`. Giữ đường quản trị hiện có cho tới khi xác minh mạng mới. Nếu OAuth, Steam Guard hoặc Tailscale cần cấp quyền lại, báo rõ bước đó.
4. Áp lại lịch và trạng thái tự khởi động. Xác minh ASF, Monitor, Panel, quyền truy cập và kho Crypt trước khi bật lịch backup. In báo cáo các bước hoàn thành, thất bại và có thể chạy lại.

**Nghiệm thu:** kiểm thử bằng dữ liệu giả lập cho snapshot lỗi, ứng dụng không còn nguồn tải, Rclone không truy cập được và chạy lại sau lỗi. Kiểm kê và xác minh gói phục hồi trên TX3 hiện tại khi có quyền truy cập. Việc kiểm thử khôi phục lên ổ thử có thể thực hiện sau nếu owner muốn; không ghi lên eMMC đang dùng chỉ để thử. Chỉ báo phục hồi đầu cuối đã PASS khi có bằng chứng tương ứng.
