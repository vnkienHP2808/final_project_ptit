# ERP local đã dựng và kết nối — 27/10/2026

## Kết quả

Hai logical database hiện cùng nằm trên PostgreSQL Docker `ai_service-postgres-1`, host `localhost`, port `5433`:

| DB | Chủ sở hữu / quyền dùng | Dữ liệu |
|---|---|---|
| `ai` | AI_service hiện có | Giữ revision 0006, 280 tài liệu, 14.704 chunk tổng gồm lịch sử |
| `erp` | `erp_owner`; AI kết nối bằng `ai_reader` | 8 sản phẩm, 8 biến thể/SKU, 4 nhóm thuế, 4 danh mục, 15 hóa đơn/15 dòng hàng, 13 đơn nhập |

Không thay đổi Java BE, FE hoặc các file SQL upstream. Không chạy root Compose, xóa volume, tác động PostgreSQL native cổng 5432, re-chunk hoặc nạp lại corpus. Không gọi LLM/API trả phí.

## Cách dựng đã thực hiện

`scripts/setup_local_erp.py` kiểm tra đích là server local hiện có và DB nguồn `ai`, xác nhận `erp` chưa tồn tại, rồi tạo `erp` với owner riêng không có superuser/CREATEDB/CREATEROLE.

Nạp đúng ba file đã pull từ dev: `db/init.sql`, `db/seed.sql`, `db/migrations/002_ai_inputs.sql`. Schema, seed và migration chạy trong cùng transaction; không tự chỉnh các dòng seed để làm đáp án thuế. Manifest SHA-256 của ba file lưu trong báo cáo.

Các tài khoản `erp_owner` và `ai_reader` dùng mật khẩu ngẫu nhiên. Mật khẩu không có trong code hoặc báo cáo kiểm tra. Chỉ thêm `ERP_READ_DATABASE_URL` vào `.env`; so sánh các giá trị cấu hình trước/sau xác nhận không đổi key khác.

- File credential local: `.run/erp-local-credentials.json`.
- File môi trường để chạy Java với DB mới: `.run/erp-platform.local.env` (DB_URL JDBC, DB_USERNAME, DB_PASSWORD).
- Bản sao `.env` trước sửa: `.run/before-erp-setup.env`.

Các đường dẫn trên và `.env` đều được `git check-ignore` xác nhận bỏ qua. Khi chạy Java cần nạp cấu hình local trong file dành cho Java; chưa khởi động Java/FE hoặc sửa cấu hình chung của nhóm.

Lệnh hỗ trợ dựng có dry-run mặc định; `--apply` chỉ nạp khi DB trống hoặc là bootstrap đã xác nhận đúng manifest. DB có dữ liệu không thuộc bootstrap sẽ bị từ chối nạp seed lại. Không in password/connection URL đầy đủ ra log.

## Kiểm chứng thực tế

`scripts/verify_local_erp.py` chạy **14 kiểm tra, tất cả đạt**:

- Kết nối bằng `ai_reader`, mặc định transaction READ ONLY; role không có đặc quyền hoặc membership kế thừa.
- Chỉ SELECT đúng danh sách bảng được cấp; không có quyền ghi bảng hoặc CREATE trong public schema.
- Đã thử UPDATE/DELETE với `WHERE false` trong transaction chuyển sang READ WRITE để xác minh ACL vẫn từ chối, không chỉ dựa vào mặc định READ ONLY. Transaction được rollback.
- Bị từ chối SELECT trên `users`, `employees` của ERP và `legal_documents` của AI, kể cả truy vấn không trả hàng nào.
- `ERPDataTool.products()` đọc đủ 8 product. Lọc đúng product ID; danh sách ID rỗng trả rỗng; ID không hợp lệ bị từ chối.
- Truy vấn doanh số theo ngày và tồn kho chạy được qua reader.
- Hồ sơ `UNKNOWN` không tự trở thành thông tin doanh nghiệp đã xác nhận.

Số tài liệu/chunk và revision AI trước/sau setup không đổi. AI BE đã restart để đọc `.env` mới; không thực hiện một request chat trả phí để thử việc kết nối.

Artifacts không chứa credential:

- [Kết quả tạo và nạp ERP](verification/LOCAL_ERP_SETUP_20261027.json).
- [Kiểm chứng quyền và tool đọc](verification/LOCAL_ERP_READER_VERIFICATION_20261027.json).
- [Inventory hai DB sau setup](verification/PLATFORM_DATABASE_AUDIT_20261027.json) — đây là file inventory hiện hành được script cập nhật; trạng thái trước setup được mô tả trong báo cáo audit trước.

Ruff ba script setup/verify/audit đạt. Không chạy lại bộ benchmark chat hoặc RAGAS.

## Giới hạn và bước kế tiếp

**Đã hoàn thành dựng DB, seed, quyền đọc và nối chọn sản phẩm vào API/UI chat local.** Chi tiết hợp đồng và kiểm thử ở [PRODUCT_CHAT_INTEGRATION_20261027.md](PRODUCT_CHAT_INTEGRATION_20261027.md).

Seed có các nhãn 0/5/8/10 nhưng metadata migration giữ `LEGACY_*` và `UNCLASSIFIED`; công ty chưa xác nhận loại hình/phương pháp thuế/ngành. Mô tả sản phẩm còn trống; product master hiện không có trường HS code. Không suy thuế suất hợp pháp chỉ từ tên, tax_category_id hay nhãn VAT seed.

Bước tiếp theo về chất lượng là rà dữ kiện sản phẩm và thử một ca hỏi thuế với model thật có giới hạn. Lượt setup/tích hợp này chưa gọi model trả phí để khẳng định các mức thuế seed đã đúng.
