# 02 — Debian/Armbian, mạng và SSH cho người mới

## 1. Những lệnh đầu tiên — TX3

```bash
whoami
hostnamectl
cat /etc/os-release
date
timedatectl
ip -br address
ip route
df -h /
free -h
sudo apt update
sudo apt install -y ca-certificates curl wget tar unzip git python3 openssh-server libicu72
```

Nếu tên gói `libicu72` không có trên bản Debian khác, kiểm `apt-cache search libicu` và dùng gói tương ứng; bản Bookworm thực tế dùng libicu72. Cài cập nhật bảo mật theo bảo trì riêng, không cập nhật kernel/bootloader bừa bãi trên image TV box cộng đồng.

Thiết lập múi giờ, đồng bộ giờ — rất quan trọng vì Google Sheets xác minh timestamp:

```bash
sudo timedatectl set-timezone Asia/Ho_Chi_Minh
timedatectl status
```

Để DHCP chạy trước. Nếu cần IP LAN ổn định, nên **đặt DHCP reservation trên router** theo MAC thay vì sửa cấu hình mạng ngay trên máy đang SSH.

## 2. Tạo tài khoản quản trị

Ở bản cài lần đầu, dùng tài khoản người dùng do Armbian yêu cầu. Ví dụ `operator`. Nếu chưa có:

```bash
sudo adduser operator
sudo usermod -aG sudo operator
id operator
```

Chỉ tạo một lần. Không dùng tài khoản root cho công việc thường ngày.

## 3. SSH từ Windows PowerShell

```powershell
ssh operator@192.168.50.10
```

Lần đầu xác minh host key trực tiếp trên TX3 (`ssh-keygen -lf /etc/ssh/ssh_host_ed25519_key.pub`) trước khi chấp nhận. Nếu IP thay đổi, thay IP đúng trong câu lệnh.

Để gọi ngắn `ssh tx3`, tạo/chỉnh file **Windows** `$HOME\.ssh\config`:

```sshconfig
Host tx3
    HostName 192.168.50.10
    User operator
    Port 22
```

Tạo thư mục và mở file cấu hình trên Windows PowerShell (chỉ một lần):

```powershell
New-Item -ItemType Directory -Force "$HOME\.ssh" | Out-Null
notepad "$HOME\.ssh\config"
```

Thêm khối `Host tx3` ở trên, lưu tên `config` không có đuôi `.txt`, giữ các host khác. Kiểm tra bằng `ssh -G tx3` rồi `ssh tx3`. Trên Linux/macOS dùng `mkdir -p ~/.ssh`, `chmod 700 ~/.ssh`, `nano ~/.ssh/config`, `chmod 600 ~/.ssh/config`.

Đăng xuất bằng `exit`. Mở **hai cửa sổ SSH** khi thay đổi SSH để giữ một đường cứu hộ.

## 4. Bảo vệ SSH, giữ xác thực mật khẩu như cấu hình thực tế

Chỉ thực hiện khi **đã xác nhận tài khoản `operator` có thể sudo và SSH hoạt động**. Mật khẩu phải dài và duy nhất; không mở port 22 trên router. Cấu hình gợi ý:

```bash
sudo tee /etc/ssh/sshd_config.d/00-hardening.conf >/dev/null <<'EOF'
PermitRootLogin no
PasswordAuthentication yes
KbdInteractiveAuthentication no
PubkeyAuthentication yes
MaxAuthTries 3
X11Forwarding no
PermitEmptyPasswords no
LoginGraceTime 30
AllowUsers operator
EOF
sudo /usr/sbin/sshd -t
sudo systemctl reload ssh
```

Nếu `sshd -t` lỗi, **không reload**; sửa file. Dùng cửa sổ PowerShell khác thử `ssh tx3` thành công trước khi đóng phiên cũ. Kiểm tra cấu hình thực hiệu lực: `sudo sshd -T | grep -E 'permitrootlogin|passwordauthentication|allowusers|x11forwarding|allowtcpforwarding'`. Trên máy khác, thay tên user trong `AllowUsers`.

## 5. Tài nguyên và dịch vụ Linux

```bash
systemctl --failed
systemctl is-active ssh
free -h
df -h /
uptime
lsblk -f
journalctl -p err -b --no-pager | tail -30
```

Nếu muốn xem nhiệt độ (không phải board nào cũng có cùng cảm biến):

```bash
for f in /sys/class/thermal/thermal_zone*/temp; do printf '%s: ' "$f"; awk '{printf "%.1f°C\n",$1/1000}' "$f"; done
```

`systemctl is-active NAME` trả `active` nếu đang chạy. Timer `active` không có nghĩa oneshot service đang chạy liên tục. Tiếp theo: [03 — ASF](../asf/README.md).

## 6. Lệnh nhanh truy cập và cứu hộ

Chạy trên máy khách Windows PowerShell/Linux/macOS, không phải trên TX3:

```bash
ssh tx3
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:18780:127.0.0.1:8780 tx3
```

Mở http://127.0.0.1:18780 trên chính máy chạy tunnel. Giữ terminal mở; Ctrl+C để đóng. Qua Tailscale thay tx3 bằng tx3-remote (xem chương 05). Không bind 0.0.0.0, không mở port router. Nếu dùng thiết bị khác, tạo tunnel trên thiết bị đó hoặc truy cập trực tiếp qua LAN/Tailscale nếu được phép. LAN Control Panel: https://192.168.50.10:9443/ (hoặc HTTPS 443 nếu đã cấu hình). Không bỏ qua cảnh báo chứng chỉ nếu chưa xác minh.

Tunnel ASF (chỉ khi cần):

```bash
ssh -N -o ExitOnForwardFailure=yes -L 127.0.0.1:11242:127.0.0.1:1242 tx3
```

Mở http://127.0.0.1:11242. Kiểm tra trên TX3 sau khi SSH:

```bash
hostnamectl --static
tailscale ip -4
tailscale status
systemctl --failed
systemctl is-active tx3-panel.service AdGuardHome.service asf.service tx3-asf-monitor.timer
systemctl list-timers --all --no-pager
sudo journalctl -u tx3-panel.service -n 50 --no-pager
sudo journalctl -u tx3-asf-monitor.service -n 30 --no-pager
cat /opt/tx3-panel/VERSION
```

Các lệnh kiểm tra không thay đổi dịch vụ. Cập nhật thường lệ qua Control Panel → Cài đặt → Cập nhật; SSH chỉ dùng cài lần đầu, chẩn đoán hoặc cứu hộ. Xem [quy chuẩn cập nhật](../docs/CENTRALIZED-UPDATE.md).
