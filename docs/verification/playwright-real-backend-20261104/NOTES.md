# Playwright với backend thật — 04/11/2026

## Kết quả

- **96 lượt kiểm tra bố cục và 81 kiểm tra chức năng đạt** trong lượt chạy chính.
- Kiểm tra riêng lại trang **Nhân viên: 6/6 cấu hình đạt** trên code cuối, gồm bấm nút sửa mở form thật.
- Kiểm tra bổ sung **Nghỉ phép: 6/6 cấu hình đạt**, nút Chi tiết mở dữ liệu thật và không còn cột mũi tên trùng.
- Không ghi nhận lỗi JavaScript hoặc API HTTP >=400 trong các lượt hoàn tất. Các request đăng nhập, đọc dữ liệu, tải ảnh, lưu gỡ/liên kết hồ sơ đều gọi backend thật; không intercept/mock API.

## Môi trường

- Chromium headless qua Playwright, locale vi-VN, timezone Asia/Ho_Chi_Minh.
- Viewport 1280×900, 1440×900, 1920×900; theme sáng/tối; sidebar mở.
- Frontend Vite: `http://localhost:5173`.
- Backend đóng gói từ source mới: `http://127.0.0.1:8088`, PostgreSQL 5544, Redis 6390, MinIO 9010.
- Chỉ sử dụng các container `smallbiz-uicheck-*` riêng cho kiểm thử. Dữ liệu seed có 19 hóa đơn, 9 sản phẩm gốc, 14 phiếu nhập. Đăng nhập bằng trang Đăng nhập với tài khoản seed `nhankien`.
- Không ghi token/mật khẩu vào báo cáo hoặc storageState. Không chốt hóa đơn, chi lương, gửi mail hay thay đổi vai trò.

## Phạm vi

Lượt chính đi qua Dashboard, Hóa đơn, Khách hàng, Sản phẩm, Phiếu nhập hàng, Kiểm kê, Nhà cung cấp, Đối soát ngân hàng, VAT, Quy tắc lương, Bảng lương, Nhân viên, Tài khoản; thêm gallery sản phẩm và hai chế độ chấm công. Mỗi trạng thái chạy ở cả ba kích thước và hai theme: 16 × 6 = 96 lượt.

Đo `scrollWidth/clientWidth` của document, main và khung bảng; bảng fit không dư ngang quá 1px. Đo nút thao tác so với ô chứa để phát hiện nút tràn sang cột khác dù chưa phát sinh scrollbar. Bảng công nhiều ngày và bảng thật sự nhiều cột được giữ vùng cuộn riêng.

## Lỗi mới phát hiện và đã sửa

Ở trang Nhân viên tại 1280px, ba nút trên các dòng đã liên kết tài khoản không đủ chỗ; nút “Sửa thông tin” tràn sang cột lương. Main và bảng đều không cuộn ngang nên phép đo scrollbar đơn thuần chưa phát hiện lỗi này.

Đã điều chỉnh tỷ lệ cột trong `employee-table`: ưu tiên tên, lương và phần thao tác; liên kết tài khoản được xuống dòng khi hẹp; giữ cột thao tác sticky. Đã chạy lại **28/28 test của trang Nhân viên**, production build, ESLint và diff check: đạt. Cảnh báo bundle >500kB có từ trước.

Trên code cuối, cả sáu cấu hình Nhân viên không có nút tràn khỏi ô, main/table dư ngang 0px và nút Sửa thông tin bấm mở được form thật. Xem [số đo Nhân viên](employees-after.json), [test nghiệp vụ](employee-unit-results.json), [ảnh sau sửa sáng](real-employees-after-light.png), [tối](real-employees-after-dark.png).

## Xác minh chức năng thật

- Select tối: kiểm tra màu option và mở menu native trong Chromium; chữ và nền đọc được. [Ảnh menu đang mở](real-dark-select-open.png).
- Thanh toán: mở POS và đo hai lựa chọn có chiều rộng bằng nhau ở mọi kích thước/theme. Không bấm thu tiền. [Ảnh](light-payment.png).
- Gallery: tạo sản phẩm QA tạm bằng multipart API với **bốn PNG thật lưu trên MinIO**; chờ ảnh load thành công trong trình duyệt. Gallery không có +3 lặp trên từng ảnh, ảnh tóm tắt có một số đếm, xem lớn và chuyển ảnh hoạt động. [Ảnh](dark-gallery.png).
- Tài khoản: mở hồ sơ seed đã liên kết, kiểm tra Họ tên/SĐT cùng hàng, bấm Bỏ chọn, lưu qua API thật, kiểm tra dữ liệu backend rồi mở lại form vẫn rỗng. Sau đó chọn lại hồ sơ cũ và lưu qua UI, kiểm tra backend xác nhận đã khôi phục liên kết. [Trước](real-account-before-unlink.png), [sau khi gỡ và mở lại](real-account-after-unlink.png).
- Chấm công: ngày mai bị khóa trên lịch và ở ô công/OT; hôm nay vẫn mở. Kiểm tra theo ngày thực tế, không giả lập đồng hồ. [Ảnh](dark-attendance.png).
- Kiểm kê: Trạng thái có cột riêng. Sản phẩm có nút Xem chi tiết và không có mũi tên trùng.
- Tooltip trên header và Phiếu nhập: nằm trong viewport, không bị header hoặc vùng cuộn che. [Header](real-header-tooltip.png), [phiếu nhập](real-purchase-tooltip.png).
- Nghỉ phép: sáu cấu hình đều vừa khung, không có mũi tên trùng; mở chi tiết và đợi dữ liệu tải xong, hiển thị thông tin/lý do từ API thật. [Ảnh danh sách](real-leave-light.png), [số đo](leave-select.json).

## Dữ liệu sau kiểm tra

Sản phẩm QA tạo để test ảnh đã được xóa mềm. Liên kết hồ sơ nhân viên đã được khôi phục như trước. Không đổi dữ liệu các container ngoài môi trường uicheck.

Số đo lượt chính: [results.json](results.json). Các ảnh đã được mở xem trực tiếp, gồm menu select tối, gallery MinIO, form sau gỡ liên kết và bảng Nhân viên sau sửa.

Đây là kiểm tra trên môi trường local với dữ liệu seed, không phải kiểm thử deployment production hay trên Microsoft Edge. Các thay đổi mới vẫn ở local, chưa commit/push.
