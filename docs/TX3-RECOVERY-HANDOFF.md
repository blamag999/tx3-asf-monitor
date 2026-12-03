> Bàn giao lịch sử, không dùng làm trạng thái hiện hành. Xem [Recovery](07-RECOVERY.md) và [Centralized update](CENTRALIZED-UPDATE.md).

# Prompt bàn giao cho phiên Codex mới

Sao chép phần dưới đây vào phiên mới. Đính kèm tài liệu [09-TX3-RECOVERY-DESIGN.md](09-TX3-RECOVERY-DESIGN.md) nếu checkout của phiên đó chưa có file.

---

Tiếp tục dự án TX3 từ repo `blamag999/tx3-asf-monitor`, nhánh `main`. Trước khi sửa, kiểm tra HEAD, trạng thái Git và thay đổi từ xa. Xem `docs/09-TX3-RECOVERY-DESIGN.md`, `docs/07-RECOVERY.md`, `backup/backup.sh`, installer Monitor/Control Panel và unit liên quan. Tôi muốn chuẩn bị bộ phục hồi hiện trạng TX3 với backup tự chạy và phục hồi bằng một lệnh ngay trên TX3.

**Trạng thái bàn giao:** thiết kế đã được duyệt, chưa sửa chức năng Backup V2, chưa tạo script phục hồi, chưa xuất `rclone.conf` lên Drive trong đợt này. Checkout lúc ghi tài liệu ở commit `0481ed89a33291ebf19ed08c871d9039a9deacfe`; nhánh main có thể đã tiến thêm. Owner đã gửi inventory từ TX3 ngày 02/12/2026. Thiết bị chạy Armbian 26.11.4 Bookworm ARM64, Panel `panel-v1.1.5`, Rclone `1.60.1+dfsg-2+b5`, Tailscale `1.104.7`. Bốn app dưới `/opt` là ASF, Monitor, Backup V2 và Panel. SSH từ cloud tới TX3 từng bị từ chối. Owner có thể SSH từ Termux trên Android qua `operator@tx3`. Nếu thiếu bằng chứng trên TX3, gom kiểm tra cần thiết thành một khối lệnh chỉ đọc, tránh in secrets và tiếp tục phần repo có thể làm.

**Quyết định đã chốt:**

- Lấy TX3 đang chạy làm nguồn. Chưa cần cài lại Armbian để chuẩn bị bản phục hồi. Sau sự cố, Armbian tương thích đã boot là điều kiện đầu vào. Không tạo image toàn bộ eMMC.
- Duy trì một script cài/phục hồi và một bản kê mở rộng theo dịch vụ. Khi phần mềm mới xuất hiện, ghi nguồn cài, chính sách phiên bản, state/cấu hình và unit cần giữ. Mã riêng chỉ còn trên TX3 phải được đối chiếu và lưu ở nguồn đã loại bí mật trước khi thu hẹp archive. `apt-mark showmanual` có nhiều gói nền; dùng làm căn cứ đối chiếu, không cài mù cả danh sách.
- ASF dùng bản ARM64 ổn định tương thích, không cần giữ đúng phiên bản. Lưu cấu hình bot và thông tin xác thực Steam cần thiết, bỏ log/cache/lịch sử farm. Đừng chạy `ArchiSteamFarm --version` trên TX3 đang farm. Lưu Monitor config và hàng đợi khi cần, Panel password hash, HTTPS LAN, public key xác minh Release và CA/key nếu giữ chứng chỉ hiện tại. Kiểm tra riêng OpenVPN/vnStat/cron/rc-local có dữ liệu của owner hay chỉ được bật mặc định.
- Snapshot lưu cấu hình, state, khóa cần thiết, lịch timer/cron, drop-in và trạng thái tự khởi động thực sự. Bỏ log, cache, file tạm và binary có thể tải lại. `rclone.conf` hiện hành lưu riêng dưới dạng file gốc trong thư mục Google Drive riêng tư ngoài Crypt theo quyết định owner. Không in, commit hoặc gửi các token/khóa vào chat. Khóa ký Release riêng ở nơi ký.
- Ưu tiên tự động trên TX3: giữ timer Backup V2 lịch ngày 1 hằng tháng 03:00 `Persistent=true`, lên lịch sau thay đổi quan trọng, tránh chạy trùng. Giữ baseline `tx3-2026-12-02_030000.tar.gz`, retention baseline + 2 local/+3 cloud và không prune khi upload/verify lỗi. Không thao tác xóa với dữ liệu thật để thử.
- Phục hồi sau khi owner đưa `rclone.conf` riêng lên TX3: một lệnh tự cài Rclone tối thiểu, mở Crypt, chọn/tải snapshot đã xác minh, cài phần mềm từ nguồn online, chép dữ liệu đúng quyền, xác minh dịch vụ rồi bật lại lịch. Lỗi phải dừng có thông tin cụ thể, cho phép chạy lại. Cấp quyền OAuth/Tailscale/Steam lại nếu cần.

**Việc cần làm tiếp:** thiết kế và triển khai bản kê theo dịch vụ, kiểm kê dữ liệu TX3 còn thiếu, mở rộng snapshot theo bản kê và bổ sung trình phục hồi một lệnh. Ưu tiên kiểm thử targeted với dữ liệu giả lập, gồm lỗi download/verify, thiếu nguồn, bảo vệ baseline và retry. Báo riêng trạng thái đã kiểm thử trên cloud, đã cài trên TX3 và đã phục hồi thành công. Chỉ ghi kết quả có bằng chứng. Không thay đổi ASF, Monitor hay mạng đang chạy chỉ để thử. Nếu cần owner chạy trên Android, gom các bước tương thích thành một lượt.

**Quy trình bàn giao đã chốt:** Khi hoàn tất phần việc, kiểm tra, commit và push lên `main` trước khi báo hoàn tất để tránh thất lạc. Giữ các thay đổi có sẵn từ người khác. Nếu bị chặn ở bước push, ghi rõ commit và lý do.

---
