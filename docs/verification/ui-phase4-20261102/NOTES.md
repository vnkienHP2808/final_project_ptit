# Đối chiếu giao diện Đợt 4: Đối soát ngân hàng, Mức thuế VAT, Bảng lương, Quy tắc lương, Doanh nghiệp (02/11/2026)

## Cách chụp
- Giống các đợt trước: backend platform thật chạy cục bộ với dữ liệu seed, đăng nhập `nhankien` (OWNER), Playwright, khung nhìn 1440×900.
- **Kết quả:** không có lỗi JavaScript trên trang và không có lỗi API.
- Ảnh đã chụp:
  - `p4-01-bank-list` / `-detail`;
  - `p4-02-tax-categories-list` / `-create`;
  - `p4-03-payrolls-list`: tháng chưa tính lương; bảng đủ 15 cột, cột Thao tác dính bên phải;
  - `p4-04-salary-rules-list` / `-create`, `p4-05-tax-policies`;
  - `p4-06-company`.
- Kịch bản không mở được chi tiết và form ở một số trang, vì các nút đó chỉ có icon với nhãn riêng. Những màn đó đã được test component kiểm tra.

## Review và sửa
- **Reviewer độc lập:** không có lỗi Critical hay Important. Các form chuyển từ `Form` của Ant Design sang react-hook-form giữ nguyên luật, câu lỗi, giá trị mặc định khi sửa và dạng payload.
- **Đã sửa, kèm test đỏ rồi xanh:**
  - Ô ngày ở bảng "quy tắc đang áp dụng" gõ sai thì hiện lại ngày đang xem và giữ câu lỗi.
  - Form mức thuế: lùi ngày bắt đầu là hết lỗi ngày kết thúc, không phải gõ lại.
  - `DataTable`: cột dính phải vẫn dính khi tiêu đề bảng không dính.
- **Ghi lại, chưa sửa (Minor):**
  - đánh dấu hoàn tiền không hiện trạng thái đang xử lý;
  - nút "Chọn tất cả" trong hộp gán sản phẩm cho mức thuế;
  - bảng lương giữ số trang cũ khi đổi tháng.
