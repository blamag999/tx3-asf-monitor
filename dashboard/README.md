# Personal Hub — Google Apps Script

Một Web App, ba trang: Tổng quan, TX3 Mini, CR8806. Giữ nguyên collector và Google Sheets gốc. Trang chi tiết tái sử dụng HTML/biểu đồ gốc; adapter CR8806 chỉ đọc, không gọi migration hoặc prune.

## Cài đặt

1. Mở https://script.google.com/ bằng tài khoản có quyền đọc cả hai Google Sheets. Chọn New project, đặt tên Personal Hub.
2. Xóa nội dung Code.gs mặc định (hoặc xóa file). Tạo đúng 5 file Script: Config, TX3, CR8806, TX3Detail, CR8806Detail; 3 file HTML: Hub, TX3Detail, CR8806Detail. Sao chép nội dung tương ứng từ [apps/](apps/). Apps Script cho phép file .gs và .html cùng tên; nếu editor từ chối, đặt tên script TX3Data/CR8806Data, giữ nguyên tên HTML.
3. Project Settings: Time zone Asia/Ho_Chi_Minh. Script properties:
   - OWNER_EMAIL: email Google chủ sở hữu.
   - TX3_SHEET_ID: phần giữa /d/ và /edit trong URL Google Sheets TX3.
   - CR8806_SHEET_ID: ID Google Sheets router.
   - CR8806_TRAFFIC_TIME_ZONE: sao chép TRAFFIC_TIME_ZONE từ project router nếu có.
   - CR8806_BASELINE_SHEET_ID: sao chép BASELINE_SHEET_ID từ project router nếu có. Nếu không có, sao chép BASELINE_DAYS sang CR8806_BASELINE_DAYS nếu có. Các thuộc tính này giữ cờ approximate/needs_review của lịch sử router; không cần token.
4. Deploy > New deployment > Web app. Execute as: User accessing the web app; Who has access: Only myself. Deploy, cấp quyền Google Sheets và mở URL /exec bằng tài khoản chủ. Không mở quyền Anyone. Nếu email Session không có, Hub từ chối truy cập; kiểm tra deployment, không bỏ xác thực.
5. Kiểm tra Tổng quan, TX3 Mini, CR8806. TX3 và tổng quan tự cập nhật mỗi 60 giây khi tab hiện; CR8806 dùng nút Làm mới trang. Đối chiếu số liệu với hai dashboard cũ, bao gồm ngày/tháng/năm, ASF, CPU/RAM/nhiệt độ, lưu lượng, ping, kết nối.
6. Khi sửa code: Deploy > Manage deployments > Edit > New version > Deploy để giữ URL /exec.

Không sao chép file trong modules/cr8806/legacy hoặc monitor/apps/ingest vào Hub. Không thay đổi URL collector. Không cần INGEST_TOKEN, VIEW_TOKEN hay HMAC key.

## Thêm module
- Tạo file adapter .gs chỉ đọc và trả {updatedAt: milliseconds hoặc null, metrics: {...}, details: {...}}.
- Tạo HTML chi tiết nếu cần, thêm `<?!= hubNav ?>` sau body.
- Đăng ký một mục trong HUB_MODULES (Config.gs) với id, name, property, reader (function reference), template, staleSeconds, detail (optional function trả dữ liệu cho initialData). Menu tự tạo. Thêm Script Property ID/credential cần thiết. Không thêm doGet/doPost.
- Có thể tắt module bằng TX3_ENABLED=false hoặc CR8806_ENABLED=false. Module mới theo quy tắc ID viết hoa + _ENABLED.
- Các metric tổng quan mới cần khai báo nhãn/đơn vị trong Hub.html.

## Giới hạn và nghiệm thu
- Đã kiểm tra cú pháp JavaScript 5 file gs và script trong 3 HTML, mock tổng quan: RAM TX3 từ bytes sang %, RAM router, tắt module, từ chối tài khoản khác.
- Chưa chạy trên Google Apps Script thực tế. Cần xác minh schema V4 CR8806, metadata baseline, timezone, quyền truy cập, biểu đồ và navigation. Không tuyên bố đã nghiệm thu runtime.
- Không thêm trigger/cache hay database mới; trang tổng quan đọc mẫu gần nhất, trang chi tiết đọc theo logic dashboard gốc. CR8806 không có lock chung với collector ở project khác, có thể đọc lệch thời điểm khi collector đang cập nhật; làm mới để đối chiếu.
- Giữ hai dashboard cũ cho tới khi xác minh kết quả.

## Personal Hub v2 — một trang

Cập nhật từ v1: thay nội dung **Config.gs, Hub.html, TX3Detail.gs, CR8806Detail.gs**. Giữ nguyên Script Properties và deployment, chọn New version. Các file TX3Detail.html và CR8806Detail.html không còn được gọi; có thể xóa khỏi Apps Script sau khi xác nhận v2. TX3.gs và CR8806.gs cũ cũng không còn được gọi. Chỉ cần bốn file trên cho v2. Không xóa các collector hoặc dashboard gốc.

Sidebar điều hướng trong trang; nền tối mặc định, nền sáng tùy chọn. TX3/ASF cập nhật 60 giây, router 5 phút, dừng polling khi tab ẩn. Lưu lượng eth0 vẫn được tính trong snapshot nhưng không hiển thị. Biểu đồ lưu lượng router theo ngày, không giả lập dữ liệu theo giờ. Các module tương lai đăng ký trong HUB_MODULES và bổ sung renderer trong Hub.html. Chưa kiểm thử browser/Apps Script thật. Các phần cảnh báo tổng hợp, liên kết quản trị và tiến độ ASF theo phần trăm trong mockup chưa có nguồn/cấu hình xác thực nên không hiển thị số liệu giả.
