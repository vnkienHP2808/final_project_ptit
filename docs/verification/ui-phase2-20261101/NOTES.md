# Đối chiếu giao diện Đợt 2: Sản phẩm, Hóa đơn, Khách hàng (01–02/11/2026)

## Cách chụp
- **Backend platform thật:** jar build từ nhánh này, chạy cục bộ ở `127.0.0.1:8088`.
  - Postgres riêng `smallbiz-uicheck-postgres`, nạp `db/init.sql`, `db/seed.sql`, `db/migrations/002_ai_inputs.sql`.
  - Redis và MinIO riêng (`smallbiz-uicheck-*`). Không đụng container của người dùng.
- Đăng nhập bằng tài khoản seed `nhankien` (vai trò OWNER) qua chính trang Đăng nhập.
- Dev server Vite với `VITE_BACKEND_URL=http://127.0.0.1:8088/api`. Playwright, khung nhìn 1440×900, theme sáng (theme tối đang tắt).
- **Kết quả:** không có lỗi JavaScript trên trang và không có lỗi API (mọi request `/api/**` đều thành công).

| Ảnh | Màn |
|---|---|
| p2-01-products | Danh sách sản phẩm (dữ liệu seed) |
| p2-02-product-detail | Hộp thoại chi tiết sản phẩm (cỡ xl) |
| p2-03-product-form-edit | Form sửa sản phẩm |
| p2-04-product-pos-lookup | Tra cứu POS sản phẩm |
| p2-05-categories | Tab Nhóm hàng |
| p2-06-invoices | Danh sách hóa đơn |
| p2-07-invoice-detail | Chi tiết hóa đơn có bảng tổng |
| p2-08-pos | POS sau khi quét 3 lần (cùng barcode hai lần thì gộp thành SL 2) |
| p2-09-customers | Danh sách khách hàng |
| p2-10-customer-form | Form khách hàng |
| p2-11-customer-history | Lịch sử hóa đơn của khách |

## Khớp với design system
- Bố cục ba trang theo `PageHeader` → `Tabs` / `FilterBar` → `DataTable` → `Pagination` có chọn số dòng.
- Mã hiện dạng mono, tiền dạng `100.000 đ`, ngày dạng `DD/MM/YYYY HH:mm`. Trạng thái dùng `StatusBadge`; tồn kho tô màu theo mức.
- POS:
  - quét cùng barcode hai lần thì số lượng thành 2 trên cùng một dòng;
  - tổng tiền ở `TransactionSummary` và ở chân hộp thoại khớp nhau: 2 × 100.000 + VAT 10% + 45.000 + VAT 8% = 268.600 đ.

## Điểm lệch thấy trên ảnh (đã sửa và chụp lại)
- **Giỏ hàng POS:** bảng tràn ngang; cột "Thành tiền" bị cắt và nút bỏ dòng bị khuất, vì ô SL và CK quá rộng.
- **Form sản phẩm:** bảng biến thể tràn ngang; các cột sau "Giá bán" phải cuộn ngang mới thấy.

**Sau lượt sửa:**
- Đã chụp lại toàn bộ 11 ảnh, không có lỗi JavaScript hay lỗi API.
- Bảng giỏ hàng POS nằm gọn trong hộp thoại xl; thấy đủ cột "Thành tiền" và nút bỏ dòng.
- Bảng biến thể hiện đủ các cột tới "Thuộc tính (JSON)".

## Chưa kiểm được trên backend thật
- Tải ảnh sản phẩm lên MinIO (form multipart).
- Polling thanh toán chuyển khoản; ảnh QR lấy từ dịch vụ ngoài.
- Thanh toán thật bằng nút "Thu tiền mặt". Lần chụp không bấm nút này để tránh tạo hóa đơn trong dữ liệu seed.
