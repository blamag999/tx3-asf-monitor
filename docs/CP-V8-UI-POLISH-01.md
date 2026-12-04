# ROLE: Lead Implementer / Release Integrator

**Task:** CP-V8-UI-POLISH-01

**Repository:** `blamag999/tx3-asf-monitor`

**Owner decision:** APPROVED — IMPLEMENT & RELEASE

## 1. Objective

Hoàn thiện giao diện CP V8 theo kết quả UAT thực tế và toàn bộ yêu cầu F01–F15 đã được Owner duyệt.

Giữ nguyên nhận diện CP V8, kiến trúc nhẹ, cơ chế đăng nhập Armbian PAM và các nghiệp vụ backend đang hoạt động.

Không tiếp tục phát triển Cockpit hoặc PCP.

Thực hiện toàn bộ công việc trong một đợt tích hợp, kiểm thử và phát hành OTA có chữ ký.

## 2. Baseline

- Đọc AGENTS.md nếu có.
- Xác minh HEAD, nhánh tích hợp CP V8 và release panel-v mới nhất.
- Sử dụng baseline đã triển khai và nghiệm thu gần nhất.
- Không quay lại baseline cũ làm mất các hotfix installer, API, permissions, authentication hoặc Backup & Recovery.
- Xác định phiên bản release tiếp theo theo GitHub Releases thực tế.
- Lưu task này tại `docs/CP-V8-UI-POLISH-01.md`.

## 3. Cấu trúc điều hướng cuối cùng — F14, F15

Sidebar chỉ giữ đúng ba tab:

| VI | EN |
|---|---|
| Tổng quan | Overview |
| Hệ thống | System |
| Bảo trì | Maintenance |

- Bỏ tab Dịch vụ độc lập.
- Gộp Dịch vụ vào Hệ thống.
- Gộp Backup & Recovery vào Bảo trì.
- Không thêm tab hoặc menu con không cần thiết.
- Giữ nguyên Dashboard Tổng quan đã duyệt.
- Không đưa Dashboard Cockpit trở lại.

## 4. Trang Hệ thống — F08, F09, F14

Trang Hệ thống gồm đúng ba card theo thứ tự:

### Card 1 — Cấu hình hệ thống / System settings

Bố trí compact theo ba nhóm:

```text
Cấu hình hệ thống

Tên máy    [Home-Server                    ] [Lưu]

Múi giờ    [Asia/Ho_Chi_Minh               ] [Lưu]
Đồng bộ giờ tự động                           ON

Wi-Fi                 OFF    Bluetooth       OFF
```

Yêu cầu:

- Tên máy và múi giờ nằm trên hai hàng riêng.
- Nhãn, ô nhập liệu và nút Lưu căn chỉnh đồng nhất.
- Đồng bộ giờ tự động thuộc nhóm múi giờ.
- Wi-Fi và Bluetooth nằm cùng một hàng.
- Không tạo card Wireless Connectivity riêng.
- Wi-Fi/Bluetooth có thể bật/tắt độc lập, không phụ thuộc backup, restore point hoặc ownership.
- Đọc lại trạng thái thực tế sau mỗi thao tác.
- Cảnh báo nguy cơ mất kết nối khi tắt Wi-Fi.
- Không hiển thị cảnh báo dài thường trực.

### Card 2 — Tối ưu hệ thống / System optimization

Giữ ba chức năng:

- CPU Frequency.
- Persistent Journal.
- Journal NoCoW.

Hiển thị tên, mô tả ngắn gọn và trạng thái thực tế.

Bảo toàn cơ chế an toàn và rollback của các tính năng tối ưu hệ thống.

Không tích hợp PCP.

### Card 3 — Dịch vụ / Services

Trình bày dạng bảng compact:

```text
Tên dịch vụ          Hoạt động    Tự khởi động

ArchiSteamFarm           ON            ON      ⋮
ASF Monitor              ON            ON

Gửi thống kê AdGuard tới Personal Hub         ON
```

- Các công tắc thẳng cột.
- Không lặp trạng thái bằng nhiều nhãn không cần thiết.
- Sử dụng tên dễ đọc; tên systemd kỹ thuật đưa vào tooltip.
- Thay Thao tác khác bằng menu ⋮.
- Bảo toàn toàn bộ nghiệp vụ quản lý dịch vụ hiện hữu.

### Power actions

- Bỏ nút Reboot và Shutdown hiển thị trực tiếp.
- Đưa cả hai vào menu ⋮ cạnh nút Làm mới trên Page Header.
- Mở modal xác nhận giữa màn hình.
- Không thực hiện thao tác khi chưa xác nhận.

## 5. Trang Bảo trì — F02–F05, F15

Bố trí sáu card theo thứ tự sau, hai cột trên desktop, một cột trên mobile:

| Cột trái | Cột phải |
|---|---|
| Sao lưu và phục hồi | Lưu trữ đám mây |
| Mã hóa bản sao lưu | Khóa khôi phục |
| Bảo trì định kỳ | Cập nhật phần mềm |

Nhật ký hoạt động nằm cuối trang, mặc định thu gọn.

### Card 1 — Sao lưu và phục hồi / Backup & recovery

- Lần sao lưu gần nhất.
- Trạng thái Local và Cloud.
- Sao lưu ngay.
- Đồng bộ.
- Xác minh.
- Danh sách bản sao.
- Lịch sao lưu ON/OFF.
- Baseline và thao tác thay đổi.

Archives phải hiển thị dạng danh sách hoặc bảng có cấu trúc, không sử dụng console output dài.

Các thông tin cần thiết gồm tên file, thời gian, trạng thái Local/Cloud, mã hóa, xác minh và baseline.

Restore/Delete đặt trong menu thao tác phù hợp, có modal xác nhận.

### F05 — Baseline consistency

Khắc phục tình trạng phía trên hiển thị baseline nhưng phía dưới lại báo thiếu baseline.

- Dùng chung một nguồn trạng thái.
- Phân biệt configured, available, verified và missing.
- Không báo lỗi nếu baseline thực tế hợp lệ.
- Bảo toàn cơ chế bảo vệ baseline.

### Card 2 — Lưu trữ đám mây / Cloud storage

Tách toàn bộ cấu hình Rclone thành card riêng.

- Hiển thị danh sách remote trực tiếp.
- Hiển thị tên remote, loại và trạng thái kết nối đã xác minh.
- New remote luôn hiển thị.
- Chọn remote hiện hữu để Edit, Test hoặc Delete.
- Tạo/chỉnh sửa remote bằng modal chuẩn.
- Delete có xác nhận.
- Kiểm tra dependency trước khi xóa remote đang được sử dụng.
- Bỏ nút và luồng tạo nhanh Tx3recovery.
- Không tự động xóa remote Tx3recovery đã tồn tại.
- Không hiển thị token hoặc thông tin xác thực nhạy cảm.
- Không tạo tác vụ ghi chỉ để lấy danh sách remote.

Loại bỏ toàn bộ UI Rclone cũ bị trùng lặp.

### Card 3 — Mã hóa bản sao lưu / Backup encryption

OFF:

- Chỉ hiển thị công tắc và trạng thái cần thiết.
- Không hiển thị form nhập mật khẩu.

ON lần đầu khi chưa có mật khẩu:

- Hiện hai ô Password và Confirm password ngay trong card.
- Sử dụng masked password inputs.
- Có Save và Cancel.
- Chỉ xác nhận ON khi backend lưu thành công.
- Cancel trả về trạng thái OFF.

ON khi đã có mật khẩu:

- Tái sử dụng mật khẩu gần nhất.
- Hiện Change password và Manage passwords.
- Không yêu cầu nhập lại mật khẩu mỗi lần bật ON.

OFF:

- Chỉ ảnh hưởng các backup mới.
- Không xóa mật khẩu đã lưu.
- Không giải mã hoặc sửa archive cũ.
- Hiện cảnh báo ngắn khi tắt mã hóa.

Password management:

- Mật khẩu do người dùng tự đặt, không tự sinh thay người dùng.
- Generation ID quản lý nội bộ.
- Giữ toàn bộ password lifecycle hiện hữu.
- Chỉ xóa generation khi xác minh không còn archive tham chiếu.
- Kiểm tra Local, Cloud, baseline và job đang chạy.
- Không cho xóa khi cloud inventory chưa đầy đủ.
- Không hiển thị hoặc ghi log mật khẩu thật.

Bỏ mục Mật khẩu gói sao lưu legacy để tránh trùng chức năng.

### Card 4 — Khóa khôi phục / Recovery key

- Trạng thái Recovery Key.
- Configure.
- Export.
- Import.
- Cloud Sync.
- Recovery Password do người dùng tự đặt.
- Recovery Password độc lập với mật khẩu Armbian và mật khẩu backup.
- Giữ cơ chế mã hóa, versioning và xác minh cloud sync hiện có.
- Hiển thị đúng trạng thái Locked, Not synced, Synced hoặc Error.
- Không báo Synced nếu chưa xác minh thành công.

### Card 5 — Bảo trì định kỳ / Scheduled maintenance

- Lần chạy gần nhất.
- Lần chạy tiếp theo.
- Công tắc lịch tự động.
- Chạy ngay.
- Trạng thái kết quả.

Không thêm chức năng ngoài nghiệp vụ bảo trì hiện hữu.

### Card 6 — Cập nhật phần mềm / Software updates

- Phiên bản đang cài.
- Phiên bản mới nhất.
- Check updates.
- Install update khi có bản mới.
- Release notes thu gọn.
- Rollback trong menu phụ, có xác nhận.

Giữ OTA panel-v, trusted signing key, checksum verification, snapshot và rollback.

### Nhật ký hoạt động / Activity log

- Mặc định thu gọn.
- Giới hạn dữ liệu hiển thị.
- Giữ chức năng lọc và tải log hiện hữu.
- Không tự động polling quá mức.

## 6. F01 — Unified task lifecycle & Feedback Dock

Sửa toàn bộ lỗi thông báo trạng thái bị kẹt, đặc biệt trường hợp backend trả busy/conflict nhưng UI vẫn hiển thị Running.

Dùng chung một task lifecycle cho toàn bộ CP.

| State | UI |
|---|---|
| Running | Xanh dương |
| Success | Xanh lá |
| Warning / Busy | Vàng cam |
| Error | Đỏ |
| Idle | Không thông báo |

Yêu cầu:

- Một Feedback Dock cố định giữa phía dưới màn hình.
- Running chuyển trực tiếp sang kết quả cuối tại cùng vị trí.
- Không tạo toast trùng lặp.
- Không layout shift.
- Success tự ẩn sau 5 giây.
- Error giữ đến khi người dùng đóng.
- Busy/Conflict không được giữ trạng thái Running.
- Timeout kết nối không đồng nghĩa backend job thất bại.
- Có khả năng kiểm tra lại trạng thái job chưa xác định kết quả.
- Ngăn double click và request chồng lặp.
- Sau khi tác vụ hoàn thành, cập nhật ngay dữ liệu card liên quan.
- Không tải lại toàn bộ website.
- Các truy vấn read-only không tranh mutation lock nếu không cần thiết.
- Tận dụng API, CSRF và job lifecycle hiện có.
- Không tạo endpoint hoặc handler trùng lặp.
- Không polling trang ẩn.

## 7. F07 — Standard Modal

Sử dụng duy nhất một Modal component dùng chung toàn hệ thống.

- Căn giữa viewport theo cả chiều ngang và dọc.
- Có backdrop.
- Không phụ thuộc vị trí cuộn trang.
- Không gây layout shift.
- Đồng bộ Light/Dark.
- Hủy bên trái, Xác nhận bên phải.
- Destructive action có nút xác nhận đỏ.
- Hỗ trợ Escape, focus trap và trả focus về nút mở.
- Responsive trên mobile.
- Form dài có vùng cuộn nội bộ.
- Không sử dụng alert(), confirm() hoặc prompt() mặc định.

Áp dụng cho Rclone, Recovery Key, password dialogs, archive actions, Wi-Fi/Bluetooth warnings, Reboot, Shutdown, OTA và Rollback.

Nếu backend từ chối hoặc form không hợp lệ, giữ modal khi cần để người dùng sửa.

Khi backend chấp nhận tác vụ, chuyển trạng thái sang Feedback Dock.

## 8. F08, F12 — Safe action menus

- Reboot, Shutdown, Rollback, Delete và các hành động nguy hiểm đặt trong menu phụ khi phù hợp.
- Menu nổi độc lập, không làm giãn card.
- Không bị cắt bởi overflow của card.
- Hỗ trợ Escape và click outside.
- Điều chỉnh hướng mở theo không gian viewport.
- Thao tác thường xuyên, an toàn hiển thị trực tiếp.
- Không tạo menu chỉ để chứa một thao tác an toàn.
- Wi-Fi/Bluetooth vẫn là công tắc trực tiếp theo Owner decision.

## 9. F13 — Unified Page Header

Tạo Page Header component dùng chung cho cả ba tab.

```text
Tiêu đề trang                      [Làm mới] [⋮]
```

- Tiêu đề căn trái.
- Refresh căn phải, cùng tọa độ giữa các tab.
- Dành sẵn vị trí menu phụ để Refresh không dịch chuyển.
- Chiều cao header thống nhất.
- Header sticky trong vùng nội dung.
- Không che nội dung khi cuộn.
- Refresh chỉ cập nhật dữ liệu trang hiện tại.
- Loading indicator và chống request chồng lặp.
- Không thay đổi vị trí nút khi chuyển tab hoặc trạng thái loading.

## 10. F10, F11 — Global Style Guide

Giữ logo, bảng màu và nhận diện CP V8 đã duyệt.

Chuẩn hóa typography:

| Component | Font size | Weight |
|---|---:|---:|
| Page title | 26px | 700 |
| Card title | 18px | 600–700 |
| Subsection title | 15px | 600 |
| Item title | 14px | 500–600 |
| Description | 13px | 400 |
| Secondary label | 12px | 400 |
| Status badge | 12px | 500 |
| Dashboard metric | 26–30px | 700 |

Style tokens:

- Card gap: 16px.
- Card padding: 16–20px.
- Row spacing: 8–12px.
- Border radius: 10–12px.
- Tiêu đề chính nổi bật hơn nội dung.
- Mô tả sử dụng muted color.
- Không có tiêu đề trùng lặp.
- Không kéo dài card chỉ để đồng đều chiều cao.
- Không có khoảng trắng thừa.

Dùng chung các component:

- Page Header.
- Card.
- Button.
- Switch.
- Status Badge.
- Action Menu.
- Modal.
- Feedback Dock.
- Form Field.
- Compact Table.

Tất cả công tắc thống nhất:

- ON: xanh lá.
- OFF: xám.
- Disabled/Unavailable: trung tính.
- Kết hợp nhãn và màu sắc.
- Không sử dụng nhiều kiểu switch khác nhau.

Hợp nhất CSS hiện hữu. Loại bỏ các rule legacy và override xung đột, không tiếp tục chồng thêm các lớp CSS vá lỗi.

Đảm bảo visual hierarchy, consistency, accessibility, contrast, keyboard navigation và responsive layout.

## 11. F06 — Localization VI/EN

Hoàn thiện dịch thuật toàn bộ CP.

Sidebar:

- Tổng quan / Overview.
- Hệ thống / System.
- Bảo trì / Maintenance.

Card titles:

- Cấu hình hệ thống / System settings.
- Tối ưu hệ thống / System optimization.
- Dịch vụ / Services.
- Sao lưu và phục hồi / Backup & recovery.
- Lưu trữ đám mây / Cloud storage.
- Mã hóa bản sao lưu / Backup encryption.
- Khóa khôi phục / Recovery key.
- Bảo trì định kỳ / Scheduled maintenance.
- Cập nhật phần mềm / Software updates.
- Nhật ký hoạt động / Activity log.

Dịch đồng nhất:

- Buttons.
- Status.
- Form labels.
- Modal titles.
- Confirmations.
- Tooltips.
- Warnings.
- Error messages.
- Empty states.
- Task feedback.

Không trộn VI/EN trong cùng chế độ ngôn ngữ.

Giữ nguyên tên sản phẩm, protocol và tên kỹ thuật cần thiết như ASF, AdGuard, Rclone, Wi-Fi, Bluetooth.

Dùng chung translation dictionary, không hardcode nội dung rải rác trong JavaScript.

## 12. Constraints

- Giữ nguyên kiến trúc CP V8 nhẹ.
- Không tích hợp Cockpit hoặc PCP.
- Không thêm daemon, web server hoặc Node.js runtime trên TX3.
- Giữ Armbian PAM authentication.
- Không nới lỏng CSP, CSRF, session hoặc quyền hệ thống.
- Không sửa nghiệp vụ backend đang hoạt động tốt ngoài các thay đổi cần thiết để hoàn thành findings.
- Không ghi đè user configuration, passwords, rclone config, Recovery Key hoặc backup archives.
- Không làm mất các hotfix đã triển khai.
- Không tự động gỡ Cockpit/PCP trên thiết bị trước khi có nghiệm thu cuối.
- Không phát sinh vòng thiết kế mới.

## 13. Acceptance & Testing

Tận dụng evidence còn hợp lệ. Không chạy lại toàn bộ test một cách máy móc.

Bắt buộc kiểm tra frontend với backend đang hoạt động và Chrome, không chỉ static source hoặc mockup.

### Navigation & UI

- Sidebar đúng ba tab.
- System đúng ba card.
- Maintenance đúng sáu card và Activity log.
- Refresh không dịch chuyển giữa các tab.
- Modal luôn căn giữa màn hình.
- Menu không gây layout shift.
- Light/Dark.
- VI/EN.
- Desktop 1920×1080, 1366×768.
- Mobile 390×844.
- Không có horizontal overflow bất thường.
- Không có JavaScript exception.

### Functional

- PAM login/logout regression.
- Dashboard hiển thị dữ liệu.
- Hostname/timezone/NTP.
- Wi-Fi/Bluetooth bật/tắt không phụ thuộc backup.
- Service switches.
- Rclone create/edit/test/delete.
- Backup encryption OFF/ON/OFF/ON.
- User-defined password.
- Password rotation và safe cleanup.
- Recovery Key.
- Baseline consistency.
- Maintenance.
- OTA.

### Task lifecycle

- Running → Success.
- Running → Error.
- Busy/Conflict.
- Network timeout.
- Double click.
- Refresh sau tác vụ.
- Không có trạng thái Running bị kẹt.
- Không có request polling trùng lặp.

### Release gate

- Validate actual packaged artifact.
- Validate installed runtime inventory và Python imports.
- Validate service account permissions.
- Validate localhost:8780, helper socket và API.
- Verify upgrade và rollback.
- Không lặp lại lỗi installer hoặc API contract từng xảy ra ở v1.6.0/v1.6.1.

Nếu không có TX3 thật, phân biệt rõ simulated tests và live UAT pending.

## 14. Build & Release

Owner đã duyệt triển khai và phát hành OTA.

- Hoàn thành tất cả F01–F15 trước khi phát hành.
- Chỉ một lần build/package tích hợp cuối.
- Tận dụng artifact giữa các workflow.
- Xác định panel-v tiếp theo từ release thực tế.
- Ký bằng signing infrastructure hiện tại.
- Không ghi đè release cũ.
- Changelog ngắn gọn khoảng 5–6 dòng, đúng thay đổi.
- Commit và push.
- Xác minh remote SHA.
- Xác minh tag, workflow, archive, checksum và chữ ký.
- Ưu tiên cập nhật qua OTA hiện tại.
- Chỉ cung cấp bootstrap thủ công nếu OTA không tương thích.

Không tự động cập nhật thiết bị TX3.

## 15. Delivery Report

Báo cáo cuối cùng gồm:

1. Baseline và remote SHA.
2. Bảng F01–F15 với trạng thái thực tế.
3. Ảnh kiểm thử ba tab trên Light/Dark.
4. Kết quả kiểm thử chức năng và task lifecycle.
5. Kết quả kiểm thử packaged artifact.
6. Release URL và phiên bản.
7. Trạng thái chữ ký và checksum.
8. Hướng dẫn cập nhật OTA.
9. Lệnh rollback.
10. Các blocker hoặc live UAT còn pending.

Thực hiện toàn bộ công việc, không dừng ở lập kế hoạch.

Không yêu cầu Owner duyệt lại các nội dung đã thống nhất.

**OWNER APPROVED — IMPLEMENT, TEST, COMMIT, PUSH AND RELEASE.**
