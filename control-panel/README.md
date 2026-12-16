# TX3 Control Panel

Đăng nhập qua HTTPS bằng tài khoản Armbian đang hoạt động thuộc nhóm `sudo`. Panel chạy dưới user `tx3-panel`; helper systemd xử lý thao tác đặc quyền. Mật khẩu backup và Recovery Password quản lý riêng với PAM.

## Truy cập

- Dùng HTTPS LAN đã cấu hình hoặc Tailscale Serve. HTTP loopback `127.0.0.1:8780` dùng kiểm tra tình trạng và làm upstream cho Tailscale Serve.
- Cấu hình HTTPS LAN trên IP thực của TX3, ví dụ:
  ```bash
  sudo /usr/bin/python3 -B /opt/tx3-panel/configure.py lan 192.168.31.11
  ```
  Cài CA công khai `/etc/tx3-panel-lan/ca.crt` trên máy truy cập và mở địa chỉ HTTPS đã cấu hình. Giữ khóa CA trên TX3.

## Các trang chính

| Tab | Nội dung |
|---|---|
| Tổng quan | CPU, RAM, đĩa, nhiệt độ, ASF, AdGuard Home và Tailscale |
| Hệ thống | Hostname, múi giờ/NTP, radio, tối ưu và dịch vụ. Menu trên cùng có thao tác nguồn. |
| Sao lưu | Rclone, mã hóa, Recovery Key và lịch sao lưu |
| Bảo trì | Lịch bảo trì, cập nhật và nhật ký |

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

## Điều khiển OMV NAS (192.168.31.159)

Thẻ OMV NAS trên Tổng quan kiểm tra kết nối TCP 22/443/80 (không kết nối được
không đồng nghĩa chắc chắn máy đã tắt). WOL qua LAN từ TX3; shutdown thông qua
SSH và tài khoản chỉ được phép chạy lệnh tắt NAS. Mọi thao tác ghi nhật ký
Control Panel; mở web OMV từ LAN hoặc dùng IP Tailscale của NAS khi ở xa.
Không tự bật AutoShutdown: kiểm thử WOL từ S5 và NFS/game trước.

### Chuẩn bị TX3 (root)

Xác nhận IP/mạng TX3 và NAS là 192.168.31.0/24; bật WOL trong BIOS/OMV.
Lấy MAC từ card Ethernet của NAS bằng `ip -br link`. Cấu hình trên TX3:

```bash
install -d -m 755 /etc/tx3-nas
printf '%s\n' 'THAY_MAC_ETHERNET_NAS' > /etc/tx3-nas/mac
chmod 644 /etc/tx3-nas/mac
# Chỉ tạo khóa nếu chưa có; không ghi đè khóa đã đăng ký.
sudo -u tx3-panel ssh-keygen -t ed25519 -N '' -f /var/lib/tx3-panel/nas_ed25519
cat /var/lib/tx3-panel/nas_ed25519.pub
```

### Chuẩn bị NAS (root)

Tạo tài khoản riêng `nas-control` (không cấp nhóm quản trị); xác minh
`command -v sudo systemctl`, tạo bằng `useradd -m -s /bin/sh nas-control` nếu
chưa tồn tại, và cài sudo nếu chưa có. Tạo file sudoers tạm rồi kiểm tra
`visudo -cf` trước khi đặt tại `/etc/sudoers.d/tx3-nas` (mode 0440):

```text
nas-control ALL=(root) NOPASSWD: /usr/bin/systemctl poweroff --no-block
```

Cài khóa công khai của TX3 vào `/home/nas-control/.ssh/authorized_keys`.
Dùng thư mục mode 0700 và file mode 0600, thuộc nas-control. Mỗi dòng phải
có dạng (thay IP TX3 nếu thực tế khác và thay khóa bằng khóa vừa tạo):

```text
from="192.168.31.11",restrict,command="/usr/bin/sudo -n /usr/bin/systemctl poweroff --no-block" ssh-ed25519 AAAA... tx3-panel
```

Không thêm quyền root SSH hoặc khóa không giới hạn. Lấy **host public key**
trực tiếp từ NAS qua phiên SSH đã xác minh hoặc console:
`cat /etc/ssh/ssh_host_ed25519_key.pub`. Tạo file
`/etc/tx3-nas/known_hosts` trên TX3 (root sở hữu, 0644), nội dung một dòng
`192.168.31.159 ssh-ed25519 AAAA...` với key thực tế; không tự chấp nhận
host key chưa kiểm chứng. Nếu đổi máy NAS phải xác minh và thay host key.

Lưu ý: khóa SSH này chỉ dùng để tắt NAS; **không dùng ssh thử đăng nhập**
với khóa này vì forced command sẽ tắt máy. Chưa thử shutdown cho tới khi
WOL đã được kiểm tra và không có game/phim/truyền file/backup đang hoạt động.
Sau lệnh, trạng thái kết nối được kiểm tra lại, không coi việc gửi lệnh
là bằng chứng máy đã tắt. Các file cấu hình/khóa ngoài thư mục app cần
được sao lưu và cấp lại riêng khi khôi phục TX3; không đưa khóa vào Git.

## Module và thiết lập lần đầu từ v1.7.0

Sau khi đăng nhập, mở **Quản lý module** để chọn Hiện, Ẩn hoặc Tắt tích hợp.
Ẩn giữ quyền sử dụng API. Tắt chặn các thao tác tương ứng qua panel, không gỡ
phần mềm, không thay đổi chế độ khởi động systemd hoặc ngừng backup theo lịch.
Module chưa cài hiển thị lệnh tham khảo để chạy bằng sudo trong bộ cài đã xác minh.
ASF, AdGuard, Tailscale, router, NAS và sao lưu có trang riêng. Monitor, vnStat
và tối ưu được lồng trong Tổng quan hoặc Hệ thống. Trạng thái dịch vụ không
quyết định sự tồn tại của tab. Menu ☰ thu gọn sidebar và mở menu điện thoại.

Trên bản cài mới, chạy `sudo bash tx3-install.sh install --interactive` từ thư mục
suite. Nếu chọn panel, nhập IPv4 NAS, prefix, MAC và IP router hoặc để trống.
Không ghi đè thiết lập đã có. Hoàn tất lựa chọn trong lần đăng nhập đầu.
Máy cũ chưa có modules.json cũng hiển thị trang này một lần. NAS mặc định tắt
nếu không có MAC cũ. Trường MAC trống chỉ dùng tệp MAC cũ cho IP NAS gốc.
Địa chỉ Tailscale của NAS là tùy chọn, được dùng cho liên kết Web UI khi truy
cập panel bằng tên miền .ts.net. Không đổi địa chỉ quản trị thật của NAS.
Kiểm tra lại host key và quyền SSH khi thay NAS. Đổi IP hoặc cổng SSH cũng phải
cập nhật known_hosts đúng định dạng OpenSSH. Khóa không nằm trong modules.json.

Tệp /var/lib/tx3-panel/modules.json thuộc tx3-panel, mode 0600, schema 1.
Nó được lưu riêng khỏi mã OTA và thuộc danh sách backup tùy chọn. Khôi phục
cấu hình trên máy khác cần kiểm tra lại địa chỉ mạng trước khi điều khiển.
Nếu tệp không hợp lệ, panel chặn tích hợp và báo lỗi. Sao lưu tệp lỗi rồi
di chuyển nó ra ngoài thư mục trạng thái để thiết lập lại. Không sửa manifest
cài đặt để thay đổi lựa chọn giao diện. Không đưa mật khẩu vào tệp cấu hình.
