# 04 — Google Sheets Dashboard + giám sát TX3 mỗi 5 phút

Monitor trong repo này dùng **Python standard library**, systemd oneshot, Apps Script và Google Sheets. Không cài Docker hoặc server web mới lên TX3. Có hai Apps Script tách biệt: **Ingest** công khai URL nhưng xác thực HMAC và **Dashboard** riêng cho chủ sở hữu.

Các đường dẫn mã nguồn bên dưới tính từ thư mục `monitor/`.

## 1. Tạo Google Sheets — trình duyệt PC

1. Mở Google Sheets, tạo spreadsheet **riêng tư** (ví dụ `TX3 ASF Monitor`), đặt múi giờ GMT+07:00.
2. Sao chép **Sheet ID**: chuỗi giữa `/d/` và `/edit` của URL. Giữ kín nếu bảng chứa dữ liệu riêng.
3. Mở [Apps Script](https://script.google.com/), tạo **hai project riêng**: `TX3 Ingest` và `TX3 Dashboard`; cả hai đặt múi giờ `Asia/Ho_Chi_Minh`, V8.

## 2. Ingest — nhận mẫu

1. Trong `TX3 Ingest`, tạo hai file script, sao chép nguyên nội dung `apps/ingest/Protocol.gs` và `apps/ingest/Storage.gs`.
2. Vào **Project Settings → Script Properties**, tạo `SHEET_ID` = Sheet ID đã sao chép.
3. Trên TX3 hoặc PC chạy lệnh sinh secret:
   ```bash
   python3 -c 'import secrets; print(secrets.token_hex(32))'
   ```
4. Thêm Script Property `KEY_tx3` bằng chuỗi hex 64 ký tự này. **Không chia sẻ lên GitHub hay screenshot**.
5. Chạy hàm `setup`, cấp quyền, kiểm 4 sheet `HISTORY`, `DAILY`, `EVENTS`, `SETTINGS` và trigger `maintenance` (1 giờ), `alerts` (5 phút).
6. **Deploy → New deployment → Web app**: Execute as **Me**; Who has access **Anyone**. Sao chép URL `https://script.google.com/macros/s/.../exec`. HMAC dùng để xác thực POST; URL endpoint vẫn có thể được người khác truy cập, nên secret là bắt buộc.

## 3. Dashboard — chỉ tài khoản chủ sở hữu

1. Tạo file script `Dashboard.gs`, file HTML `Index` từ `apps/dashboard/`.
2. Script Properties: `SHEET_ID` và `OWNER_EMAIL` đúng email Google chủ sở hữu.
3. Deploy Web app: Execute as **User accessing the web app**, Who has access **Only myself**. Mở trang từ đúng tài khoản và cấp quyền.
4. Khi sửa code: **Manage deployments → Edit → New version → Deploy** để giữ URL. Không copy URL dashboard vào trường `url` của collector: `url` phải là endpoint ingest.

## 4. Cài monitor lên Armbian

**Cách A — từ Windows (repo private):** trên PC đã đăng nhập GitHub, cài Git, dùng hướng dẫn PowerShell ngay trong [hướng dẫn kỹ thuật Monitor](TECHNICAL.md), mục **Cài từ Windows PowerShell**. Nếu clone nhánh `main` mới nhất thay vì tag, dùng cùng bộ mã của commit đã kiểm nghiệm.

**Cách B — copy gói source sau khi clone trên PC**, ví dụ:

```powershell
git clone https://github.com/blamag999/tx3-asf-monitor.git
git -C tx3-asf-monitor archive --format=tar.gz --output=../tx3-monitor.tar.gz HEAD:monitor
scp ./tx3-monitor.tar.gz tx3:~/
ssh -t tx3 'mkdir -p ~/tx3-monitor && tar -xzf ~/tx3-monitor.tar.gz -C ~/tx3-monitor && cd ~/tx3-monitor && sudo ./install.sh'
```

`install.sh` cài 3 file Python vào `/opt/tx3-asf-monitor`, cài unit/timer, tạo file `/etc/tx3-asf-monitor/config.json` mẫu (nếu chưa có) với quyền 0600; **không** tự cấu hình Google. Không chạy lại script từ repo trên máy đã ổn định nếu không có nhu cầu cập nhật.

Sửa file trên TX3:

```bash
sudoedit /etc/tx3-asf-monitor/config.json
```

Ví dụ với placeholder (phải thay URL và secret, giữ đúng định dạng):

```json
{
  "device": "tx3",
  "interface": "eth0",
  "url": "https://script.google.com/macros/s/REPLACE_WITH_DEPLOYMENT_ID/exec",
  "secret": "REPLACE_WITH_YOUR_64_LOWERCASE_HEX_CHARACTERS",
  "ipc_password": ""
}
```

Kiểm tên interface bằng `ip -br link`; `eth0` là giá trị trên máy đã nghiệm thu. Collector từ chối secret không phải 64 chữ số hex và URL không đúng mẫu Google Apps Script.

## 5. Thử gửi mẫu và bật lịch

```bash
sudo systemctl start tx3-asf-monitor.service
sudo journalctl -u tx3-asf-monitor.service -n 30 --no-pager
systemctl is-active tx3-asf-monitor.timer
systemctl list-timers tx3-asf-monitor.timer --no-pager
```

Mở `HISTORY`, tìm `device=tx3` và thời gian mới; xem dashboard. Mẫu lỗi mạng được queue vào `/var/lib/private/tx3-asf-monitor/` (do systemd DynamicUser), tối đa 288 mẫu/24h, thử gửi bù 12 mẫu/lượt. Không tự xóa state khi monitor bị gián đoạn.

## 6. Cảnh báo và hiểu dữ liệu

Trong `SETTINGS`, điền dòng ví dụ: `tx3 | <email> | 80 | 15`. Nếu không cần email, để trống; cột `tempMax` là °C; `staleMinutes` là phút mất mẫu. `alerts` phụ thuộc quyền MailApp/quota Google. `HISTORY` chi tiết khoảng 30 ngày; `DAILY` là dữ liệu gộp cũ; `EVENTS` lưu chuyển trạng thái.

CPU/RAM/disk/temperature là metric đo trên TX3, ASF lấy từ IPC loopback. RX/TX là chênh lệch bộ đếm của `eth0`; không có mẫu trước thì không có traffic delta. Không gửi SteamID, token hoặc toàn bộ IPC response lên Sheets.

## 7. Lỗi thường gặp

- Không có hàng mới: `timedatectl`, `ip -br link`, kiểm `KEY_tx3` và `secret` khớp, đúng `/exec`, quyền triển khai ingest, `journalctl -u tx3-asf-monitor.service`.
- Dashboard báo không có quyền: `OWNER_EMAIL` khớp tài khoản đang đăng nhập, deploy Dashboard theo đúng setting.
- Có Linux metrics nhưng ASF trống: kiểm `systemctl status asf`, IPC `127.0.0.1:1242`, mật khẩu IPC nếu đặt.
- Tác vụ oneshot hiện `inactive (dead)` sau lần chạy **thành công** là bình thường; xem `journalctl` và `timer`.
- Mã Apps Script thay đổi nhưng dashboard không đổi: deploy **New version**.

Tham khảo chi tiết cấu trúc gói, kiểm thử và giao thức trong [hướng dẫn kỹ thuật Monitor](TECHNICAL.md).
