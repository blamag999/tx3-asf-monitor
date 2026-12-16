# NAS Wake-on-LAN — nghiệm thu thực tế

- Ngày: 2026-12-16
- Hệ thống: NAS OMV 8, Ethernet LAN, IP cấu hình dự án 192.168.31.159.
- Phạm vi: chức năng đánh thức NAS bằng WOL sau shutdown.
- Bằng chứng: người vận hành xác nhận NAS khởi động sau khi gửi lệnh WOL; đồng thời xác nhận chỉ WOL được khi đèn LAN còn sáng sau shutdown.
- Kết quả: **PASS — WOL sau shutdown, với điều kiện LAN còn sáng.**

## Điều kiện vận hành

Duy trì nguồn AC và kết nối Ethernet. Nếu đèn LAN tắt hoàn toàn, trên thiết bị này WOL không hoạt động theo quan sát của người vận hành. Không coi đèn LAN là tiêu chí phổ quát cho các thiết bị khác.

## BIOS

Ảnh BIOS Aptio ban đầu cho thấy LAN Enabled, Low Power Soft Off Disabled, Power-on Source BIOS Controlled, Wake On LAN boot Boot Sequence. Hibernate like Soft Off ban đầu Enabled; đã đề xuất Disabled để thử. Cấu hình BIOS cuối cùng chưa được người vận hành xác nhận đầy đủ, không coi các giá trị đề xuất là cấu hình đã nghiệm thu.

## Chưa nghiệm thu

- WOL sau mất điện AC và cấp điện trở lại.
- Tính bền vững qua nhiều chu kỳ reboot/shutdown và trạng thái ethtool.
- WOL qua giao diện TX3 Control Panel/Tailscale (nguồn gửi lệnh và phiên bản panel chưa được xác nhận rõ).
- SSH shutdown, OTA và các chức năng khác không thuộc kết luận PASS này.

Không có log packet capture hoặc log thiết bị đính kèm; kết quả dựa trên xác nhận vận hành thực tế của chủ thiết bị.
