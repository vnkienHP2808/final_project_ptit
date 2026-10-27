# Ma trận phân quyền

Tài liệu này đối chiếu danh sách chức năng với vai trò được phép gọi API. Cơ chế
kiểm tra dùng `@PreAuthorize` của Spring Security. Đặc tả API cho frontend nằm ở
[`api-specs/README.md`](../api-specs/README.md).

- `OWNER` là superuser nghiệp vụ, có quyền ở mọi API.
- `ADMIN` chỉ quản trị hệ thống: tài khoản, cấu hình công ty và dashboard; không
  thao tác nghiệp vụ kho, bán hàng, kế toán hay nhân sự.

## Vai trò

| Mã vai trò | Tên hiển thị | Phạm vi |
|---|---|---|
| `ADMIN` | Quản trị viên | Quản lý tài khoản, cấu hình công ty, dashboard; không thao tác nghiệp vụ |
| `OWNER` | Chủ doanh nghiệp | Toàn quyền hệ thống |
| `HR_STAFF` | Nhân sự | Tài khoản, hồ sơ nhân viên, duyệt nghỉ phép |
| `WAREHOUSE_STAFF` | Nhân viên kho | Sản phẩm, nhà cung cấp, nhập hàng, kiểm kê |
| `SALES_STAFF` | Nhân viên bán hàng | Bán hàng POS, khách hàng |
| `ACCOUNTANT` | Kế toán | Thuế, công nợ, chấm công, lương |

> `HR_STAFF` là vai trò mới. CSDL mới chạy `db/seed.sql` sẽ có sẵn vai trò này;
> với CSDL đã khởi tạo trước bản sửa, chạy thêm `db/seed-hr-role.sql`.

## Ma trận chức năng

| STT | Chức năng | Tác nhân | Vai trò được phép | API chính |
|---:|---|---|---|---|
| 1 | Đăng nhập | Người dùng hệ thống | Công khai | `POST /api/auth/login` |
| 2 | Đăng xuất | Người dùng hệ thống | Đã đăng nhập | `POST /api/auth/logout` |
| 3 | Đổi mật khẩu | Người dùng hệ thống | Đã đăng nhập | `POST /api/auth/change-password` |
| 4 | Tra cứu, cảnh báo thuế qua AI | Người dùng hệ thống | Đã đăng nhập (khi chức năng được triển khai) | — |
| 5 | Đăng ký và duyệt nghỉ phép | Người dùng hệ thống, Nhân sự | Tạo đơn: đã đăng nhập; duyệt/đăng ký hộ: `HR_STAFF` | `/api/leave-requests/**` |
| 6 | Kiểm kê kho | Nhân viên kho | `WAREHOUSE_STAFF` | `/api/stocktakes/**` |
| 7 | Quản lý sản phẩm | Nhân viên kho | `WAREHOUSE_STAFF`; kế toán chỉ được xem để gán thuế | `/api/products/**` |
| 8 | Quản lý nhà cung cấp | Nhân viên kho | `WAREHOUSE_STAFF`; kế toán chỉ được xem để đối chiếu công nợ | `/api/suppliers/**` |
| 9 | Nhập hàng từ nhà cung cấp | Nhân viên kho | `WAREHOUSE_STAFF`; kế toán được xem phiếu nhập | `/api/purchase-orders/**` |
| 10 | Bán hàng tại quầy | Nhân viên bán hàng | `SALES_STAFF` | `/api/invoices/**`, `/api/variants/pos` |
| 11 | Quản lý khách hàng | Nhân viên bán hàng | `SALES_STAFF` | `/api/customers/**` |
| 12 | Cấu hình thuế | Kế toán | `ACCOUNTANT`; nhân viên kho chỉ được đọc danh mục thuế | `/api/tax-categories/**` |
| 13 | Trả nợ nhà cung cấp | Kế toán | `ACCOUNTANT` | `/api/suppliers/payments`, `/api/suppliers/debts`, `/api/suppliers/{id}/opening-payments` |
| 14 | Chấm công | Kế toán | `ACCOUNTANT` | `/api/attendances/**` |
| 15 | Tính lương | Kế toán | `ACCOUNTANT` (kèm cấu hình quy tắc lương) | `/api/payrolls/**`, `/api/salary-rules/**` |
| 16 | Quản lý tài khoản | Nhân sự | `HR_STAFF` (chỉ tài khoản nghiệp vụ), `ADMIN` | `/api/admin/users/**` |
| 17 | Quản lý hồ sơ nhân viên | Nhân sự | `HR_STAFF` | `/api/employees/**` |
| 18 | Đối soát giao dịch ngân hàng | Kế toán | `ACCOUNTANT`, `OWNER` (API hiện cũng mở cho `ADMIN`) | `GET/POST /api/bank-transactions/**` |

Ngoài các vai trò ghi trong bảng, `OWNER` được phép ở mọi dòng.

## Phạm vi của ADMIN

ADMIN chỉ còn các nhóm API sau:

| Nhóm | API |
|---|---|
| Quản lý tài khoản, gán vai trò, khóa/mở khóa | `/api/admin/users/**` |
| Cấu hình thông tin công ty | `/api/company/**` |
| Dashboard tổng hợp | `/api/dashboard/**` |
| Tự phục vụ tài khoản của chính mình | đăng xuất, đổi mật khẩu |

ADMIN không còn quyền gọi các API sản phẩm, kho, nhà cung cấp, nhập hàng, bán
hàng, khách hàng, thuế, công nợ, chấm công, lương, duyệt nghỉ phép và hồ sơ
nhân viên.

## Giới hạn của HR_STAFF

HR_STAFF được quản lý tài khoản nhưng không được nâng quyền:

- Không tạo, cập nhật, khóa hoặc mở khóa tài khoản đang có vai trò `ADMIN`/`OWNER`.
- Không gán vai trò `ADMIN`/`OWNER` cho bất kỳ tài khoản nào.
- Chỉ được gán các vai trò nghiệp vụ: `WAREHOUSE_STAFF`, `SALES_STAFF`,
  `ACCOUNTANT`, `HR_STAFF`.
- Quy tắc này được kiểm tra ở `AdminUserService`, không chỉ dựa vào `@PreAuthorize`
  ở controller.

## Quyền đọc bổ trợ

Một số màn hình cần dữ liệu của chức năng khác, nên được cấp quyền đọc tối thiểu:

- Nhân viên kho đọc danh mục thuế (`GET /api/tax-categories`) để chọn thuế khi
  tạo/cập nhật sản phẩm.
- Kế toán đọc sản phẩm (`GET /api/products`, `GET /api/products/{id}`) để gán
  thuế, và đọc nhà cung cấp/phiếu nhập để đối chiếu công nợ.
- Kế toán đọc danh sách/chi tiết hóa đơn (`GET /api/invoices`, `GET /api/invoices/{id}`)
  để gán giao dịch ngân hàng với hóa đơn chuyển khoản khi đối soát.
- Nhân sự duyệt đơn nghỉ phép sẽ tự động cập nhật chấm công cho các ngày nghỉ
  thông qua `LeaveRequestService`, không cần quyền sửa bảng công.
