# TX3 Control Panel

Đăng nhập qua HTTPS bằng tài khoản Armbian đang hoạt động thuộc nhóm `sudo`. Panel chạy dưới user `tx3-panel`; helper systemd xử lý thao tác đặc quyền. Mật khẩu backup và Recovery Password quản lý riêng với PAM.

## Truy cập

- Dùng HTTPS LAN đã cấu hình hoặc Tailscale Serve. HTTP loopback `127.0.0.1:8780` dùng kiểm tra tình trạng và làm upstream cho Tailscale Serve.
- Cấu hình HTTPS LAN trên IP thực của TX3, ví dụ:
  ```bash
  sudo /usr/bin/python3 -B /opt/tx3-panel/configure.py lan 192.168.31.11
  ```
  Cài CA công khai `/etc/tx3-panel-lan/ca.crt` trên máy truy cập và mở địa chỉ HTTPS đã cấu hình. Giữ khóa CA trên TX3.

## Ba tab

| Tab | Nội dung |
|---|---|
| Tổng quan | CPU, RAM, đĩa, nhiệt độ, ASF, AdGuard Home và Tailscale |
| Hệ thống | Hostname, múi giờ/NTP, radio, tối ưu và dịch vụ. Menu trên cùng có thao tác nguồn. |
| Bảo trì | Sao lưu, Rclone, mã hóa, Recovery Key, lịch bảo trì, cập nhật và nhật ký |

**Làm mới** lấy dữ liệu của tab đang mở. Các tác vụ quản trị dài hiển thị tiến độ ở cuối màn hình.

## Tối ưu hệ thống

Trong **Hệ thống**, kiểm tra trạng thái CPU Frequency, Persistent Journal và Journal NoCoW trước khi áp dụng. Dùng menu của mục tương ứng để rollback thay đổi do Panel quản lý. Khi đổi trạng thái Wi-Fi hoặc Bluetooth, dùng SSH qua Ethernet hoặc console nếu phiên hiện tại có thể bị ngắt.

## Kiểm tra qua SSH

```bash
systemctl is-active tx3-panel.service tx3-panel-helper.socket
curl --noproxy '*' -fsS http://127.0.0.1:8780/
cat /opt/tx3-panel/VERSION
sudo journalctl -u tx3-panel.service -n 30 --no-pager
```

[Cài đặt, OTA và rollback](../docs/CENTRALIZED-UPDATE.md) · [Sao lưu](../backup/README.md)
