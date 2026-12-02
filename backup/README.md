# 06 — Sao lưu Google Drive mã hóa bằng Rclone Crypt

**Cấu hình đã nghiệm thu 02/12/2026:** backup cục bộ `/var/backups/tx3`, remote Rclone `backupcrypt:` trỏ tới `gdrive:TX3-Backup`, mã hóa tên file/thư mục và nội dung bằng Crypt, giữ bản local 7 ngày và cloud 30 ngày, backup lúc 03:00. Mỗi archive khoảng 157 KiB ở thời điểm đo. 03 bản đã upload/kiểm tra trùng khớp, 0 differences.

**Phạm vi:** sao lưu **cấu hình và state**, không phải image nguyên eMMC, không sao lưu nhị phân ASF, distro, kernel hay toàn bộ thư mục home. Sau lỗi eMMC phải cài lại OS/ASF và khôi phục file cần thiết.

## 1. Cài Rclone — TX3

```bash
sudo apt update
sudo apt install -y rclone
rclone version
```

Máy nghiệm thu dùng `rclone v1.60.1-DEV`. Rclone bản khác có thể có khác biệt về giao diện cấu hình.

## 2. Tạo remote `gdrive` với máy Windows có browser

```bash
rclone config
```

Chọn `n` (new remote), tên `gdrive`, storage `drive`, dùng tài khoản Google của bạn, cấp scope **drive.file** như cấu hình hiện tại. Vì TX3 headless, nếu rclone không thể mở browser, thực hiện hướng dẫn `rclone authorize "drive"` **trên Windows với Rclone cài sẵn** rồi paste token lên TX3 thông qua terminal; không paste token lên chat/GitHub. **Chỉ dùng đúng lệnh authorize và chuỗi scope do phiên rclone config trên TX3 yêu cầu**; các bản Rclone có thể yêu cầu tham số bổ sung.

Bản nghiệm thu đang dùng OAuth Client mặc định của Rclone; trong quá trình cấu hình từng gặp HTTP 403 `RATE_LIMIT_EXCEEDED` (quota dự án dùng chung), sau đó upload thành công khi hạ tốc độ request. Tạo OAuth Client riêng là **tùy chọn**, không cần làm khi đang ổn định.

Tạo thư mục `TX3-Backup` trên Google Drive qua browser; kiểm quyền bằng:

```bash
rclone lsd gdrive:
```

Nếu scope `drive.file` không thấy thư mục tạo qua browser, tạo thư mục thông qua chính remote:

```bash
rclone mkdir gdrive:TX3-Backup
rclone lsd gdrive:
```

Nếu đã có thư mục, **không tự tạo thêm thư mục trùng tên**; sử dụng ID/root_folder_id nếu cần sau khi đối chiếu.

## 3. Thêm remote mã hóa `backupcrypt`

Chạy `rclone config` → New remote → tên `backupcrypt` → loại `crypt` → remote gốc `gdrive:TX3-Backup`. Bật filename encryption và directory-name encryption theo lựa chọn trong phiên cài đặt. Sinh **mật khẩu crypt mạnh** và **salt riêng**, cất độc lập với file Rclone config; mất cả hai thì không thể khôi phục.

```bash
rclone lsd backupcrypt:
rclone lsl backupcrypt:
```

**Không upload bản sao chưa mã hóa** qua `gdrive:`. `rclone crypt` sử dụng XSalsa20-Poly1305, không phải AES. `rclone.conf` lưu cả token OAuth và mật khẩu crypt ở dạng obfuscated, **không** phải kho bí mật an toàn.

## 4. Chuẩn bị backup script và systemd

Mã `/opt/tx3-backup/backup.sh` và unit backup đang chạy trên TX3 **chưa được đưa vào repo**. Để tái tạo chính xác, phải đọc bản hiện hành trên thiết bị. Ví dụ cấu trúc dưới đây là **mẫu tham khảo an toàn**, không giả mạo bản script đã nghiệm thu.

```bash
sudo mkdir -p /opt/tx3-backup /var/backups/tx3
sudo chmod 700 /opt/tx3-backup /var/backups/tx3
```

Script thực tế có các pha: khóa `flock /run/lock/tx3-backup.lock` → dừng tạm timer monitor/ASF → tar các đường dẫn cấu hình và state → kiểm danh sách archive → phục hồi dịch vụ bằng cleanup trap → upload `rclone copy` → xác minh `rclone check --one-way --download` → xóa bản local >7 ngày → cloud >30 ngày. Các đường dẫn cần bảo vệ:
- `/opt/asf/config` (có thông tin Steam — nhạy cảm);
- `/opt/tx3-asf-monitor` và `/etc/tx3-asf-monitor` (chứa HMAC secret);
- `/var/lib/private/tx3-asf-monitor` (state/queue);
- unit `asf.service`, `tx3-asf-monitor.service` và `.timer`;
- tùy chọn: SSH hardening, hostname/hosts, cấu hình DNS và bản thân backup script/unit.

**Quan trọng:** dù backup trên Drive mã hóa, file `.tar.gz` **cục bộ không mã hóa riêng**. Chỉ root được đọc, không copy hoặc upload `.tar.gz` lên GitHub/Google Drive thường. Giữ root permissions `0700` folder/`0600` archive. Bản thân `rclone.conf` **không nằm trong archive theo danh sách hiện hành**; lưu riêng về PC.

Để cài trên máy *mới*, cần lấy bản đã kiểm tra từ TX3 hoặc viết script theo chính sách trên; đừng tự chạy một mẫu chưa test trên máy chứa tài khoản Steam. Hướng dẫn xuất bản script hiện tại một cách **không lộ bí mật** có ở [07 — Phục hồi](../docs/07-RECOVERY.md).

## 5. Ví dụ unit/timer để tham khảo

`/etc/systemd/system/tx3-backup.service`:

```ini
[Unit]
Description=TX3 Encrypted Cloud Backup
After=network-online.target
Wants=network-online.target

[Service]
Type=oneshot
ExecStart=/opt/tx3-backup/backup.sh
Nice=19
IOSchedulingClass=idle
UMask=0077
TimeoutStartSec=30min
```

`/etc/systemd/system/tx3-backup.timer`:

```ini
[Unit]
Description=Daily TX3 backup

[Timer]
OnCalendar=*-*-* 03:00:00
Persistent=true
AccuracySec=1min

[Install]
WantedBy=timers.target
```

**Chỉ bật timer sau khi script chạy thử PASS**, như trường hợp đã nghiệm thu:

```bash
sudo systemctl daemon-reload
sudo systemctl start tx3-backup.service
sudo journalctl -u tx3-backup.service -n 60 --no-pager
sudo systemctl enable --now tx3-backup.timer
systemctl list-timers tx3-backup.timer --no-pager
```

## 6. Giới hạn API, upload bù và kiểm tra

Khi upload Google Drive dùng chung gặp `403 RATE_LIMIT_EXCEEDED`, bản local vẫn được giữ, lệnh upload lại **không cần dừng ASF**:

```bash
sudo rclone --config /home/hung/.config/rclone/rclone.conf \
  copy /var/backups/tx3 backupcrypt: \
  --include 'tx3-*.tar.gz' --transfers 1 --checkers 1 \
  --tpslimit 1 --tpslimit-burst 1 \
  --retries 5 --retries-sleep 60s --low-level-retries 10 \
  --contimeout 15s --timeout 60s --progress
```

Xác minh bằng tải qua crypt:

```bash
sudo rclone --config /home/hung/.config/rclone/rclone.conf \
  check /var/backups/tx3 backupcrypt: --one-way --download \
  --checkers 1 --tpslimit 1
```

Kết quả nghiệm thu: `0 differences found`, `3 matching files` (02/12/2026 00:51:54). Tốc độ request thấp có thể khiến job mất vài phút, không phải lỗi. `rclone lsl backupcrypt:` hiển thị tên file đã giải mã; trên Drive thực sự tên mã hóa.

**Cảnh báo:** nếu script không chạy đủ các bước `rclone check` và dọn hết, timer `active` không chứng minh có bản sao online. Luôn kiểm log `BACKUP SUCCESS`, số file và ngày cập nhật.

## 7. Cất cấu hình giải mã trên Windows

Trên **PowerShell Windows** (đã có `ssh tx3`):

```powershell
$dir = "$env:USERPROFILE\Documents\TX3-Recovery"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
scp tx3:/home/hung/.config/rclone/rclone.conf "$dir\rclone.conf"
```

`rclone.conf` chứa credentials quan trọng: mã hóa thư mục `TX3-Recovery` (BitLocker/VeraCrypt/vault), sao lưu bản thứ hai ở nơi an toàn, giữ mật khẩu crypt/salt riêng nếu muốn. Không để file công khai hoặc commit vào repo.

Tiếp theo: [07 — Xử lý lỗi/khôi phục](../docs/07-RECOVERY.md).

## Backup V2 candidate (2026-12-02)
Source: backup.sh and systemd/ units. Modes: backup (default), sync (no ASF interruption), verify (no remote writes/prune). Baseline tx3-2026-12-02_030000.tar.gz is protected. Retention targets 2 local / 3 cloud plus baseline; TX3_PRUNE=1 is opt-in only after mock tests and owner UAT. No automatic pruning by default. Cloud failure preserves local archives. Existing live daily timer and script unchanged. Do not install until installer, rollback and retention tests are complete. Archive restore evidence is in ../control-panel/SYSTEM-CHECK.md. Keep rclone credentials and recovery keys outside repository.
