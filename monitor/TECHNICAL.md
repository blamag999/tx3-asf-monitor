# TX3-ASF-Monitor — hướng dẫn kỹ thuật

> **Mới bắt đầu với TX3 Mini?** Xem [HƯỚNG DẪN TOÀN BỘ TỪ CÀI ARMBIAN ĐẾN BACKUP VÀ PHỤC HỒI](../docs/README.md) (8 chương tiếng Việt). Tài liệu cho người mới; Tài liệu bên dưới là hướng dẫn kỹ thuật riêng cho monitor.

Giám sát Tanix TX3 Mini chạy Armbian/Debian 12 và ASF 6.3.11.7. Mỗi 5 phút, systemd chạy Python một lần để đọc Linux, bộ nhớ của `asf.service` và hai API chỉ đọc tại `127.0.0.1:1242`. Có thể dùng chung một bảng tính cho nhiều thiết bị và nhiều bot.

Các đường dẫn mã nguồn bên dưới tính từ thư mục `monitor/` trên nhánh `main`. Tag lịch sử `v1.0.0` vẫn giữ cấu trúc cũ ở gốc repo.

## Chuẩn bị Google Sheets và Apps Script

1. Tạo bảng tính Google **riêng tư**. Sao chép ID giữa `/d/` và `/edit` trong URL. Đặt múi giờ bảng tính thành GMT+07:00 (Hồ Chí Minh).
2. Tại script.google.com, tạo **hai dự án độc lập** thuộc cùng tài khoản. Trong Project Settings của cả hai, chọn V8 và múi giờ Asia/Ho_Chi_Minh. Thêm Script Property `SHEET_ID` với ID vừa sao chép.
3. Trong dự án **nhận dữ liệu**, chép nguyên văn hai tệp `apps/ingest/Protocol.gs` và `Storage.gs` thành hai tệp script. Sinh khóa riêng cho TX3 bằng lệnh dưới đây trong phiên SSH riêng. Thêm Script Property `KEY_tx3` với toàn bộ chuỗi 64 ký tự vừa sinh. Dùng cùng chuỗi này ở trường `secret` trên TX3.

   ```sh
   python3 -c "import secrets; print(secrets.token_hex(32))"
   ```
4. Chọn hàm `setup`, bấm **Run**, cấp quyền cho bảng tính, trình kích hoạt và gửi email. Kiểm tra bốn trang HISTORY, DAILY, EVENTS, SETTINGS. Trong **Triggers** phải có `maintenance` mỗi giờ và `alerts` mỗi 5 phút.
5. Trong dự án nhận dữ liệu, chọn **Deploy → New deployment → Web app**. Đặt **Execute as = Me**, **Who has access = Anyone** (bao gồm khách chưa đăng nhập). Sao chép URL kết thúc bằng `/exec` vào trường `url` trên TX3. Nếu tổ chức chặn lựa chọn Anyone, collector sẽ không gửi được đến deployment đó. Chữ ký HMAC trong thân POST xác thực thiết bị.
6. Trong dự án **bảng điều khiển**, tạo script `Dashboard.gs` và tệp HTML tên `Index`, chép nội dung từ `apps/dashboard/`. Thêm Script Property `OWNER_EMAIL` là địa chỉ Google chính của chủ sở hữu. Deploy Web app với **Execute as = User accessing the web app**, **Who has access = Only myself**. Mở URL riêng này bằng tài khoản chủ sở hữu và cấp quyền đọc. Dashboard kiểm tra danh tính cho cả trang HTML và mỗi lần lấy số liệu. Giữ cả hai dự án và bảng tính ở chế độ chia sẻ riêng tư.
7. Khi cập nhật mã Google, dùng **Manage deployments → Edit → New version → Deploy** cho từng dự án để giữ URL. Để thêm thiết bị, chọn tên khác (ví dụ `tx3b`), tạo `KEY_tx3b` với khóa mới và chỉnh cấu hình riêng trên máy đó.

## Cài từ Windows PowerShell

Cần OpenSSH, Git và quyền đọc kho riêng tư trên Windows. Alias SSH `tx3` phải trỏ đến tài khoản có sudo trên thiết bị. Có thể thêm đoạn sau vào `$HOME\.ssh\config`, thay tên máy và tài khoản bằng giá trị thực.

```sshconfig
Host tx3
    HostName tx3.local
    User armbian
```

Chạy PowerShell trong thư mục làm việc của bạn. Git sẽ dùng thông tin xác thực GitHub trên Windows. Tệp nén chỉ chứa module Monitor từ commit HEAD đã checkout.

```powershell
git clone --branch main --depth 1 https://github.com/blamag999/tx3-asf-monitor.git
git -C tx3-asf-monitor archive --format=tar.gz --output=../tx3-monitor.tar.gz HEAD:monitor
scp ./tx3-monitor.tar.gz tx3:~/
ssh -t tx3 'mkdir -p ~/tx3-monitor && tar -xzf ~/tx3-monitor.tar.gz -C ~/tx3-monitor && cd ~/tx3-monitor && sudo ./install.sh'
ssh -t tx3 'sudoedit /etc/tx3-asf-monitor/config.json'
```

Giữ `device` là `tx3`, `interface` là `eth0`. Điền URL nhận dữ liệu và khóa đã tạo. Nếu ASF yêu cầu mật khẩu IPC, điền vào `ipc_password` (chỉ gửi tới loopback). Dùng tên hiển thị bot, thiết bị và game phù hợp để xuất hiện trên bảng điều khiển. Bật đồng bộ giờ trên TX3. Script cài có thể chạy lại, giữ cấu hình monitor hiện có và chỉ ghi vào thư mục, unit của monitor. Tệp bí mật thuộc root, quyền 0600. systemd chuyển bản đọc riêng cho tiến trình DynamicUser.

```powershell
ssh -t tx3 'sudo systemctl start tx3-asf-monitor.service && systemctl list-timers tx3-asf-monitor.timer'
ssh -t tx3 'sudo journalctl -u tx3-asf-monitor.service -n 15 --no-pager'
```

Đối chiếu thiết bị và thời điểm trong HISTORY, sau đó mở URL dashboard. Kiểm tra lại sau 5 phút để thấy số byte mạng đầu tiên. Trang cập nhật mỗi 60 giây. Để gỡ monitor và giữ cấu hình cùng hàng đợi:

```powershell
ssh -t tx3 'cd ~/tx3-monitor && sudo ./uninstall.sh'
```

## Đọc dữ liệu và cảnh báo

- CPU là tỷ lệ sử dụng trong cửa sổ 250 ms. RAM dùng bằng tổng trừ MemAvailable. ZRAM là dung lượng swap trên zram. Bộ nhớ ASF lấy từ MemoryCurrent. Cảm biến hoặc API thiếu trả về null; đồ thị ngắt nét khi mất mẫu.
- Hàng đợi và trò chơi đang chạy được hiển thị theo từng bot. Tổng thẻ tính một lần cho mỗi AppID của bot; bản đang chơi được ưu tiên. Thời gian còn lại lấy từ ASF.
- RX/TX là hiệu số byte của eth0. Mẫu đầu tiên, lần khởi động lại hoặc bộ đếm giảm tạo khoảng trống. Tổng ngày/tháng/năm hiện tại tính theo giờ Việt Nam, gồm các khoảng đã đo, quy vào thời điểm cuối khoảng. Số mẫu bên cạnh tổng giúp nhận biết độ phủ. Khi chưa có mẫu hợp lệ, giao diện báo thiếu.
- HISTORY giữ chi tiết theo ngày. Tác vụ mỗi giờ gộp ngày đã kết thúc nằm ngoài cửa sổ 30 ngày vào DAILY theo thiết bị, lưu tổng, số mẫu, min và max cho từng phép đo rồi xóa chi tiết ngày đó. Khi bắt kịp sau gián đoạn, mỗi lượt xử lý một ngày.
- SETTINGS có một hàng cho mỗi thiết bị: `device | email | tempMax | staleMinutes`. Ví dụ nhập `tx3`, địa chỉ email của bạn, `80`, `15` vào bốn ô. Để trống email để tắt cảnh báo; để trống ngưỡng để tắt riêng kiểm tra đó. Ngoài nhiệt độ và mất mẫu, hệ thống theo dõi lỗi ASF IPC. EVENTS lưu thay đổi trạng thái để gửi một lần khi có sự cố và một lần khi phục hồi. Gửi thư phụ thuộc hạn mức MailApp. Nếu tiến trình dừng sau khi gửi và trước khi ghi EVENTS, lần sau có thể gửi lại.
- Chỉ các trường trong danh sách cho phép đi vào gói tin. Mỗi POST ký HMAC-SHA256 trên `device.timestamp.id.base64`. Máy chủ kiểm tra sai lệch giờ tối đa 300 giây, tuổi mẫu và cấu trúc, rồi khóa thao tác tìm/ghi theo ID. Gửi lại mẫu giống hệt nhận cùng xác nhận. Collector lưu hàng đợi tối đa 288 mẫu trong 24 giờ, thử lại tối đa 12 mẫu/lượt. Khi vượt thời gian lưu, lịch sử sẽ có khoảng trống. Mỗi ô ASF giới hạn 49.000 ký tự cho một ảnh chụp tất cả bot trên thiết bị; hàng đợi rất lớn có thể vượt giới hạn này.
- Không lưu phản hồi IPC thô. Cấu hình, ví, SteamID và địa chỉ mạng không thuộc bộ trường thu thập. Không có chức năng điều khiển từ xa.

## Kiểm thử cục bộ

Chạy từ thư mục `monitor/` (`cd monitor` từ gốc kho). Node chỉ dùng để chạy bộ kiểm thử Apps Script mô phỏng; trên TX3 chỉ cần Python 3.11 và systemd.

```sh
python3 -m unittest discover -s tests -v
node tests/ingestion.js
```

Bộ kiểm thử kiểm tra phân tích số liệu, IPC, bộ đếm, chữ ký liên thông Python/JavaScript, chống phát lại và kiểm tra cấu trúc khi ghi. Cần tự đối chiếu HISTORY và dashboard sau khi triển khai để xác nhận kết nối Google Sheets thực tế.
