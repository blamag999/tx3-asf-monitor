# 07 — Vận hành, xử lý sự cố, phục hồi khi thiết bị hỏng

> Baseline trước security hardening. ZIP mới dùng Drive trực tiếp; các lệnh `backupcrypt:`/TAR dưới đây chỉ áp dụng kho legacy. Xác định remote/format thực tế trước khi chạy. AES recovery chưa phát hành. Xem [Backup](../backup/README.md) và [Security plan](SECURITY-IMPLEMENTATION-PLAN.md).

## 1. Kiểm tra tổng hợp — TX3 SSH

```bash
systemctl is-active asf
systemctl is-active tailscaled
systemctl is-active tx3-asf-monitor.timer
systemctl is-active tx3-backup.timer
systemctl is-enabled tx3-backup.timer
systemctl list-timers --all --no-pager
free -h
df -h /
sudo ls -lh /var/backups/tx3/
rclone lsl backupcrypt:
sudo journalctl -u tx3-backup.service -n 35 --no-pager
sudo journalctl -u tx3-asf-monitor.service -n 25 --no-pager
```

Timer là lịch; sau khi oneshot hoàn tất thành công, service thường `inactive`, **không phải hỏng**. Dấu hiệu backup online thành công: `BACKUP SUCCESS`, `0 differences found`, `N matching files` và cloud có file mới.

## 2. Hướng dẫn xử lý lỗi theo triệu chứng

| Hiện tượng | Kiểm tra | Cách xử lý |
|---|---|---|
| Không SSH được | Router LAN, IP, `tailscale status`, `systemctl status ssh` | Thử HDMI/console, LAN trước; không reset OS ngay |
| ASF không `active` | `journalctl -u asf -n 80` | Phụ thuộc libicu, cấu hình JSON, quyền `/opt/asf`; khởi động sau khi sửa |
| ASF `active` nhưng không farm | ASF UI qua tunnel, bot login, Steam Guard | Xác thực Steam và điều kiện thẻ; không khởi động trùng instance |
| Monitor không có dữ liệu | `journalctl -u tx3-asf-monitor.service`, `timedatectl`, Google deployment | Kiểm secret `KEY_tx3`, mạng, đúng `/exec`; giữ state queue |
| Cloud backup lỗi 403 | `journalctl -u tx3-backup.service` | Giữ bản local, upload trực tiếp với `--tpslimit 1` và retry |
| Nhiệt độ tăng | Cảm biến, thông gió, tải | Tắt máy nếu quá nóng/không ổn định, kiểm nguồn và tản nhiệt |
| Ổ gần đầy | `df -h /`, `du -sh /var/backups/tx3` | Kiểm retention, logs; không xóa thư mục state/ASF tùy tiện |

## 3. Phục hồi từng file từ Google Drive (tránh ghi đè ngay)

**Chuẩn bị:** máy Linux mới đã cài Rclone, có bản `rclone.conf` được lưu ngoài TX3 và có quyền truy cập Google Drive. Không cần còn thiết bị cũ.

```bash
mkdir -p "$HOME/tx3-restore"
rclone --config "$HOME/.config/rclone/rclone.conf" lsl backupcrypt:
rclone --config "$HOME/.config/rclone/rclone.conf" copyto \
  backupcrypt:tx3-YYYY-MM-DD_HHMMSS.tar.gz \
  "$HOME/tx3-restore/tx3-backup.tar.gz"
tar -tzf "$HOME/tx3-restore/tx3-backup.tar.gz" | head -60
```

Thay tên đúng từ danh sách. **Không** giải nén archive của nguồn chưa tin cậy trực tiếp vào `/`. Kiểm tra tên từng path, symlink và nội dung trước khi áp dụng:

```bash
mkdir -p "$HOME/tx3-restore/extracted"
tar -xzf "$HOME/tx3-restore/tx3-backup.tar.gz" \
  -C "$HOME/tx3-restore/extracted" --no-same-owner
find "$HOME/tx3-restore/extracted" -maxdepth 5 -type f | head -50
```

Chỉ phục hồi các file có thể đối chiếu, quyền/chủ sở hữu chính xác. Nếu cần đưa lại ASF config: **dừng ASF trước khi ghi**, đặt chủ sở hữu là user chạy ASF; kiểm lại sau khi start. Với state của monitor: **dừng monitor timer/service**, đối chiếu path của `StateDirectory` và quyền dynamic user (không hardcode UID), chỉ chép file sau khi xác định đúng mục tiêu. Cách an toàn hơn khi chưa hiểu DynamicUser là giữ state mới thay vì cố chép đè vào `/var/lib/private`.

## 4. Khôi phục toàn bộ sau khi hỏng eMMC

1. Chuẩn bị microSD boot được theo [01 — Armbian](../armbian/README.md), boot và xác minh đúng thiết bị.
2. Chuyển OS sang eMMC (nếu đã xác minh phần cứng/boot), tạo user có sudo, SSH, timezone [02](../armbian/SSH.md).
3. Cài ASF ARM64 từ nguồn **chính thức** theo [03](../asf/README.md); chưa bật bot/ASF cho tới khi khôi phục đúng config đã kiểm.
4. Cài Rclone trên TX3, chép `rclone.conf` từ backup an toàn vào `~/.config/rclone/rclone.conf` (chmod 600), kiểm `rclone lsl backupcrypt:`.
5. Tải bản archive mã hóa qua remote; giải nén vào folder cách ly và **đọc nội dung trước khi chép vào vị trí hệ thống** như mục 3.
6. Dừng dịch vụ liên quan, phục hồi `/opt/asf/config`, `/etc/tx3-asf-monitor/config.json`, mã nguồn monitor/unit nếu đúng phiên bản, SSH hardening và DNS từng phần, bảo toàn file nhạy cảm và permissions. Với AdGuard Home, dùng quy trình ở mục 7; không chép binary hoặc credential từ nguồn chưa xác minh.
7. Cài lại Tailscale và đăng nhập vào tailnet; nếu muốn nhận lại IP/hostname cũ, thực hiện quản lý thiết bị qua Tailscale.
8. Kiểm monitor trên Sheets, kiểm ASF UI và Steam Guard; nếu có dữ liệu queue cũ phải hiểu giới hạn 24h mới khôi phục.
9. Cài lại script/unit backup từ bản đã kiểm tra, khôi phục `rclone.conf`, **chạy thủ công thành công rồi mới bật timer**.
10. Đối chiếu [08 — checklist](08-ACCEPTANCE.md), reboot và xác minh autostart.

**Không thể khôi phục 1:1 image OS từ tar cấu hình;** cần cài lại bản Armbian tương thích. Khi mất mật khẩu Crypt và không có `rclone.conf` phục hồi, dữ liệu cloud có thể không giải mã được.

## 5. Lấy tài liệu backup script từ máy hiện tại, không đưa bí mật lên GitHub

Để cập nhật repo thành một bản cài đặt có thể tự động hóa hoàn toàn, cần kiểm kê `/opt/tx3-backup/backup.sh` và `/etc/systemd/system/tx3-backup.*` **trực tiếp trên TX3**, bỏ các path/credential/hostname riêng tư nếu có. **Không** copy `rclone.conf` hoặc nội dung `/etc/tx3-asf-monitor/config.json` vào repo. Nếu đưa script mẫu vào repo sau này, cần test việc restart ASF/monitor khi tar thất bại, không xóa cloud khi upload/check lỗi và bảo vệ thông tin nhạy cảm.

## 6. Bảo trì có kiểm soát

- Mỗi tuần: đọc log backup, đối chiếu file cloud/local, kiểm Dashboard và hàng đợi.
- Mỗi tháng: kiểm lỗi bảo mật hệ điều hành, phiên bản ASF/Tailscale/Rclone; backup trước nâng cấp, tránh tự ý thay kernel/bootloader của TV box.
- Mỗi 3–6 tháng: thử tải **một** archive và giải nén cách ly, xác nhận file có thể đọc; không cần ghi đè lên máy đang chạy.
- Không cần reboot định kỳ nếu dịch vụ và nhiệt độ bình thường.

Tiếp: [08 — Nghiệm thu](08-ACCEPTANCE.md). Phương án một lệnh đã chốt được ghi tại [09 — Thiết kế phục hồi tự động](09-TX3-RECOVERY-DESIGN.md). Hướng dẫn trên vẫn là quy trình hiện hành.

## Kiểm kê và kiểm chứng snapshot trong thư mục staging

Chạy `sudo bash recovery/inventory.sh` trên TX3 để lấy một lượt thông tin về
phiên bản gói, unit, timer và quyền file. Script chỉ in metadata. Danh sách
`pending_inventory` trong `backup/registry.json` ghi các dịch vụ cần đối chiếu
trước khi xác định dữ liệu phục hồi.

Snapshot mới mang `.tx3/manifest.json` và `.tx3/registry.json`. Manifest ghi
đường dẫn được chọn và trạng thái systemd tại thời điểm sao lưu. Archive cũ
vẫn dùng được với quy trình xác minh và retention hiện hành.

Có thể kiểm tra hoặc giải nén archive vào một thư mục staging mới bằng
`python3 recovery/stage.py ARCHIVE --sha256 TRUSTED_DIGEST --stage NEW_DIRECTORY`.
Lấy SHA-256 từ nguồn độc lập đã xác minh. Bỏ `--stage` để chỉ kiểm tra. Công cụ
dùng registry từ bộ mã đang chạy, kiểm tra dữ liệu bắt buộc và từ chối symlink,
hard link, file đặc biệt, đường dẫn vượt thư mục và file ngoài registry.
File trong staging chỉ cấp quyền truy cập cho người chạy lệnh.

Có thể dùng `--no-start` với installer Monitor và Panel, và
`--fresh --no-start` với Backup trên thiết bị mới đã đặt baseline đúng SHA-256.
Xem trạng thái nghiệm thu trong [08 — Acceptance](08-ACCEPTANCE.md).

Sau một lượt backup hoàn tất xác minh, Backup công bố `verified.sha256` trong
Crypt. Trình phục hồi đối chiếu catalog với danh sách archive hiện còn trên
Crypt. Dùng `bash recovery/recover.sh --rclone-conf ~/rclone.conf --verify-only`
để tải và kiểm tra snapshot đã xác minh gần nhất. Dùng `--dry-run` để xem lựa
chọn, `--stage-only` để giải nén vào thư mục riêng, hoặc `--resume` để chạy lại
snapshot đã có checkpoint. Có thể chọn archive cũ bằng `--snapshot NAME` cùng
`--sha256 DIGEST` nếu catalog chưa ghi digest. Quy trình tự động cài đặt và áp cấu hình từ staging cần nghiệm thu trên thiết bị hoặc ổ thử.

Installer Backup bật `tx3-backup-queue.timer` khi nâng cấp. Yêu cầu do
`sudo /opt/tx3-backup/backup.sh request` tạo được lưu dưới thư mục backup,
gom trong 15 phút và giữ lại khi backup gặp lỗi hoặc lock đang bận. Lịch
backup định kỳ hằng tháng vẫn sử dụng timer riêng. Installer Monitor và Panel
gửi yêu cầu sau khi cài thành công nếu timer hàng đợi đang chạy.

### Phục hồi hệ thống trên Armbian

Trên TX3 mới boot Armbian Bookworm ARM64, đặt `rclone.conf` do chủ máy tải
về ở nơi riêng (quyền `0600`). Chạy lệnh từ bộ mã Recovery đã xác minh:

```bash
sudo bash recovery/recover.sh --rclone-conf "$HOME/rclone.conf"
```

Dùng `--resume` cùng cấu hình nếu quá trình cài đặt bị gián đoạn. Engine kiểm
SHA-256 snapshot và baseline, tải bộ cài Panel/Suite có chữ ký, cài ASF
ARM64 6.3.11.7 có SHA-256 ghim, và chạy thử dịch vụ trước khi bật timer.
Monitor dùng mã được giữ trong snapshot khi chưa biết commit cài trên máy
nguồn. Giữ nguyên SSH, hostname và mạng của máy mới. Các dịch vụ ngoài
registry cần xác minh riêng. Cần xác thực lại Steam Guard, Tailscale hoặc
Google OAuth nếu dịch vụ yêu cầu.

### Bản gốc rclone.conf trên Drive

Tạo một thư mục My Drive riêng chỉ owner có quyền. Thêm remote Drive tên
`tx3recovery` trỏ đúng ID thư mục bằng `root_folder_id`, tách khỏi remote
Crypt. Backup kiểm ACL Drive, tải nguyên byte của cấu hình lên một file theo
SHA-256 và đọc lại trước khi cập nhật `recovery.json`. File trong trường
`current` là bản mới nhất, `previous` là bản đã xác minh trước đó. Khi khôi
phục, tải file được chỉ định qua giao diện Google Drive, đặt lại tên
`rclone.conf` và giữ quyền truy cập riêng. Khi thiếu remote, Backup báo
chưa cấu hình. Khi Drive từ chối quyền hoặc xác minh thất bại, Backup giữ
archive và báo lỗi trong Control Panel.

## 7. Backup và phục hồi AdGuard Home

Registry bắt buộc snapshot có `AdGuardHome.yaml`, thư mục `data/filters`, unit
AdGuard, unit/script firewall và ghi nhận mọi drop-in hiện có. Backup dừng riêng
`AdGuardHome.service` để YAML/bộ lọc nhất quán, giữ firewall đang áp dụng, rồi
khôi phục đúng trạng thái chạy trước đó. File cấu hình và bộ lọc chỉ nằm trong
archive Crypt, được tạo với `umask 077`; không đưa credential vào Git hoặc log.
Blocky không thuộc registry và không được phục hồi.

Sau khi tải snapshot và kiểm SHA-256 bằng `recover.sh`, giải nén cách ly:

```bash
sudo bash recovery/recover.sh --rclone-conf /etc/tx3-backup/rclone.conf --stage-only
sudo bash recovery/restore-adguard.sh /duong-dan/staging-da-xac-minh
```

`restore-adguard.sh` chỉ chạy trên Armbian ARM64, tải asset chính thức
`AdGuardHome_linux_arm64.tar.gz` phiên bản `v1.0.1`, kiểm SHA-256 đã ghim trước
khi giải nén, và từ chối link/path nguy hiểm. Script đặt YAML và filters quyền
root-only, cài lại unit/drop-in/firewall từ snapshot, kiểm unit, rồi khởi động
`tx3-adguard-firewall.service` trước `AdGuardHome.service`. Nếu bất kỳ bước nào
lỗi, file cũ và trạng thái chạy trước đó được rollback. Sau restore phải kiểm
DNS TCP/UDP, UI nội bộ, negative-client và reboot theo
[AdGuard Home UAT](ADGUARD-HOME-UAT.md); script không merge hoặc deploy.
