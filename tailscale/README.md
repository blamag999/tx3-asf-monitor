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
ssh hung@100.x.y.z
```

Có thể tạo alias trong `$HOME\.ssh\config`:

```sshconfig
Host tx3-remote
    HostName 100.x.y.z
    User hung
    Port 22
```

Nếu MagicDNS đã bật, có thể dùng tên máy chính xác từ `tailscale status` thay cho IP trong `HostName` (ví dụ `tx3-asf` nếu đúng tên thực tế).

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

Cài Tailscale trên Android, đăng nhập cùng tài khoản/tailnet; bật kết nối. Trong Termius hoặc Termux, tạo SSH host tới IP Tailscale của TX3, user `hung`, port `22`, xác thực mật khẩu. Đăng nhập thử khi **tắt Wi-Fi, dùng 4G/5G** để chắc chắn hoạt động từ xa. Nếu muốn xem ASF UI trên Android, có thể dùng SSH client hỗ trợ tunnel, nhưng không nên publish IPC ra ngoài.

## 4. Bảo mật và xử lý lỗi

- Không mở router port forwarding, kể cả IPv6 firewall rule cho SSH/ASF IPC.
- Giới hạn thiết bị được phép truy cập trong Tailscale admin console và bật MFA cho tài khoản đăng nhập.
- Nếu IP tailnet hoặc hostname thay đổi, cập nhật alias trên Windows/Android.
- Nếu không kết nối được: `tailscale status`, `tailscale ping <peer>`, `systemctl status ssh`, `ip route`.
- Nếu Tailscale mất kết nối nhưng LAN còn, dùng `ssh tx3` để cứu hộ.
- Tailscale không thay thế mật khẩu của SSH và không thay thế backup.

Tiếp theo: [06 — Backup](../backup/README.md).

## Control Panel qua Tailscale Serve

```bash
sudo tailscale serve --bg --https=9443 http://127.0.0.1:8780
tailscale serve status
```

Mở URL HTTPS được in ra trên thiết bị cùng tailnet. Control Panel v1.4.5 nhận hostname MagicDNS của chính TX3 khi cài cập nhật; giữ kiểm tra Host, Origin, CSRF và cookie Secure. Nếu đổi MagicDNS, cần cập nhật lại cấu hình panel. Không dùng Funnel hoặc serve reset.
