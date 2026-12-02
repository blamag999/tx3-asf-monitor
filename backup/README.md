# 06 — Sao lưu Google Drive mã hóa bằng Rclone Crypt

**Backup V2** chạy ngày 1 hằng tháng lúc 03:00 theo giờ TX3, với `Persistent=true`. Local `/var/backups/tx3` giữ baseline và 2 bản mới nhất. Remote Rclone Crypt `backupcrypt:` giữ baseline và 3 bản mới nhất. Mã triển khai ở commit `db952733335c40f24d59f2cf90df3143048628dc`. Kiểm thử targeted PASS 10/10. Trạng thái thiết bị ghi tại [SYSTEM-CHECK.md](../control-panel/SYSTEM-CHECK.md#11-backup-v2--tx3-01).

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

## 4. Chế độ vận hành

| Lệnh dưới quyền root | Thao tác |
|---|---|
| `/opt/tx3-backup/backup.sh backup` | Tạo archive rồi đồng bộ, xác minh và áp dụng retention |
| `/opt/tx3-backup/backup.sh sync` | Đồng bộ archive có sẵn, xác minh và áp dụng retention |
| `/opt/tx3-backup/backup.sh verify` | Xác minh archive local/cloud, chỉ đọc |

`sync` và `verify` không dừng ASF hay Monitor. `backup` khôi phục dịch vụ trước khi liên hệ Drive. Tất cả chế độ dùng chung khóa `/run/lock/tx3-backup.lock`. Có thể chạy `sudo env TX3_PRUNE=0 /opt/tx3-backup/backup.sh sync` để đồng bộ và xác minh mà bỏ qua retention.

Baseline cố định là `tx3-2026-12-02_030000.tar.gz`. Script đối chiếu SHA-256 local với digest đã nghiệm thu và so sánh byte với bản Crypt. Archive local chỉ được xóa sau khi xác minh bản cloud trùng byte. Archive chỉ có trên cloud được tải qua Crypt và kiểm tra gzip/tar trước khi xét xóa. Lỗi upload, inventory hoặc verify chặn toàn bộ lượt prune. Nếu thứ tự archive lệch giữa hai kho, bản cloud còn tên tương ứng ở local được giữ; trong trường hợp đó cloud có thể vượt định mức. Chỉ chạy một tiến trình ghi vào cùng remote.

Archive local chứa dữ liệu cấu hình nhạy cảm. Giữ thư mục local ở quyền `0700`, archive ở quyền `0600`, và sao lưu `rclone.conf` riêng theo mục 7.

## 5. Cài đặt và nghiệm thu trên TX3

Chạy khối sau trong Bash tại checkout trên TX3. Installer yêu cầu timer V1 đang enabled/active và lưu script cùng hai unit cũ trong `/var/backups/tx3-v1-config.*`. Nếu bước cài đặt thất bại, installer thử khôi phục ba file và khởi động lại timer V1, đồng thời báo đường dẫn bản sao nếu rollback bị lỗi. Lưu lại đường dẫn mà installer in ra.

```bash
set -euo pipefail
git pull --ff-only origin main
git rev-parse HEAD
git merge-base --is-ancestor db952733335c40f24d59f2cf90df3143048628dc HEAD
python3 -B -m unittest discover -s backup/tests -v
sudo bash backup/install.sh

systemctl is-enabled tx3-backup.timer
for unit in tx3-backup.timer asf.service tx3-asf-monitor.timer; do
  systemctl is-active "$unit"
done
systemctl show tx3-backup.timer -p TimersCalendar -p Persistent -p NextElapseUSecRealtime
systemctl list-timers tx3-backup.timer --no-pager
sudo /opt/tx3-backup/backup.sh sync
sudo /opt/tx3-backup/backup.sh verify

base=tx3-2026-12-02_030000.tar.gz
pattern='^tx3-[0-9]{4}-[0-9]{2}-[0-9]{2}_[0-9]{6}\.tar\.gz$'
local_names=$(sudo find /var/backups/tx3 -maxdepth 1 -type f -printf '%f\n' | grep -E "$pattern" | LC_ALL=C sort)
cloud_names=$(sudo rclone --config /home/hung/.config/rclone/rclone.conf \
  lsf --files-only --tpslimit 1 backupcrypt: | grep -E "$pattern" | LC_ALL=C sort)
grep -Fxq "$base" <<< "$local_names"
grep -Fxq "$base" <<< "$cloud_names"
test "$(wc -l <<< "$local_names")" -le 3
test "$(wc -l <<< "$cloud_names")" -le 4
printf 'Local\n%s\nCloud\n%s\n' "$local_names" "$cloud_names"

for unit in asf.service tx3-asf-monitor.timer; do
  systemctl is-active "$unit"
done
systemctl show tx3-backup.service -p Type
systemctl list-unit-files 'tx3-backup*' --no-pager
sudo journalctl -u tx3-backup.service -n 30 --no-pager
# Chỉ xóa trạng thái failed cũ nếu log xác nhận đó là lỗi quota đã xử lý ở mục 9.
if systemctl is-failed --quiet tx3-backup.service; then
  echo 'Xem journal và đối chiếu SYSTEM-CHECK.md mục 8–9 trước khi reset-failed.'
  exit 1
fi
```

Đối chiếu lịch ngày 1 lúc 03:00 và `Persistent=yes`, xác nhận service backup là `oneshot`, hai dịch vụ hoạt động và inventory đúng định mức. Nếu journal chỉ còn lỗi quota cũ đã xử lý và hai lệnh V2 đã PASS, chạy `sudo systemctl reset-failed tx3-backup.service` rồi xác nhận lại trạng thái. Nếu phát sinh lỗi mới, lưu lỗi và giữ trạng thái mở của TX3-01.

## 6. Kiểm thử và lỗi API

Chạy `python3 -B -m unittest discover -s backup/tests -v` tại gốc repo. Bộ test dùng archive tổng hợp và systemctl/Rclone giả lập cho các ca lỗi. Ca tích hợp Crypt dùng Rclone thật với kho tạm trên đĩa.

Khi Drive trả quota/HTTP 403, giữ archive local và chạy lại `sync` sau khi API phục hồi. Dùng `verify` để xác minh độc lập. Client ID Drive mặc định và cấu hình Crypt hiện hữu được giữ. Luôn đối chiếu exit code của lệnh với log và inventory.

## 7. Cất cấu hình giải mã trên Windows

Trên **PowerShell Windows** (đã có `ssh tx3`):

```powershell
$dir = "$env:USERPROFILE\Documents\TX3-Recovery"
New-Item -ItemType Directory -Force -Path $dir | Out-Null
scp tx3:/home/hung/.config/rclone/rclone.conf "$dir\rclone.conf"
```

`rclone.conf` chứa credentials quan trọng: mã hóa thư mục `TX3-Recovery` (BitLocker/VeraCrypt/vault), sao lưu bản thứ hai ở nơi an toàn, giữ mật khẩu crypt/salt riêng nếu muốn. Không để file công khai hoặc commit vào repo.

Tiếp theo: [07 — Xử lý lỗi/khôi phục](../docs/07-RECOVERY.md).
