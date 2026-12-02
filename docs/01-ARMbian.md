# 01 — Chuẩn bị phần cứng và cài Armbian

## 1. Chuẩn bị
Máy tính Windows, đầu đọc thẻ, microSD có thể xóa (đề xuất từ 8 GB), nguồn điện ổn định cho TV box, dây mạng Ethernet, màn hình HDMI (thuận tiện ở lần đầu), bàn phím USB nếu cần và công cụ flash image như balenaEtcher. Sao lưu toàn bộ dữ liệu cũ của box: ghi eMMC sẽ **xóa hệ điều hành và dữ liệu hiện tại**.

Thiết bị thực tế: **Tanix TX3 Mini**, SoC **Amlogic S905W**, RAM **2 GB**, eMMC khoảng **16 GB**. Có nhiều revision cùng tên; **không** suy ra DTB chỉ từ tên thương mại. Xác minh tem máy/board và bản image có hỗ trợ revision của bạn. Armbian cho TV box Amlogic thường là build cộng đồng, không được bảo đảm như board được hỗ trợ chính thức. Tránh tải image không rõ nguồn; kiểm checksum nếu nhà phát hành cung cấp.

## 2. Tải image và flash microSD — Windows

1. Tìm bản Armbian **tương thích S905W/TX3 Mini** từ nguồn có ghi rõ hỗ trợ model; ưu tiên Debian Bookworm ARM64 nếu muốn cấu hình gần máy đã nghiệm thu. Tài liệu gốc tham khảo: [Armbian](https://www.armbian.com/) và [diễn đàn Armbian](https://forum.armbian.com/). **Chưa có URL image/DTB chính xác được ghi lại**, do đó tài liệu không áp một file DTB cho mọi TX3 Mini.
2. Đọc hướng dẫn của **chính image** về DTB và phương pháp boot (nếu yêu cầu chỉnh `extlinux.conf`, `uEnv.txt` hay file boot khác, dùng đúng tên và đường dẫn của image; không kết hợp các hướng dẫn thuộc những bản build khác nhau).
3. Trong balenaEtcher: **Flash from file** → chọn image → **Select target** → chọn chính xác microSD → **Flash** → xác minh. Chọn sai ổ đĩa sẽ gây mất dữ liệu.
4. Rút microSD an toàn, ngắt nguồn box, gắn thẻ và cắm Ethernet/HDMI. Thực hiện phương pháp boot SD theo hướng dẫn riêng của image. Một số hộp dùng recovery/reset, một số phải kích hoạt multi-boot; không cố ghi bootloader khi chưa biết revision.
5. Khi boot được, tạo hoặc đổi mật khẩu theo lời nhắc lần đầu; tạo tài khoản thường có quyền sudo. Ghi lại hostname/IP LAN.

## 3. Nghiệm thu đang chạy từ SD — TX3 SSH/terminal

```bash
cat /etc/os-release
uname -m
uname -r
cat /proc/device-tree/model 2>/dev/null || true
lsblk -o NAME,SIZE,FSTYPE,MOUNTPOINTS,MODEL
ip -br a
df -h /
free -h
```

Cần thấy `aarch64` nếu dùng bản ARM64; đọc `lsblk` để phân biệt microSD, eMMC và USB. Nếu image không boot, **dừng ở đây**, quay lại kiểm revision/DTB/nguồn; không thử flash eMMC.

## 4. Chuyển hệ điều hành sang eMMC — chỉ sau khi SD hoạt động ổn

1. Giữ backup dữ liệu từ hệ điều hành cũ nếu còn cần. Đảm bảo nguồn ổn định.
2. Chạy công cụ do **bản image đó cung cấp** (có thể là `armbian-install`, hoặc một tên khác được mô tả trong tài liệu build); không mặc định mọi image Amlogic có cùng công cụ.
3. Chọn đúng mục tiêu **eMMC**, không chọn nhầm microSD/USB. Xác nhận thao tác xóa. Không tự chép lệnh `dd` sang `/dev/mmcblk...` vì thứ tự thiết bị có thể đổi.
4. Chờ công cụ hoàn tất, shutdown; **tháo microSD** và khởi động từ eMMC.
5. Kiểm chứng bằng `findmnt /`, `lsblk -f`, `df -h /`, reboot một lần và kiểm tra lại. Nếu không boot được, dùng SD đã biết chạy tốt để cứu hộ.

**Cấu hình thiết bị đã nghiệm thu:** Armbian `26.11.4 bookworm`, `aarch64`, root `/dev/mmcblk2p2` ~14 GB. Đây là **kết quả quan sát**, không phải yêu cầu mọi máy phải có tên block device giống vậy. Chuyển tiếp [02 — Linux và SSH](02-LINUX-SSH.md).
