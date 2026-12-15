# Personal Hub v2.1 — Google Apps Script

Personal Hub có bốn trang trong cùng Web App. Tổng quan hiển thị các dịch vụ TX3, lưu lượng CR8806 và thời gian Timer Lock. Chọn TX3, Timer Lock hoặc CR8806 để xem bảng chi tiết và biểu đồ cuối trang.

## Cài đặt

1. Tạo project mới tại https://script.google.com/ bằng tài khoản có quyền đọc hai Google Sheets.
2. Xóa Code.gs mặc định. Sao chép năm file trong [apps/](apps/): Config.gs, TX3Detail.gs, CR8806Detail.gs, TimerLock.gs (Script), Hub.html (HTML).
3. Project Settings: timezone Asia/Ho_Chi_Minh. Script Properties:
   - OWNER_EMAIL: email Google chủ sở hữu.
   - TX3_SHEET_ID, CR8806_SHEET_ID: ID hai Google Sheets (giữa /d/ và /edit).
   - CR8806_TRAFFIC_TIME_ZONE: sao chép TRAFFIC_TIME_ZONE từ project router nếu có.
   - CR8806_BASELINE_SHEET_ID: sao chép BASELINE_SHEET_ID nếu có; nếu không, sao chép BASELINE_DAYS sang CR8806_BASELINE_DAYS nếu có.
4. Deploy > New deployment > Web app; Execute as Me; Who has access Only myself. Cấp quyền Sheets. Nếu thiếu quyền, chạy hàm kiểm tra mở bảng từ editor để cấp quyền trước khi deploy. Không bỏ kiểm tra OWNER_EMAIL.
5. Mở URL /exec. Đối chiếu dữ liệu với dashboard cũ.
6. Cập nhật: Deploy > Manage deployments > Edit > New version > Deploy. Giữ URL và Script Properties.

## Timer Lock

Nếu đã có Personal Hub, cập nhật `Config.gs`, `Hub.html` và thêm `TimerLock.gs` trong cùng project. Giữ nguyên các tệp TX3 và router. Thêm các Script Properties cần dùng rồi triển khai phiên bản mới theo bước 6.

| Thuộc tính | Giá trị |
| --- | --- |
| `TIMERLOCK_SHEET_ID` | ID Google Sheet chứa các trang `Errors` và `Usage` của bộ nhận báo cáo Timer Lock |
| `TIMERLOCK_URL` | Tùy chọn. URL HTTPS của trang quản trị do Tailscale Serve cung cấp, gồm cổng nếu có |
| `TIMERLOCK_ENABLED` | Đặt `false` để ẩn mục và chặn đọc dữ liệu |

Nếu chưa có bảng, cài [bộ nhận báo cáo của Remote Timer Lock](https://github.com/blamag999/remote-timer-lock/tree/work/google) theo [hướng dẫn](https://github.com/blamag999/remote-timer-lock/blob/work/README.md#báo-cáo-lỗi-qua-google-apps-script-tùy-chọn) trong **project Apps Script riêng**. Server gửi tới URL của bộ nhận. Giữ Personal Hub ở chế độ **Only myself**, không chép khóa HMAC hay mã nhận POST vào Hub. Tài khoản chủ Hub cần quyền đọc bảng.

Mục Timer Lock xuất hiện khi có ID bảng hoặc URL quản trị. Hub đọc tối đa 100 báo cáo gần nhất mỗi hai phút khi trang hiển thị. Chọn tên thiết bị để lọc. Mở Báo cáo lỗi để tải chi tiết. Lỗi mạng và dòng thử bị ẩn. Dấu đỏ chỉ sự cố nghiêm trọng nhận trong 24 giờ qua. Giờ hiển thị theo Việt Nam. Nút mở trang quản trị dùng trình duyệt trên máy đang truy cập Hub, máy này cần kết nối Tailscale và có quyền truy cập TX3.

**Thời gian sử dụng** mặc định tổng hợp hôm nay theo từng máy. Chọn **Từng lượt** để xem lượt mới nhất của mỗi máy. Lọc theo thiết bị, chọn lượt để xem tổng và thời gian theo từng ứng dụng. Thời điểm trong danh sách là lúc server cập nhật lượt. Các lệnh từ xa có thêm mã lệnh và số phút cấp nếu còn trong lịch sử. Hub đánh dấu khi số liệu cũ vượt số phút cấp. Chọn ngày để xem các lượt cập nhật ngày đó. Khi bỏ trống ngày, mỗi máy hiển thị các lượt của ngày gần nhất có dữ liệu.

Chọn **Ngày**, **Tháng** hoặc **Năm** rồi chọn một ngày thuộc kỳ cần xem, hoặc để trống để xem kỳ hiện tại. Bảng hiển thị tổng từng máy và thời gian từng ứng dụng, giảm dần theo thời lượng. Mỗi cột là một thiết bị. Cuộn ngang trên điện thoại để xem các máy còn lại. Mỗi phần tăng được tính vào ngày đồng bộ theo giờ Việt Nam, kể cả khi gửi muộn. Lượt cũ chưa có cột K được tính theo ngày cập nhật cuối.

Bảng hôm nay tính số lượt có thời gian sử dụng được ghi nhận. Các lượt cùng máy và cùng mã lệnh chỉ cộng phút cấp một lần trong ngày. Nếu thiếu phút cấp, hiển thị dấu gạch ngang. Lịch sử mở khóa theo ngày cập nhật cuối, thời lượng là tổng cả lượt.

Ba biểu đồ Timer Lock dùng chung kỳ 7 hoặc 30 ngày kết thúc vào ngày đã chọn, tháng hoặc năm chứa ngày đó. Mặc định dùng hôm nay theo giờ Việt Nam. Cột nhóm so sánh thiết bị, cột chồng xếp 5 ứng dụng dùng nhiều nhất sau khi lọc máy và gộp phần còn lại vào Khác. Ngay dưới cột nhóm, thanh ngang xếp chồng hiển thị tối đa 7 ứng dụng có tổng thời gian cao nhất trên tất cả máy. Mỗi máy giữ cùng màu trên hai biểu đồ và Tổng quan. Xu hướng ứng dụng nằm cuối trang. Chỉ biểu đồ xu hướng lọc theo máy. Màu nhận diện ứng dụng dựa vào tên, dùng màu tự động nếu chưa nhận diện. Biểu đồ tính theo phút. Ngày không ghi nhận được dữ liệu để trống.

Dùng server Timer Lock 2.2.3 trở lên. Cập nhật bộ nhận `Code.gs` để ghi cột K theo ngày và cột L tên máy trong `Usage`, cột I tên máy trong `Errors`. Hub ưu tiên tên theo mã máy trong trang Devices nếu có, rồi đến tên mới nhất trong Usage và Errors. Tên này áp dụng cả cho dữ liệu cũ. Đồng bộ danh sách từ TX3 không cần thiết bị đang trực tuyến. Máy chưa có tên hiển thị nhãn tạm theo số thứ tự. Trình duyệt nhận khóa băm để lọc thay cho mã thiết bị. Triển khai lại `Config.gs`, `TimerLock.gs` và `Hub.html` trong Personal Hub. Chỉ `Errors` giới hạn 100 báo cáo. Lịch sử `Usage` không tự xóa và chịu giới hạn của Google Sheets. Không thể phục hồi lượt đã bị ghi đè. Tên ứng dụng là dữ liệu riêng tư, chỉ cấp quyền đọc cho tài khoản cần dùng.

Kiểm thử cục bộ từ thư mục gốc bằng `node dashboard/tests/timerlock.cjs`. Dữ liệu mô phỏng bao gồm kiểm tra quyền chủ sở hữu, giới hạn 100 báo cáo và bộ lọc thiết bị.

## Cấu trúc và mở rộng

- Config.gs: xác thực, doGet, HUB_MODULES, hubModules, hubData.
- TX3Detail.gs: đọc HISTORY/DAILY, ASF và tài nguyên TX3.
- CR8806Detail.gs: đọc dữ liệu router, lưu lượng, tài nguyên và kết nối.
- TimerLock.gs: đọc báo cáo Android và Windows từ trang Errors.
- Hub.html: giao diện chung, renderer, biểu đồ, sidebar, theme và polling.

Thêm nguồn bằng adapter chỉ đọc, đăng ký id/name/interval/read trong HUB_MODULES, thêm renderer trong Hub.html và cấu hình Script Properties. Không thêm doGet/doPost. Tắt module bằng ID viết hoa + _ENABLED=false.

TX3/ASF cập nhật 60 giây, CR8806 5 phút; dừng polling khi tab ẩn. Lưu lượng eth0 TX3 giữ trong dữ liệu, không hiển thị. Chỉ làm mới trang đang xem. Tổng quan cần dữ liệu của tất cả hệ thống.

## Cập nhật giao diện Hub

Hub là Google Apps Script độc lập, không nằm trong gói OTA Control Panel. Với cập nhật giao diện khi đã có đủ bốn trang **Tổng quan, TX3, Timer Lock, CR8806**, chỉ thay file HTML `Hub` trong project Apps Script hiện tại (nếu nâng cấp từ bản hai trang cũ, cập nhật thêm `Config.gs`, thêm `TimerLock.gs` và Script Properties theo mục Timer Lock ở trên); giữ nguyên các file module TX3/CR8806, Script Properties hiện có và quyền truy cập. Sau đó vào **Deploy → Manage deployments → Edit → Version → New version → Deploy**. Giữ URL `/exec`, tải lại, xác nhận đủ bốn trang và xem trạng thái từng nguồn ở cuối sidebar.

## Bảo toàn hệ thống

Không thay đổi collector, URL ingest, Google Sheets hoặc token. Dashboard TX3 độc lập tại [monitor/apps/dashboard](../monitor/apps/dashboard/) được giữ để phục hồi/cài đặt độc lập; mã CR8806 gốc tại https://github.com/blamag999/xmir-patcher/tree/main/google_dashboard. Bản sao legacy và file Hub v1 không còn dùng đã được bỏ khỏi cây main; vẫn có trong lịch sử Git. Không xóa deployment cũ tự động.

Giao diện v2.1 đã được chủ sở hữu chấp nhận; chưa có báo cáo nghiệm thu đầy đủ từng chỉ số lịch sử. Không thêm database hay trigger.
