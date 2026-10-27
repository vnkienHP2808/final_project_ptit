# api-specs/ – Tài liệu API SmallBiz Manager (OpenAPI 3.0.3 cho Swagger)

Chia theo module BE, mỗi file `.yaml` là **một spec hoàn chỉnh tự chứa** (có riêng
`openapi`, `servers`, `securitySchemes`, `components/schemas`) — import từng file lên
Swagger đều chạy được và không cần file nào khác.

## Cách nạp lên Swagger

### 1. Swagger Editor (soạn/xem online)
1. Mở https://editor.swagger.io
2. `File → Import file` chọn một file YAML (VD `07-invoices.yaml`).
3. Khung trái = spec, khung phải = render API + `Try it out` (gọi thẳng BE nếu BE đang chạy).

### 2. Swagger UI tự host
1. Tải `swagger-ui` (repo `swagger-api/swagger-ui`, bản `dist`).
2. Trỏ `swagger-initializer.js` tới file spec, ví dụ:
   ```js
   urls: [
     { url: "yaml/00-auth.yaml", name: "Auth" },
     { url: "yaml/07-invoices.yaml", name: "Invoices" },
     ...
   ]
   ```
   → Swagger UI hiện menu dropdown chọn module ngay đầu trang.

### 3. Import vào Postman
`Postman → Import → File` → chọn `.yaml` (OpenAPI v3) — tự sinh Collection.

## Danh sách module

| File | Module | Endpoint |
|---|---|---|
| `00-auth.yaml` | Đăng nhập/làm mới token/đổi mật khẩu | `/api/auth/*` |
| `01-company.yaml` | Hồ sơ công ty + tài khoản nhận VietQR | `/api/company` |
| `02-tax-categories.yaml` | Thuế suất VAT | `/api/tax-categories` |
| `03-products.yaml` | Sản phẩm & biến thể + POS tra barcode | `/api/products`, `/api/variants/pos` |
| `04-customers.yaml` | Khách hàng + đơn của khách + POS tra SĐT | `/api/customers` |
| `05-suppliers.yaml` | NCC & công nợ phải trả, trả tiền/phân bổ | `/api/suppliers` |
| `06-purchase-orders.yaml` | Phiếu nhập hàng | `/api/purchase-orders` |
| `07-invoices.yaml` | Bán hàng POS (tiền mặt / chuyển khoản + QR) | `/api/invoices` |
| `08-stocktakes.yaml` | Kiểm kê kho | `/api/stocktakes` |
| `09-employees.yaml` | Nhân viên (multipart HĐLĐ/ảnh) | `/api/employees` |
| `10-attendances.yaml` | Chấm công + nhập Excel | `/api/attendances` |
| `11-leave-requests.yaml` | Xin nghỉ phép | `/api/leave-requests` |
| `12-payrolls.yaml` | Bảng lương | `/api/payrolls` |
| `13-salary-rules.yaml` | Quy tắc tính lương | `/api/salary-rules` |
| `14-webhooks-sepay.yaml` | Webhook SePay (HMAC, public) | `/api/webhooks/payments` |
| `15-dashboard.yaml` | Dashboard tổng hợp | `/api/dashboard` |
| `16-admin-users.yaml` | Quản lý tài khoản, vai trò, khóa/mở | `/api/admin/users` |
| `17-bank-transactions.yaml` | Đối soát giao dịch ngân hàng, gán hóa đơn, hoàn tiền | `/api/bank-transactions` |

## Phân quyền theo module

`OWNER` là superuser nghiệp vụ, có quyền ở mọi API. `ADMIN` chỉ quản lý tài khoản,
hồ sơ công ty và dashboard, không truy cập API nghiệp vụ. Ma trận đầy đủ ở
[`docs/authorization-matrix.md`](../docs/authorization-matrix.md).

| Module | Quyền đọc / thao tác |
|---|---|
| Auth | Public: `login`, `refresh`; đã đăng nhập: `logout`, `change-password` |
| Company | ADMIN, OWNER |
| AdminUsers | ADMIN, OWNER, HR_STAFF — HR_STAFF không được tạo/sửa/khóa tài khoản ADMIN/OWNER và không được gán role ADMIN/OWNER |
| Dashboard | ADMIN, OWNER |
| TaxCategories | Đọc: ACCOUNTANT, WAREHOUSE_STAFF, OWNER; ghi: ACCOUNTANT, OWNER |
| Products | Đọc: ACCOUNTANT, WAREHOUSE_STAFF, OWNER; ghi: WAREHOUSE_STAFF, OWNER; tra barcode POS: SALES_STAFF, OWNER |
| Customers | SALES_STAFF, OWNER |
| Suppliers | Đọc danh sách/phiếu nhập: WAREHOUSE_STAFF, ACCOUNTANT, OWNER; tạo/sửa/khóa: WAREHOUSE_STAFF, OWNER; thanh toán/công nợ: ACCOUNTANT, OWNER |
| PurchaseOrders | Tạo phiếu nhập: WAREHOUSE_STAFF, OWNER; danh sách/chi tiết: WAREHOUSE_STAFF, ACCOUNTANT, OWNER |
| Invoices | SALES_STAFF, OWNER; ACCOUNTANT chỉ đọc danh sách/chi tiết để đối soát ngân hàng |
| BankTransactions | ACCOUNTANT, OWNER — API hiện cũng mở cho ADMIN; giao diện chỉ hiện cho OWNER/ACCOUNTANT |
| Stocktakes | WAREHOUSE_STAFF, OWNER |
| Employees | HR_STAFF, OWNER; HR_STAFF chỉ gán role nghiệp vụ (WAREHOUSE_STAFF, SALES_STAFF, ACCOUNTANT, HR_STAFF) |
| Attendances | ACCOUNTANT, OWNER |
| LeaveRequests | Tự gửi/đơn của mình: mọi tài khoản đã đăng nhập; tạo hộ, danh sách, chi tiết, duyệt/từ chối: HR_STAFF, OWNER |
| Payrolls | ACCOUNTANT, OWNER |
| SalaryRules | ACCOUNTANT, OWNER |
| Webhooks | Public, xác thực HMAC-SHA256 |

## Quy ước chung

- **Base URL**: `http://localhost:8080` (config sẵn trong `servers` của mỗi file).
- **Xác thực**: JWT `Authorization: Bearer <token>` lấy từ `POST /api/auth/login`
  (schema `bearerAuth`). Endpoint public (`login`, `refresh`, webhook) được đánh dấu `security: []`.
- **Phân quyền**: xem bảng “Phân quyền theo module” ở trên. Các operation mới có
  thêm extension `x-required-roles` để frontend ẩn/hiện menu theo vai trò.
- **Response bọc chuẩn**: mọi JSON trả về dạng
  ```json
  { "code": 200, "message": "Thành công", "data": { "..." : "..." } }
  ```
  Lỗi trả về dạng:
  ```json
  { "code": "VARIANT_NOT_FOUND", "status": 404,
    "message": "Không tìm thấy biến thể sản phẩm", "timestamp": "..." }
  ```
  `code` (chuỗi) là mã lỗi FE so sánh bằng string này — liệt kê trong description từng thao tác.
- **Phân trang**: API list trả về kiểu Spring `Page`:
  `data = { content: [...], totalElements, totalPages, size, number, first, last }`.
  Param query: `page` (bắt đầu 0), `size` (10/50/100 tùy API), kèm filter riêng.
- **Thời gian**: ngày `yyyy-MM-dd`, tháng `yyyy-MM`, datetime ISO-8601.
- **Số tiền**: `number` (BE trả BigDecimal), đơn vị VND.

## Ghi chú nghiệp vụ cần nhớ khi dùng

- Bán chuyển khoản: tạo DRAFT + QR (10 phút), webhook SePay hoặc `confirm` tay mới
  trở thành COMPLETED; quá hạn bị scheduler (5 phút) tự hủy, tiền đã về → NEEDS_REFUND.
- Xóa các bản đã dùng (thuế, quy tắc lương...) → "đóng hiệu lực" thay vì xóa cứng.
- Tháng chấm công đã APPROVED lương → chặn mọi hành động sửa chấm công của tháng đó.
- Webhook: BE xác thực HMAC-SHA256 trên raw body + timestamp — nút "Try it out"
  của Swagger không sinh chữ ký được, muốn test e2e dùng curl/Postman + script sinh header.
