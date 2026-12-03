# Monitor — protocol, metrics và kiểm thử

Cài đặt, Apps Script và cấu hình: [README](README.md). Cập nhật thường lệ qua [Control Panel](../docs/CENTRALIZED-UPDATE.md).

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
