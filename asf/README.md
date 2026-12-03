# 03 — Cài ArchiSteamFarm (ASF) gốc ARM64, không Docker

**Mục đích:** chạy Steam Trading Card Farming bằng [ArchiSteamFarm chính thức](https://github.com/JustArchiNET/ArchiSteamFarm), độc lập monitor. Phiên bản nghiệm thu 02/12/2026: **ASF 6.3.11.7**, Linux ARM64 tự chứa .NET 10. Chỉ dùng release/trang tải của dự án gốc; kiểm asset có `linux-arm64` (không dùng x64, Windows hay fork). Phiên bản ASF tương lai có thể khác.

## 1. Cài runtime/phụ thuộc — TX3

```bash
uname -m                      # phải là aarch64 cho gói linux-arm64
sudo apt update
sudo apt install -y ca-certificates curl tar unzip file libicu72
sudo mkdir -p /opt/asf
sudo chown "$USER":"$USER" /opt/asf
```

Nếu đã chạy ASF, **không tải/ghi đè bản đang hoạt động**. Máy mới: vào trang [ASF Releases](https://github.com/JustArchiNET/ArchiSteamFarm/releases), chọn **release stable Linux ARM64 self-contained**, lấy URL asset tương ứng và checksum nếu được phát hành. Trên TX3:

```bash
cd /tmp
curl -fL --retry 3 -o ASF-linux-arm64.zip '<URL_ASSET_LINUX_ARM64_CUA_RELEASE_CHINH_THUC>'
file ASF-linux-arm64.zip
unzip -t ASF-linux-arm64.zip
unzip -q ASF-linux-arm64.zip -d /opt/asf
chmod +x /opt/asf/ArchiSteamFarm
/opt/asf/ArchiSteamFarm --version
```

**Lưu ý:** một số bản phát hành có archive `.tar.gz` thay vì `.zip`; khi đó dùng `tar -xzf <file> -C /opt/asf` thay cho `unzip`. Kiểm tên asset thực tế trước khi tải. Nếu thiếu ICU, kiểm `ldd`, `apt-cache search libicu` và gói của distro; không cài .NET runtime riêng nếu bản self-contained đã bao gồm runtime.

## 2. Tạo cấu hình ASF

```bash
mkdir -p /opt/asf/config
chmod 700 /opt/asf/config
nano /opt/asf/config/ASF.json
```

Ví dụ **cấu hình toàn cục, không có mật khẩu**:

```json
{
  "Headless": true,
  "IPC": true,
  "OptimizationMode": 1,
  "FilterBadBots": false,
  "UpdateChannel": 0,
  "UpdatePeriod": 0,
  "Debug": false
}
```

Tham khảo schema chính thức cho phiên bản đang cài; không đặt tên trường dựa theo bản release khác.

Tạo bot `/opt/asf/config/Main.json`:

```json
{
  "Enabled": true,
  "OnlineStatus": 0,
  "RemoteCommunication": 0
}
```

Có thể cấu hình Steam login qua ASF UI/vault theo tài liệu chính thức. **Không đưa SteamLogin, SteamPassword, SteamGuard, API key hoặc file auth lên GitHub**. Steam Guard và điều kiện farming phải do chủ tài khoản hoàn thành; Steam có thể yêu cầu xác thực bổ sung.

## 3. Chạy thử thủ công

```bash
cd /opt/asf
./ArchiSteamFarm
```

Đọc thông báo, hoàn thành đăng nhập của bot. Dừng bằng `Ctrl+C` **trước khi** tạo systemd, tránh chạy hai tiến trình cùng cấu hình.

## 4. Tự khởi động bằng systemd

```bash
sudo tee /etc/systemd/system/asf.service >/dev/null <<'EOF'
[Unit]
Description=ArchiSteamFarm
After=network-online.target
Wants=network-online.target

[Service]
Type=simple
User=operator
Group=operator
WorkingDirectory=/opt/asf
ExecStart=/opt/asf/ArchiSteamFarm --service
Restart=on-failure
RestartSec=15
NoNewPrivileges=true

[Install]
WantedBy=multi-user.target
EOF
sudo systemctl daemon-reload
sudo systemctl enable --now asf.service
systemctl status asf.service --no-pager -l
journalctl -u asf.service -n 50 --no-pager
```

**Thay `operator`** nếu user khác. Nếu bản ASF đang chạy tốt, không ghi đè unit để tránh tác động hệ thống.

## 5. IPC và ASF UI: chỉ mở qua SSH tunnel

IPC thực tế nghe `127.0.0.1:1242` và `::1`. Kiểm trên TX3: `ss -lntp | grep 1242`. **Không mở port 1242 ra Internet**. Nếu ASF không ràng buộc loopback theo cấu hình bản release, phải sửa cấu hình Kestrel/IPC theo tài liệu ASF trước khi sử dụng.

Từ **Windows PowerShell**, giữ cửa sổ sau mở:

```powershell
ssh -L 1242:127.0.0.1:1242 tx3
```

Mở browser Windows: `http://127.0.0.1:1242`. Dùng bảo vệ mật khẩu IPC nếu có; SSH tunnel **không tự bổ sung xác thực vào ASF**. Trường `ipc_password` trong monitor phải khớp nếu đã đặt.

## 6. Kiểm tra

```bash
systemctl is-active asf
systemctl is-enabled asf
journalctl -u asf -n 40 --no-pager
sudo systemctl restart asf
```

Quan sát bot đã kết nối và trạng thái farming trong ASF UI; một service `active` **chưa chứng minh tài khoản đang farm**. Chương tiếp: [04 — Google Sheets](../monitor/README.md).
