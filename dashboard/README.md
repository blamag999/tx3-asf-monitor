# Personal Hub v2.1 — Google Apps Script

Dashboard một trang: Tổng quan và Biểu đồ. Giao diện đã được chủ sở hữu chấp nhận tại commit a522df9.

## Cài đặt

1. Tạo project mới tại https://script.google.com/ bằng tài khoản có quyền đọc hai Google Sheets.
2. Xóa Code.gs mặc định. Sao chép đúng bốn file trong [apps/](apps/): Config.gs, TX3Detail.gs, CR8806Detail.gs (Script), Hub.html (HTML).
3. Project Settings: timezone Asia/Ho_Chi_Minh. Script Properties:
   - OWNER_EMAIL: email Google chủ sở hữu.
   - TX3_SHEET_ID, CR8806_SHEET_ID: ID hai Google Sheets (giữa /d/ và /edit).
   - CR8806_TRAFFIC_TIME_ZONE: sao chép TRAFFIC_TIME_ZONE từ project router nếu có.
   - CR8806_BASELINE_SHEET_ID: sao chép BASELINE_SHEET_ID nếu có; nếu không, sao chép BASELINE_DAYS sang CR8806_BASELINE_DAYS nếu có.
4. Deploy > New deployment > Web app; Execute as Me; Who has access Only myself. Cấp quyền Sheets. Nếu thiếu quyền, chạy hàm kiểm tra mở bảng từ editor để cấp quyền trước khi deploy. Không bỏ kiểm tra OWNER_EMAIL.
5. Mở URL /exec. Đối chiếu dữ liệu với dashboard cũ.
6. Cập nhật: Deploy > Manage deployments > Edit > New version > Deploy. Giữ URL và Script Properties.

## Cấu trúc và mở rộng

- Config.gs: xác thực, doGet, HUB_MODULES, hubModules, hubData.
- TX3Detail.gs: đọc HISTORY/DAILY, ASF và tài nguyên TX3.
- CR8806Detail.gs: đọc dữ liệu router, lưu lượng, tài nguyên và kết nối.
- Hub.html: giao diện chung, renderer, biểu đồ, sidebar, theme và polling.

Thêm nguồn bằng adapter chỉ đọc, đăng ký id/name/interval/read trong HUB_MODULES, thêm renderer trong Hub.html và cấu hình Script Properties. Không thêm doGet/doPost. Tắt module bằng ID viết hoa + _ENABLED=false.

TX3/ASF cập nhật 60 giây, CR8806 5 phút; dừng polling khi tab ẩn. Lưu lượng eth0 TX3 giữ trong dữ liệu, không hiển thị. Biểu đồ nằm riêng, mặc định thu gọn.

## Cập nhật giao diện Hub

Hub là Google Apps Script độc lập, không nằm trong gói OTA Control Panel. **Lưu ý:** `main` hiện chứa giao diện Hub hai trang cũ. Nếu Hub đang dùng có bốn trang **Tổng quan, TX3, Timer Lock, CR8806**, không thay toàn bộ bằng `Hub.html` từ `main`; dùng [Hub.html của nhánh bốn trang](https://github.com/blamag999/tx3-asf-monitor/blob/work/timer-lock-hub/dashboard/apps/Hub.html). Với cập nhật giao diện, chỉ thay file HTML `Hub` trong project Apps Script hiện tại; giữ nguyên `Config.gs`, các file module, Script Properties và quyền truy cập. Sau đó vào **Deploy → Manage deployments → Edit → Version → New version → Deploy**. Giữ URL `/exec`, tải lại và xác nhận đủ bốn trang; trạng thái nguồn dữ liệu phải phân biệt lần tải thành công với lần thử gần nhất bị lỗi.

## Bảo toàn hệ thống

Không thay đổi collector, URL ingest, Google Sheets hoặc token. Dashboard TX3 độc lập tại [monitor/apps/dashboard](../monitor/apps/dashboard/) được giữ để phục hồi/cài đặt độc lập; mã CR8806 gốc tại https://github.com/blamag999/xmir-patcher/tree/main/google_dashboard. Bản sao legacy và file Hub v1 không còn dùng đã được bỏ khỏi cây main; vẫn có trong lịch sử Git. Không xóa deployment cũ tự động.

Giao diện v2.1 đã được chủ sở hữu chấp nhận; chưa có báo cáo nghiệm thu đầy đủ từng chỉ số lịch sử. Không thêm database hay trigger.
