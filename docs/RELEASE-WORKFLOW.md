# Phát hành TX3

1. Tăng `control-panel/VERSION` khi có bản OTA mới. Chạy test liên quan đến thay đổi tại máy local. Kiểm tra systemd và quyền dịch vụ trên TX3 hoặc máy thử nghiệm phù hợp.
2. Đưa commit đã kiểm tra lên `main` rồi chạy workflow `tx3-panel-release.yml`. Với OTA Control Panel, chọn `panel` nếu có Recovery release đang chờ; lựa chọn này tránh workflow tự chuyển sang đóng gói Recovery. Workflow đóng gói, kiểm tra manifest, ký và tạo tag. Khóa ký phải khớp dấu vân tay đã cấu hình.
3. Tải lại gói công bố, kiểm tra chữ ký, checksum và tag trỏ đúng commit. Xác nhận GitHub Latest là bản stable dự kiến và OTA tìm thấy bản này từ phiên bản trước.

Danh mục tệp nằm trong `.github/release-files.txt`. Thay đổi danh mục khi thêm hoặc bỏ tệp khỏi gói. Xem thêm quy tắc chạy test trong [AGENTS.md](../AGENTS.md).
