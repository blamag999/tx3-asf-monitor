# Đánh giá giao diện Control Panel (tx3-asf-monitor, commit 04eb0ac) — bản ghi trước khi kiểm tra Playwright

Phạm vi: control-panel/static (index.html, dashboard.js, admin.js, dashboard.css). Chỉ đọc code, chưa render.

## Điểm đạt
- Có skip-link, aria-live, focus-visible, prefers-reduced-motion, responsive.
- Không có innerHTML/outerHTML/insertAdjacentHTML với dữ liệu động (chỉ 1 chỗ cố định ở icon theme).
- Thao tác nguy hiểm có window.confirm (admin.js:213).
- Nút bị disable khi đang chạy, có chặn chạy trùng (adminBusy).
- Tab dùng aria-pressed/aria-expanded.

## Vấn đề đã ghi nhận
1. i18n không nhất quán: lang="vi" nhưng nút đổi là EN; aria-label/title cứng ("English", "Giao diện sáng", "cpu session samples", "temperature session samples", "DNS").
2. Polling không backoff: dashboard.js:436 gọi refresh() mỗi 5s; lỗi không giãn nhịp, không AbortController.
3. Link tài liệu hardcode nhánh main (index.html:198).
4. Nhiều vùng role="status"/aria-live (~8), có thể đọc lặp.
5. HTML: dòng trắng thừa (41, 43, 159), thụt lề lệch (149); tiêu đề "Dashboard" vs "Tổng quan" không thống nhất.
6. Meter thiếu nhãn hiển thị ở một số thẻ.
7. Vùng chạm không đồng đều: min-height 28/32/34/36/42/44px tùy media query; .bar button mobile 28px.
8. CSS ghi đè nhiều lớp: #sections button / #settings-nav button xuất hiện ở dòng 100, 317, 339, 387, 393, 421, 432.
9. Nghi ngờ: dashboard.css:421 `#settings-tab{display:none}` không có media query và không thấy rule ghi đè — nút "Cài đặt" có thể bị ẩn trên mọi màn hình. Cần xác nhận trên trình duyệt.
10. Trạng thái đang chạy chỉ dựa vào disabled; thiếu spinner/aria-busy.
11. Một số nút chỉ có icon (liên kết AdGuard), nhãn đổi ngôn ngữ cần kiểm tra tràn trên mobile.

## Cần kiểm tra bằng Playwright (sau bản ghi này)
- Hiển thị nút #settings-tab (điểm 9), kích thước vùng chạm (điểm 7), tràn nhãn (điểm 11), dark/light, mobile 390px.
