# Dashboard tập trung TX3 + CR8806

Google Apps Script Web App độc lập, **chỉ đọc**, nằm trong repo TX3. Không triển khai mã trong `modules/cr8806/legacy` vào cùng project Hub.

## Mã nguồn
- `apps/Config.gs`: entrypoint, xác thực chủ sở hữu, danh sách module.
- `apps/TX3.gs`: adapter HISTORY TX3, chỉ đọc.
- `apps/CR8806.gs`: adapter RawSamples CR8806, chỉ đọc.
- `apps/Hub.html`: UI tổng quan, menu đơn giản.
- `modules/tx3/`: tài liệu nguồn TX3. Mã dashboard TX3 hiện có: `../monitor/apps/dashboard/`.
- `modules/cr8806/legacy/`: snapshot mã CR8806 gốc để đối chiếu, bao gồm Code.gs, Dashboard.html, SheetsDashboard.gs và test. Không sao chép vào Apps Script Hub vì chứa `doGet`, `doPost` và thao tác ghi.

## Cài đặt Google Apps Script
1. Tạo **một project Apps Script mới** (không phải 2 project collector đang chạy). Tạo các file Code/Config, TX3, CR8806 dạng Script và Hub dạng HTML, dán nội dung tương ứng từ `apps/` (file `Config.gs` phải đặt tên `Config`; `Hub.html` phải đặt tên `Hub`).
2. Script Properties: `OWNER_EMAIL` là email chủ Google; `TX3_SHEET_ID`, `CR8806_SHEET_ID` là ID hai bảng hiện tại. Script chạy dưới cùng tài khoản có quyền đọc cả hai Sheet. Tuỳ chọn `TX3_ENABLED=false`, `CR8806_ENABLED=false` để tắt module.
3. Deploy Web App: **Execute as: User accessing the web app; Who has access: Only myself**. Truy cập đúng tài khoản chủ, cấp quyền Sheets, đối chiếu kết quả.
4. Nếu môi trường Google của bạn không cho phép email từ `Session.getActiveUser().getEmail()`, ứng dụng sẽ từ chối truy cập (fail closed). Cần xác minh theo deployment thực tế, **không** gỡ kiểm tra owner để chữa lỗi.
5. Giữ nguyên deployment TX3 và CR8806 cũ; không thay URL collector hay Apps Script Ingest. Sau khi nghiệm thu mới chọn Hub làm địa chỉ vào chính.

## Thêm nguồn dữ liệu tương lai
1. Thêm `NEW_SHEET_ID` vào Script Properties; thêm hàm `hubReadNew_(sheetId)` trong `New.gs`. Tuyệt đối không đọc token từ frontend.
2. Thêm một mục `HUB_MODULES` trong Config.gs và một cặp trong ánh xạ reader. Với thiết kế hiện tại, chỉ hỗ trợ các module liệt kê tĩnh trong Config.gs, không nạp plugin từ ngoài. Nếu module không dùng Sheets, adapter sử dụng UrlFetchApp với credential trong Script Properties và chỉ trả JSON đã lọc.
3. Trả object `{updatedAt: <milliseconds | null>, metrics: {cpu,ram,temp,...}, details: { ... }}`. Các trường không có phải là null, không bịa 0. Trạng thái stale dựa trên thời điểm lấy mẫu, không dựa vào thời điểm render.
4. UI chỉ hiển thị metrics đã biết; nếu cần metrics mới, bổ sung tên và đơn vị trong `Hub.html`. Không tạo hệ thống plugin/registry phức tạp.

## Cần nghiệm thu với Google thật
- Kiểm tra cột sheet và metric đơn vị, status stale; đối chiếu từng thiết bị và dashboard cũ.
- Kiểm tra quyền Apps Script, email owner, lỗi sheet ID, trường hợp thiếu dữ liệu, không rò rỉ token.
- Kiểm tra data source lỗi độc lập; người dùng vẫn xem được module còn lại.
- Hiện Hub cung cấp tổng quan và thông số chính, **chưa thay thế toàn bộ các biểu đồ và bộ lọc lịch sử** của dashboard cũ.
- Không đưa legacy CR8806 vào project Hub. Không có thay đổi hệ thống thực tế hoặc deploy Google.
