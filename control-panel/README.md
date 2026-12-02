# TX3 Control Panel Core

TX3-02 cung cấp API JSON cho quản trị viên qua SSH tunnel. Backend dùng Python
stdlib và chạy dưới user riêng `tx3-panel`. Core đã nghiệm thu trên TX3 ngày 02/12/2026. [Kết quả nghiệm thu](SYSTEM-CHECK.md#12-control-panel-core--tx3-02). Dashboard TX3-03 hiển thị CPU, RAM/swap/ZRAM, lưu trữ, nhiệt độ, mạng và dịch vụ bằng tiếng Việt hoặc tiếng Anh.

## Quyền truy cập

- HTTP chỉ bind `127.0.0.1:8780`. Dùng đúng địa chỉ này ở đầu client của tunnel.
- Đăng nhập bằng khóa riêng của panel. Session tồn tại tối đa 30 phút và dùng
  cookie HttpOnly, SameSite=Strict. Các POST kiểm tra Host và Origin. POST sau
  khi đăng nhập cũng yêu cầu token CSRF.
- Helper root chỉ chạy khi có yêu cầu qua Unix socket. Nó kiểm tra UID của bên
  kết nối và chỉ chạy một lệnh cố định để đọc dung lượng journal. API chỉ trả
  về dung lượng hoặc trạng thái thất bại. Job và session lưu trong RAM. Journal
  của panel ghi trạng thái đăng nhập và job, không ghi khóa hay token.

## Kiểm thử

```bash
python3 -B -m unittest discover -s control-panel/tests -v
```

## Cài hoặc cập nhật trên TX3

Chạy từ gốc checkout. Các lệnh tạo user, credential và unit dành riêng cho
panel. Giữ nguyên Tailscale Serve và luôn kết nối qua SSH tunnel trong TX3-02.

```bash
(
  set -e
  getent passwd tx3-panel >/dev/null ||
    sudo useradd --system --user-group --no-create-home --shell /usr/sbin/nologin tx3-panel
  sudo install -d -m 755 /opt/tx3-panel
  sudo install -d -m 700 /etc/tx3-panel
  sudo sh -c 'umask 077; if [ ! -e /etc/tx3-panel/panel-password ]; then
    set -C
    /usr/bin/python3 -c "import secrets; print(secrets.token_hex(32))" > /etc/tx3-panel/panel-password
  fi'
  sudo install -m 644 control-panel/server.py control-panel/helper.py control-panel/resources.py /opt/tx3-panel/
  sudo install -d -m 755 /opt/tx3-panel/static
  sudo install -m 644 control-panel/static/* /opt/tx3-panel/static/
  sudo install -m 644 control-panel/systemd/tx3-panel* /etc/systemd/system/
  sudo systemd-analyze verify /etc/systemd/system/tx3-panel*
  sudo systemctl daemon-reload
  sudo systemctl enable tx3-panel.service
  sudo systemctl restart tx3-panel.service
  systemctl is-active tx3-panel.service
  systemctl is-active tx3-panel-helper.socket
  systemctl show tx3-panel.service -p User -p MainPID -p MemoryCurrent
)
```

Sau khi bật service, đợi API lắng nghe. Kiểm tra bằng
`curl --noproxy '*' -i http://127.0.0.1:8780/api/session`. HTTP 401 xác nhận API
đã nhận yêu cầu chưa đăng nhập.

Khi cần kiểm tra khóa đăng nhập, đọc `/etc/tx3-panel/panel-password` qua phiên
SSH riêng với `sudo`. Giữ khóa ngoài lịch sử lệnh và chat. Trên thiết bị client
mở tunnel với `ssh -N -L 127.0.0.1:8780:127.0.0.1:8780 tx3`. Dùng tên SSH đã
thiết lập cho TX3 nếu khác `tx3`.

## Dashboard

Sau khi mở SSH tunnel, truy cập `http://127.0.0.1:8780/` từ trình duyệt trên máy
kết nối và đăng nhập bằng khóa panel. Trang tự lấy số liệu mỗi 5 giây khi tab
đang hiển thị. CPU cần hai mẫu để tính mức sử dụng. Khi cảm biến hoặc ZRAM
không có dữ liệu, giao diện hiển thị dấu gạch hoặc trạng thái chưa có dữ liệu.

Trên TX3, đối chiếu tổng RAM và swap với `free -b`, phân vùng gốc với
`df -B1 /`, IP với `ip address` và trạng thái dịch vụ với `systemctl
is-active`. Tải CPU và bộ nhớ có thể thay đổi giữa hai lần đo. Kiểm tra bố
cục và đăng nhập/đăng xuất trên điện thoại và desktop.

## API và nghiệm thu

Mọi POST gửi `Origin: http://127.0.0.1:8780`. Login và tạo job dùng
`Content-Type: application/json`. Sau login, giữ cookie nhận được và gửi
`X-CSRF-Token` với giá trị `csrf` cho các POST tiếp theo.

| Phương thức | Đường dẫn | Thao tác |
|---|---|---|
| POST | `/api/login` | Body `{"password":"<khóa panel>"}`. Trả cookie và `csrf`. |
| GET | `/api/resources` | Trả số liệu Linux, yêu cầu session. |
| GET | `/api/session` | Trả CSRF token của session hiện tại. |
| POST | `/api/jobs` | Body `{"action":"journal-usage"}`. Trả HTTP 202 và `id`. |
| GET | `/api/jobs/<id>` | Trả `running`, `succeeded` với dung lượng, hoặc `failed`. |
| POST | `/api/logout` | Hủy session. |

Nghiệm thu bằng một lượt login → job → đọc kết quả → logout qua SSH tunnel.
Đối chiếu dung lượng với `sudo journalctl --disk-usage` trên TX3 và xác nhận
tiến trình web chạy dưới user `tx3-panel`. Xem log qua
`sudo journalctl -u tx3-panel.service --no-pager`.

Để tắt bản thử, chạy
`sudo systemctl disable --now tx3-panel.service && sudo systemctl stop tx3-panel-helper.socket`.
