# Đối chiếu giao diện Đợt 5: Nhân viên, Chấm công, Nghỉ phép, Tài khoản, Trang chủ, 403/404 (02/11/2026)

## Cách chụp
- Backend platform thật chạy cục bộ với dữ liệu seed, đăng nhập `nhankien` (OWNER), Playwright, khung nhìn 1440×900.
- **Kết quả:** không có lỗi JavaScript trên trang và không có lỗi API.
- Ảnh đã chụp:
  - `p5-01-dashboard`: số liệu thật, biểu đồ màu theo token, tiền rút gọn ở thẻ số liệu;
  - `p5-02-employees-list` / `-create`;
  - `p5-03-attendances`: lịch tháng, chú thích màu;
  - `p5-04-leave-requests-list` / `-detail` / `-create`;
  - `p5-05-admin-users-list` / `-create`;
  - `p5-06-forbidden`, `p5-07-not-found`.

## Review và sửa
- **Critical, đã sửa:** ở lịch chấm công, gõ sai số công trong ô nổi rồi đóng bằng Esc hoặc bấm sang ngày khác thì vẫn lưu được thành 0 công.
  - Sửa ở thư viện: `Popover` rời focus khỏi ô nhập bên trong trước khi đóng. Ô kịp báo lỗi, nút "Lưu chấm công" bị khóa.
  - Có test ở trang và ở thư viện.
- **Important, đã sửa:** lỗi kiểu trong test nhập CSV làm `tsc -b` đỏ.
- **Đã khôi phục:** nhập chấm công nhận cả `.csv`/`.txt` như bản cũ. Backend có đọc CSV; spec đợt 5 viết thiếu.
- **Ghi lại, chưa sửa (Minor):**
  - khóa/mở khóa tài khoản không chặn bấm hai lần khi đang gửi;
  - trục biểu đồ doanh thu hiện số đầy đủ dưới 1 triệu;
  - ngày bắt đầu mặc định của nhân viên mới tính theo UTC (có từ code cũ).
- **Thay đổi có chủ đích theo spec:** duyệt đơn nghỉ phép giờ hỏi xác nhận.
