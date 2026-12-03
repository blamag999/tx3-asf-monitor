# 05 — Truy cập từ xa bằng Tailscale (không mở cổng)

Tailscale giúp Windows/Android kết nối SSH đến TX3 qua tailnet. Không phải mở port 22 hoặc 1242 trên router. Người mới chỉ nên dùng **SSH mật khẩu mạnh**, giữ nguyên IPC loopback.

## 1. Cài trên TX3

Lấy hướng dẫn Linux cập nhật từ [Tailscale Download](https://tailscale.com/download/linux) và [hướng dẫn cài Linux](https://tailscale.com/kb/1031/install-linux). Trên Debian/Armbian có thể cài bằng installer chính thức **sau khi kiểm tra URL và hiểu lệnh**:

```bash
curl -fsSL https://tailscale.com/install.sh -o /tmp/tailscale-install.sh
less /tmp/tailscale-install.sh
sudo sh /tmp/tailscale-install.sh
sudo systemctl enable --now tailscaled
sudo tailscale up
```

Hoàn thành liên kết được in ra trong terminal bằng tài khoản Tailscale của bạn. Kiểm:

```bash
tailscale status
tailscale ip -4
systemctl is-active tailscaled
```

**Không gửi IP tailnet kèm khóa, authkey hoặc link login riêng tư lên repo.**

## 2. Windows

Cài app Tailscale từ trang chính thức, đăng nhập **cùng tailnet**. Đọc địa chỉ `100.x.y.z` của TX3 từ `tailscale ip -4`. Mở PowerShell:

```powershell
ssh operator@100.x.y.z
```

Có thể tạo alias trong `$HOME\.ssh\config`:

```sshconfig
Host tx3-remote
    HostName 100.x.y.z
    User operator
    Port 22
```

Nếu MagicDNS đã bật, có thể dùng tên máy chính xác từ `tailscale status` thay cho IP trong `HostName` (ví dụ `tx3-example` nếu đúng tên thực tế).

Tunnel Control Panel từ Windows:

```powershell
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18780:127.0.0.1:8780 tx3-remote
```

Mở http://127.0.0.1:18780 trên máy chạy lệnh; Ctrl+C để đóng. Không cần mở cổng router.

Tên `tx3-remote` chỉ hoạt động nếu **bạn đã tự tạo alias**. Từ xa xem ASF UI qua tunnel trên Windows:

```powershell
ssh -L 1242:127.0.0.1:1242 tx3-remote
```

Rồi mở `http://127.0.0.1:1242`. Cần giữ phiên SSH khi dùng giao diện.

## 3. Android

Cài Tailscale trên Android, đăng nhập cùng tài khoản/tailnet; bật kết nối. Trong Termius hoặc Termux, tạo SSH host tới IP Tailscale của TX3, user `operator`, port `22`, xác thực mật khẩu. Đăng nhập thử khi **tắt Wi-Fi, dùng 4G/5G** để chắc chắn hoạt động từ xa. Nếu muốn xem ASF UI trên Android, có thể dùng SSH client hỗ trợ tunnel, nhưng không nên publish IPC ra ngoài.

## 4. Bảo mật và xử lý lỗi

- Không mở router port forwarding, kể cả IPv6 firewall rule cho SSH/ASF IPC.
- Giới hạn thiết bị được phép truy cập trong Tailscale admin console và bật MFA cho tài khoản đăng nhập.
- Nếu IP tailnet hoặc hostname thay đổi, cập nhật alias trên Windows/Android.
- Nếu không kết nối được: `tailscale status`, `tailscale ping <peer>`, `systemctl status ssh`, `ip route`.
- Nếu Tailscale mất kết nối nhưng LAN còn, dùng `ssh tx3` để cứu hộ.
- Tailscale không thay thế mật khẩu của SSH và không thay thế backup.

Tiếp theo: [06 — Backup](../backup/README.md).

## 5. Truy cập web qua Tailscale Serve (không cần SSH tunnel trên điện thoại)

Chỉ trong tailnet, không dùng Funnel. Bật MagicDNS và HTTPS certificates theo hướng dẫn [Tailscale Serve](https://tailscale.com/docs/reference/tailscale-cli/serve). Giữ xác thực ứng dụng và giới hạn ACL/grants. Các địa chỉ trong tài liệu chỉ là ví dụ.

Kiểm tra trước khi mở cổng:

```bash
sudo ss -lntup
sudo ss -lntup 'sport = :8444'
tailscale serve status
read -r -p 'IP LAN cua TX3: ' TX3_LAN
curl -sS -I --max-time 5 "http://$TX3_LAN:3003/"
```

HTTP 302 tới /login.html là phản hồi hợp lệ của AdGuard. Không ghi đè cổng Serve đang dùng. Chỉ chạy lệnh cho dịch vụ chưa cấu hình:

```bash
sudo tailscale serve --bg --tls-terminated-tcp=8443 tcp://127.0.0.1:1242
sudo tailscale serve --bg --https=9443 http://127.0.0.1:8780
sudo tailscale serve --bg --https=8444 "http://$TX3_LAN:3003"
tailscale serve status
```

AdGuard bind LAN; tài liệu Tailscale chính thức chỉ bảo đảm HTTP proxy loopback. Nếu phiên bản đang dùng từ chối backend LAN, dừng và dùng subnet routing đã được duyệt hoặc thiết kế proxy loopback riêng; không đổi DNS bind/firewall để ép Serve hoạt động.

| Dịch vụ | URL minh họa |
|---|---|
| ASF | https://tx3-example.example.ts.net:8443 |
| Control Panel | https://tx3-example.example.ts.net:9443 |
| AdGuard | https://tx3-example.example.ts.net:8444 |

Dùng hostname thật từ tailscale serve status, không copy URL minh họa. Control Panel v1.4.5 hỗ trợ hostname MagicDNS được nhận diện khi cài cập nhật; giữ Host, Origin, CSRF và Secure cookie. Nếu Forbidden, kiểm tra phiên bản và hostname đã cấu hình, không tắt bảo vệ. Kiểm tra đăng nhập từng ứng dụng từ thiết bị cùng tailnet.

Tắt riêng từng dịch vụ khi cần:

```bash
sudo tailscale serve --tls-terminated-tcp=8443 off
sudo tailscale serve --https=9443 off
sudo tailscale serve --https=8444 off
```

Không chạy serve reset vì sẽ xóa các cấu hình khác. Không cần mở port router, reboot hay thay đổi DNS. Không đưa IP, hostname, tài khoản thật, authkey hoặc output status chưa che thông tin vào repo.
