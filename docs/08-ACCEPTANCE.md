# Checklist vận hành TX3

Sau cài đặt, cập nhật hoặc phục hồi:

- Mở được SSH và Control Panel qua HTTPS. Xác minh PAM, đăng xuất và phiên bản đang chạy.
- Kiểm tra `systemctl --failed`, thẻ Dịch vụ và timer Monitor/backup. Timer chờ lịch có thể đi cùng service oneshot đang `inactive`.
- Xác nhận Personal Hub có mẫu mới và ASF có dữ liệu đúng thiết bị.
- Kiểm tra AdGuard Home trả lời DNS từ router và từ TX3 nếu đã cấp quyền cho TX3.
- Xác minh archive local/cloud, baseline và khả năng kiểm tra snapshot bằng `--verify-only`. Dùng `--stage-only` trước khi phục hồi.
- Xem phiên bản rollback trong Control Panel. Chạy thử rollback trên máy thử nghiệm hoặc trong đợt bảo trì đã chuẩn bị.

[Cập nhật và rollback](CENTRALIZED-UPDATE.md) · [Recovery](07-RECOVERY.md)

## Nghiệm thu tối ưu hệ thống trước đây

Ghi nhận trên TX3 Mini S905W. Các số liệu là phép đo tại từng lần nghiệm thu, không phải số đo mới hoặc cam kết cho mọi lần khởi động.

| Hạng mục | Kết quả đã ghi nhận |
|---|---|
| CPUFreq | Chuyển sang script sysfs với `scpi-cpufreq` policy0, governor `schedutil` và giới hạn 100–1200 MHz. Sau reboot, dịch vụ thoát mã 0, dùng 42 ms CPU, rời chuỗi khởi động quan trọng và không có unit lỗi. 42 ms là thời gian CPU, không phải thời gian thực thi theo đồng hồ. |
| Journal | Xác minh symlink NoCoW được đặt thủ công trên ext4. Journal còn 17,4 MiB sau khi dọn thủ công. Lần chốt chưa xác nhận cảnh báo đã biến mất sau reboot. Cấu hình journal lưu lâu dài 20M/10M, có nén và tắt RAMLog được ghi riêng trong đặc tả. |
| Wi-Fi/Bluetooth | Thử trực tiếp qua Ethernet. Sau khi tắt Wi-Fi và chặn Bluetooth, cả hai vẫn bị chặn sau reboot, không còn timeout P2P và không có unit lỗi. |
| Thời gian khởi động | Mốc ban đầu **77,043 giây**. Lần đo sau sửa CPUFreq là **34,463 giây**. Trong lượt thử radio, tổng thời gian giảm **37,687 → 27,425 giây**, thời gian chờ NetworkManager giảm **12,308 → 7,763 giây**. Đây là các mốc ở những lần đo khác nhau. |

Nguồn: [ghi chép CPUFreq](https://github.com/blamag999/tx3-asf-monitor/blob/73100f7/docs/TX3-CPUFREQ-FOLLOWUP.md), [chốt Journal](https://github.com/blamag999/tx3-asf-monitor/blob/fd9c6788e99781ea7adac0182495af0e3abdf055/docs/TX3-JOURNAL-CLOSEOUT.md), [nghiệm thu radio](https://github.com/blamag999/tx3-asf-monitor/blob/fd9c6788e99781ea7adac0182495af0e3abdf055/docs/TX3-RADIO-01.md).
