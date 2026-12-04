# Quy tắc làm việc trên repo

## Kiểm thử và GitHub Actions

- **Chạy test local trước.** Mọi unit test, kiểm tra cú pháp (`bash -n`, `py_compile`, `node --check`) và smoke test đều chạy trên máy local.
- **Chỉ dùng GitHub Actions cho test khi không thể chạy local.** Ví dụ: cần Linux/systemd/root thật mà máy local không có. Phải nói rõ lý do trước khi chạy.
- **GitHub Actions ưu tiên đóng gói, ký và phát hành release.** Không dùng để chạy test thay cho local.
- **Không tự chạy test trên GitHub Actions một cách vô tội vạ.** Không thêm bước test vào workflow release, không bật `run_tests`, không thử-sai nhiều lần trên CI.
- Mỗi lần kích hoạt workflow phát hành phải có lý do rõ ràng. Không lặp lại run chỉ để lấy log chẩn đoán; hãy tái hiện lỗi local trước.
- Test cần môi trường Linux thật (systemd, user `tx3-panel`, quyền `0700`) được chạy thủ công trên TX3 hoặc máy Linux, ví dụ bằng `.github/verify-panel-gate.sh`, không đưa vào workflow release.

## Phát hành

- Chỉ phát hành sau khi các test local áp dụng được đã pass.
- Báo rõ phần nào chưa kiểm tra được (ví dụ phần cần Linux thật) khi phát hành.

## Line endings (LF/CRLF)

- Repo dùng **LF** cho mọi file văn bản (xem `.gitattributes`: `* text=auto eol=lf`). Script chạy trên Armbian/Linux (`.sh`, `.py`, `.service`, `.timer`, `.socket`, `.conf`) tuyệt đối không được chứa CRLF.
- Trên Windows, ghi file bằng LF (không để editor/PowerShell tự đổi sang CRLF). Khi dùng `Set-Content`/`Out-File` phải kiểm tra lại kết thúc dòng.
- Trước khi commit chạy `git ls-files --eol` và đảm bảo cột `i/` (index) không có `crlf`; dùng `git add --renormalize .` nếu cần.
- Với heredoc trong script bash, kiểm tra không có `\r` (`grep -c $'\r' file` phải bằng 0).
