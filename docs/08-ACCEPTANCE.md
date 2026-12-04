# Checklist vận hành TX3

Sau cài đặt, cập nhật hoặc phục hồi:

- Mở được SSH và Control Panel qua HTTPS. Xác minh PAM, đăng xuất và phiên bản đang chạy.
- Kiểm tra `systemctl --failed`, thẻ Dịch vụ và timer Monitor/backup. Timer chờ lịch có thể đi cùng service oneshot đang `inactive`.
- Xác nhận Personal Hub có mẫu mới và ASF có dữ liệu đúng thiết bị.
- Kiểm tra AdGuard Home trả lời DNS từ router và từ TX3 nếu đã cấp quyền cho TX3.
- Xác minh archive local/cloud, baseline và khả năng kiểm tra snapshot bằng `--verify-only`. Dùng `--stage-only` trước khi phục hồi.
- Xem phiên bản rollback trong Control Panel. Chạy thử rollback trên máy thử nghiệm hoặc trong đợt bảo trì đã chuẩn bị.

[Cập nhật và rollback](CENTRALIZED-UPDATE.md) · [Recovery](07-RECOVERY.md)
