# CR8806 module

Bản sao mã dashboard hiện tại từ `blamag999/xmir-patcher/google_dashboard/` tại commit `c8f4eaf8410cc8cb27b403a5c72a29c916013333` trong [`legacy/`](legacy/). Giữ nguyên file gốc để tham khảo/so sánh. Hub dùng adapter **chỉ đọc** riêng, không triển khai `legacy/Code.gs` chung với Hub vì nó chứa `doGet`, `doPost` và các thao tác migration/ghi.
