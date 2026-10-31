# Đối chiếu giao diện Đợt 3: Nhà cung cấp, Phiếu nhập, Kiểm kê (02/11/2026)

## Cách chụp
- Giống Đợt 2: backend platform thật chạy cục bộ với dữ liệu seed, đăng nhập `nhankien` (OWNER), Playwright, khung nhìn 1440×900.
- **Kết quả:** không có lỗi JavaScript trên trang và không có lỗi API.

| Ảnh | Màn |
|---|---|
| p3-01-suppliers-list / -create | Danh sách nhà cung cấp, form thêm |
| p3-03-purchase-orders-list / -detail | Danh sách phiếu nhập, chi tiết phiếu |
| p3-04-stocktakes-list / -detail / -create | Danh sách kiểm kê, chi tiết (số đếm thực tế, chênh lệch tô màu), tạo phiếu |

Kịch bản chụp không tìm được nút mở chi tiết và thanh toán nhà cung cấp, vì các nút này chỉ có icon và nhãn khác với mẫu tìm kiếm. Hai màn đó đã được test component kiểm tra.

## Review và sửa
- **Reviewer độc lập:** không có lỗi Critical hay Important.
- **Hai lỗi Minor được xếp lại lên Important và đã sửa:**
  - Gõ sai ngày ở bộ lọc phiếu nhập không còn lặng lẽ bỏ lọc ngày; ô hiện lại ngày đang lọc.
  - Ô ngày, ô tháng báo hết lỗi khi giá trị được đặt lại từ code.
- **Danh sách phiếu nhập tràn ngang ở 1440 px:** cột "Thao tác" giờ dính mép phải (`sticky: 'right'`, tính năng mới của `DataTable`), luôn nhìn thấy. Bảng lương dùng cùng cách này.
- **Ghi lại, chưa sửa (Minor):**
  - khi duyệt kiểm kê hoặc khóa nhà cung cấp, nút không hiện trạng thái đang xử lý;
  - nhãn "Chưa trả" màu đỏ ở trang Phiếu nhập nhưng màu vàng ở lịch sử nhà cung cấp;
  - ô chọn nhà cung cấp/sản phẩm giữ chữ tìm cũ khi mở lại;
  - khóa React trùng ở chi tiết phiếu nhập khi một biến thể có hai dòng (có từ bản cũ).
