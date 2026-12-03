# TX3 Control Panel Core

Control Panel cung cấp giao diện quản trị và API JSON cho quản trị viên qua SSH tunnel hoặc HTTPS nội bộ sau khi cấu hình. Backend dùng Python
stdlib và chạy dưới user riêng `tx3-panel`. Core đã nghiệm thu trên TX3 ngày 02/12/2026. [Kết quả nghiệm thu](SYSTEM-CHECK.md#12-control-panel-core--tx3-02). Dashboard hiển thị CPU, RAM/swap/ZRAM, lưu trữ, phần cứng, nhiệt độ, Mạng/Tailscale và dịch vụ bằng tiếng Việt hoặc tiếng Anh.

## Quyền truy cập

- HTTP qua SSH tunnel bind `127.0.0.1:8780`. HTTPS LAN tùy chọn bind IPv4 LAN đã cấu hình ở cổng `443` (truy cập không cần nhập port) và `9443`, kèm chuyển hướng HTTP `80 → 443`, chỉ nhận kết nối từ cùng subnet (`CAP_NET_BIND_SERVICE`, không chạy web server bằng root).
- Đăng nhập bằng khóa riêng của panel. Session tồn tại tối đa 30 phút và dùng
  cookie HttpOnly, SameSite=Strict. Các POST kiểm tra Host và Origin. POST sau
  khi đăng nhập cũng yêu cầu token CSRF.
- Helper root chỉ chạy khi có yêu cầu qua Unix socket. Nó kiểm tra UID của bên kết nối và xác minh lại từng thao tác theo allowlist. API trả trạng thái job hoặc kết quả đã lọc. Job và session lưu trong RAM. Journal
  của panel ghi trạng thái đăng nhập và job, không ghi khóa hay token.

## Kiểm thử

```bash
python3 -B -m unittest discover -s control-panel/tests -v
```

## Cài hoặc cập nhật trên TX3

Chạy từ gốc checkout hoặc thư mục vừa giải nén. Bộ cài dùng tài khoản và
credential hiện hữu nếu đã có, lưu bản sao ứng dụng và unit trước khi thay,
rồi thử truy cập dashboard. Nếu lỗi, bộ cài khôi phục bản trước.

```bash
(
  set -e
  python3 -B -m unittest discover -s control-panel/tests -v
  sudo bash control-panel/install.sh
)
```

Sau khi bật service, đợi API lắng nghe. Kiểm tra bằng
`curl --noproxy '*' -i http://127.0.0.1:8780/api/session`. HTTP 401 xác nhận API
đã nhận yêu cầu chưa đăng nhập.

Khi cần kiểm tra khóa đăng nhập, đọc `/etc/tx3-panel/panel-password` qua phiên
SSH riêng với `sudo`. Giữ khóa ngoài lịch sử lệnh và chat. Trên thiết bị client
mở tunnel với `ssh -N -L 127.0.0.1:8780:127.0.0.1:8780 tx3`. Dùng tên SSH đã
thiết lập cho TX3 nếu khác `tx3`.

## HTTPS nội bộ và khóa truy cập

Sau khi cập nhật lên `panel-v1.1.2` hoặc mới hơn, SSH vào TX3 một lần.
Đặt cụm mật khẩu riêng tối thiểu 8 ký tự. Lệnh hỏi và xác nhận ngay trong
terminal. Panel lưu bản băm PBKDF2 và khởi động lại, làm hết hạn các phiên cũ.
Nếu quên khóa, owner có thể chạy lại lệnh qua SSH.

```bash
sudo /usr/bin/python3 -B /opt/tx3-panel/configure.py password
```

Từ `panel-v1.1.3`, bạn có thể đăng nhập bằng khóa hiện tại và mở
**Cài đặt → Đổi mật khẩu**. Nhập khóa hiện tại và xác nhận mật khẩu
mới (tối thiểu 8 ký tự). Panel sẽ đăng xuất các phiên hiện có sau
khi lưu và yêu cầu đăng nhập lại. Lệnh trên vẫn dùng để đặt lại
mật khẩu nếu bạn quên.

Bật HTTPS với IPv4 đang gán cho TX3. Ví dụ với địa chỉ LAN
`192.168.50.10`:

```bash
sudo /usr/bin/python3 -B /opt/tx3-panel/configure.py lan 192.168.50.10
sudo cat /etc/tx3-panel-lan/ca.crt > "$HOME/tx3-panel-lan-ca.crt"
```

Cài chứng chỉ công khai `tx3-panel-lan-ca.crt` vào kho CA trên thiết bị
truy cập, rồi mở `https://192.168.50.10:9443/`. Trên Samsung, tìm **Cài
chứng chỉ CA** trong **Bảo mật và quyền riêng tư**. Chỉ chép tệp CA công
khai. Khóa ký CA nằm trên TX3. Nếu IP LAN đổi, chạy lại lệnh `lan` với
IP mới để cấp lại chứng chỉ máy chủ bằng cùng CA. Nếu muốn tắt HTTPS LAN,
chạy `sudo /usr/bin/python3 -B /opt/tx3-panel/configure.py disable-lan`.

## Dashboard

Sau khi mở SSH tunnel, truy cập `http://127.0.0.1:8780/` từ trình duyệt trên máy
kết nối và đăng nhập bằng khóa panel. Dashboard có bốn thẻ tài nguyên và lịch systemd theo múi giờ TX3. Trạng thái Đã lưu dựa vào lần chạy backup gần nhất mà systemd ghi nhận là thành công. Danh sách archive tải khi mở rộng. Dọn dẹp và kiểm tra cập nhật nằm trong Cài đặt. Settings chứa các thay đổi hệ thống. Chọn sáng/tối trên thanh đầu trang. Tùy chọn lưu trong trình duyệt. Trang tự lấy số liệu mỗi 5 giây khi tab
đang hiển thị. CPU cần hai mẫu để tính mức sử dụng. Khi cảm biến hoặc ZRAM
không có dữ liệu, giao diện hiển thị dấu gạch hoặc trạng thái chưa có dữ liệu.

Trên TX3, đối chiếu tổng RAM và swap với `free -b`, phân vùng gốc với
`df -B1 /`, IP với `ip address` và trạng thái dịch vụ với `systemctl
is-active`. Tải CPU và bộ nhớ có thể thay đổi giữa hai lần đo. Kiểm tra bố
cục và đăng nhập/đăng xuất trên điện thoại và desktop.

## Cài đặt

| Mục | Thao tác |
|---|---|
| Hệ thống | Xem và đổi hostname, timezone, NTP, có hộp thoại xác nhận. |
| Dịch vụ | Xem inventory systemd, trạng thái active/enabled, điều khiển ASF và timer Monitor bằng công tắc chạy/dừng và tự khởi động độc lập. |
| Sao lưu | Xem lịch, liệt kê archive local/cloud (`.zip` và `.tar.gz` cũ), chạy backup, sync và verify. |
| Bảo trì & Nhật ký | Công tắc bảo trì tự động (04:00 hằng ngày), đo dung lượng tạm/cache/journal, kiểm tra/dọn ngay, xem/lọc/tải nhật ký lệnh đã redaction. |

Các thay đổi đang chờ kiểm chứng trên TX3 gồm rollback cấu hình mạng,
mount/unmount, thay governor, locale, reboot/shutdown và chỉnh chu kỳ
Monitor. Tác vụ quản lý SSH/firewall, tìm kiếm toàn bộ kho APT, tải archive
qua web và các thay đổi sâu của Tailscale cũng chưa có trong bản này.
Kiểm tra smoke qua Android và desktop, hệ thống dịch vụ, thao tác backup verify,
mô phỏng APT, đo RAM lúc chạy và lặp lại cài đặt trước khi nghiệm thu release.

Để gỡ ứng dụng và unit panel, dùng `sudo bash control-panel/install.sh
uninstall --confirm`. Giữ lại credential để có thể cài lại cùng khóa.

## Cập nhật từ GitHub Releases

Trong **Cài đặt → Cập nhật**, bấm **Kiểm tra**. Để cài từ giao diện,
TX3 cần một khóa công khai tin cậy tại `/etc/tx3-panel-release.pub`.
Khóa này do root cài một lần. Khi cài bản mới, panel có thể khởi động lại
và yêu cầu đăng nhập lại. Bấm **Kiểm tra** để xem phiên bản đã cài và trạng
thái lượt cập nhật. Log của trình cài nằm ở
`sudo journalctl -u tx3-panel-online-update.service --no-pager`.

### Thiết lập khóa lần đầu

Trên máy người phát hành, tạo khóa nếu chưa có:

```bash
umask 077
openssl genpkey -algorithm RSA -pkeyopt rsa_keygen_bits:3072 -out tx3-panel-release.key
openssl pkey -in tx3-panel-release.key -pubout -out tx3-panel-release.pub
```

Chép **chỉ khóa công khai** lên TX3. Trên TX3, cài khóa đó:

```bash
sudo install -o root -g root -m 644 "$HOME/tx3-panel-release.pub" /etc/tx3-panel-release.pub
```

### Tự động phát hành bằng GitHub Actions

Workflow **Publish TX3 Control Panel** chỉ chạy khi owner chọn Run workflow trên `main`. `run_tests` mặc định false; chỉ bật khi yêu cầu kiểm thử. GitHub tạo gói, ký, xác minh và phát hành Release tại đúng commit.
Workflow không sửa Release đã tồn tại. Commit không đổi phiên bản sẽ không
phát hành. Có thể chạy thủ công trên `main` qua **Actions → Publish TX3
Control Panel → Run workflow**.

Thiết lập một lần từ nơi quản lý khóa đã cài public key tương ứng trên TX3.
Ví dụ, trên Termux đã đăng nhập GitHub CLI:

```bash
(
  set -euo pipefail
  repo=blamag999/tx3-asf-monitor
  keys="$HOME/.tx3-release"
  fingerprint=$(openssl pkey -pubin -in "$keys/tx3-panel-release.pub" -outform DER | sha256sum)
  gh secret set TX3_PANEL_SIGNING_KEY --repo "$repo" < "$keys/private.pem"
  gh variable set TX3_PANEL_SIGNING_KEY_SHA256 --repo "$repo" --body "${fingerprint%% *}"
)
```

GitHub Secrets giữ khóa riêng để ký trên runner. Biến SHA-256 là dấu vân tay
công khai của khóa TX3 tin cậy. Nếu không muốn lưu khóa riêng trong GitHub,
dùng quy trình ký thủ công bên dưới. Không cần PAT để workflow xuất bản.
Sau khi Release xuất hiện, TX3 vẫn chỉ cài khi owner bấm **Cài bản mới**.

### Tạo bản phát hành

1. Cập nhật `control-panel/VERSION` thành một tag lớn hơn bản đã cài, ví dụ
   `panel-v1.1.1`, rồi commit. Tạo tag đúng commit đó.
2. Từ checkout trên máy tin cậy, tạo gói và ký. Khóa riêng có thể đặt ở
   đường dẫn khác. Giữ khóa riêng ngoài repo và ngoài TX3.

   ```bash
   tag=panel-v1.1.1
   asset="tx3-control-$tag.tar.gz"
   git archive --format=tar.gz --output="$asset" "$tag" control-panel/
   openssl dgst -sha256 -sign tx3-panel-release.key -out "$asset.sig" "$asset"
   ```

3. Trên repo public, publish GitHub Release ổn định cho tag đó, đặt là
   **Latest release**, rồi đính kèm cả gói `.tar.gz` lẫn chữ ký `.tar.gz.sig`.
   TX3 cần HTTPS tới GitHub và máy chủ tải asset của GitHub.
4. Trên TX3 đã cài bản hỗ trợ online, mở **Cài đặt → Cập nhật → Kiểm tra**,
   rồi chọn **Cài bản mới**. Trình cài xác minh chữ ký và phiên bản trước
   khi chạy bộ cài có rollback.

## API và nghiệm thu

Mọi POST gửi `Origin: http://127.0.0.1:8780`. Login và tạo job dùng
`Content-Type: application/json`. Sau login, giữ cookie nhận được và gửi
`X-CSRF-Token` với giá trị `csrf` cho các POST tiếp theo.

| Phương thức | Đường dẫn | Thao tác |
|---|---|---|
| POST | `/api/login` | Body `{"password":"<khóa panel>"}`. Trả cookie và `csrf`. |
| GET | `/api/updates` | Kiểm tra bản phát hành công khai và trạng thái cập nhật. |
| GET | `/api/admin` | Inventory quản trị đã lọc, yêu cầu session. |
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

### Cập nhật TX3 Suite qua Control Panel

1. Trên Panel v1.1.5, vào **Cài đặt → Cập nhật**, kiểm tra và cài v1.2.0.
2. Sau khi Panel chạy lại, mở lại mục cập nhật, kiểm tra và cài v1.2.1.
   Bản này xác minh chữ ký Suite bằng khóa đã cài trên TX3, cập nhật Backup,
   Monitor, Panel và đặt công cụ Recovery trong `/opt/tx3-recovery`.

GitHub Latest giữ v1.2.0 để Panel cũ luôn cài được bản cầu nối. Từ v1.2.0,
Panel kiểm tra v1.2.1 theo tag. Suite dùng cấu hình và dữ liệu đang có, kiểm
tra baseline Backup trước khi thay file, và khôi phục file đã lưu nếu bước
cài đặt hoặc kiểm tra dịch vụ thất bại. Khi cài Suite, Panel ghi trạng thái
vào `/var/lib/tx3-panel-update/status.json` và log vào
`journalctl -u tx3-panel-online-update.service`.

### Cập nhật một lần lên v1.2.2

Panel v1.1.5, v1.2.0 và v1.2.1 đều có thể vào **Cài đặt → Cập nhật** và
cài trực tiếp v1.2.2. Gói đã ký dùng định dạng Panel mà updater cũ đọc
được và chứa sẵn installer Suite. Cấu hình, state và baseline được giữ
khi cập nhật. Tính năng lưu `rclone.conf` riêng chỉ upload sau khi remote
`tx3recovery` được cấu hình và kiểm tra là thư mục Drive riêng.

### Quay lại phiên bản trước

Sau khi cài thành công phiên bản Panel mới hơn, mục **Cập nhật** hiện nút
**Quay lại** và một dòng riêng hiển thị phiên bản đích nếu máy có snapshot từ lần nâng cấp.
Thao tác yêu cầu xác nhận và sử dụng snapshot cục bộ của lần cài, giữ lại
mã Panel, unit và các module Monitor được thay trong gói cập nhật.
Installer lưu snapshot root-only tại `/var/backups/tx3-panel-install.*`.
Quá trình khôi phục sử dụng cùng khóa và kiểm tra Panel sau khi khởi động.
Nếu rollback lỗi, installer thử phục hồi trạng thái ngay trước lần rollback.

Nếu trình duyệt không kết nối được nhưng SSH hoặc console vẫn hoạt động,
chạy `sudo bash /opt/tx3-panel/install.sh --rollback` từ máy TX3. Tùy chọn
này dùng đường dẫn snapshot do installer ghi, đồng thời giữ nguyên cấu hình
và dữ liệu vận hành như hàng đợi, mật khẩu và backup. Phục hồi toàn bộ hệ
thống dùng quy trình riêng trong [Recovery](../docs/07-RECOVERY.md).

### Cập nhật bộ TX3

Từ v1.4.8, bản phát hành Panel mới mang bộ TX3 trong chính gói có chữ ký.
Nút **Cập nhật** dùng gói này cho Panel, Monitor, Backup và Recovery,
cùng các công cụ Home Server do TX3 quản lý nếu đã cài. Installer lưu
snapshot cục bộ và giữ trạng thái timer. **Quay lại** dùng snapshot của
cả bộ TX3 khi lần cài trước là cập nhật suite.

Trước khi nâng cấp một Backup đang chạy, chuyển cấu hình rclone sang
file root-owned 0600 và khởi tạo hoặc phục hồi registry AES theo
[hướng dẫn Backup](../backup/README.md). Thiếu cấu hình hoặc registry
hợp lệ sẽ chặn thay runtime Backup. Trên máy chưa cài Backup, suite
chỉ stage timer cho đến khi người quản trị hoàn tất cấu hình.

Mã firewall và SSH hardening đi kèm gói. Firewall đã có cấu hình
tương thích sẽ được cập nhật file trên đĩa. Hệ thống chờ thao tác kích
hoạt riêng đối với chính sách mạng mới và máy còn cấu hình legacy.
Những thành phần chạy trên Apps Script, Sheets hay dịch vụ bên thứ ba
thuộc quy trình cập nhật riêng.


Với bản phát hành chỉ thay đổi Control Panel, pipeline có thể thêm gói vá
Panel có chữ ký dựa trên bản stable trước đó. Máy đã cài đúng suite nền
tự chọn gói nhỏ này. Các runtime Monitor, Backup và Recovery giữ nguyên
khi cài vá Panel. Khi bỏ qua phiên bản, thiếu gói vá đã ký hoặc có thay
đổi ngoài Panel, trình cập nhật chọn gói suite đầy đủ. Bản vá đóng gói
theo thành phần, giúp quy trình kiểm tra và Quay lại dùng cùng installer.
