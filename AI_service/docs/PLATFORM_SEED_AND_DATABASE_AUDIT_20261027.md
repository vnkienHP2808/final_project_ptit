# Pull dev, seed và kết nối hai DB — 27/10/2026

> Cập nhật sau khi được yêu cầu dựng ERP: đã tạo, nạp seed và nối reader. Xem [kết quả setup local](LOCAL_ERP_SETUP_20261027.md). Phần dưới giữ kết luận tại thời điểm trước setup; file inventory JSON liên kết trong bài đã được cập nhật thành trạng thái sau setup.

## Đồng bộ Git

- Đã pull `origin/dev` tại `d48fb30` vào nhánh hiện tại `feature/ai`, merge commit `d039eb3`, không xung đột. Không push.
- Trước pull không có đường dẫn cập nhật từ dev trùng với file local đang thay đổi. Đã đối chiếu SHA-256 của 798 file local trước/sau: không file nào bị thay đổi.
- Patch và manifest kiểm tra giữ ở `.git/codex-checkpoints/before-dev-pull-20261027/`.
- Thay đổi Java/FE/SQL nhận từ dev là code upstream được merge; không sửa thủ công Java BE hoặc chạy lại seed trong lượt kiểm tra này.

## Seed nằm ở đâu

- `db/init.sql`: schema ERP. Java dùng Hibernate validate; đây là schema đầu vào chứ không phải do AI Alembic tạo.
- `db/seed.sql`: seed chính, sau dev pull có 4 nhãn VAT 0/5/8/10 và 8 product insert: Nuoc suoi, Tra xanh, Ca phe rang xay, Banh quy bo, Giay A4, Sach ke toan, The dien thoai, Ca phe nhan xuat khau. Có SKU/biến thể và dữ liệu giao dịch test. Đây là dữ liệu mẫu của platform, không phải bảng đáp án pháp luật đã kiểm toán.
- `db/seed-dashboard-uc20.sql`: dữ liệu bổ sung dashboard.
- `db/seed-hr-role.sql`: vai trò nhân sự.
- `db/migrations/002_ai_inputs.sql`: cột ngữ cảnh công ty, mô tả sản phẩm, thông tin phân loại thuế và grant SELECT cho `ai_reader` nếu role đã được provision. Migration không tạo mật khẩu/role; dữ liệu cũ để `LEGACY_*`/`UNCLASSIFIED` khi chưa xác định.
- Root `docker-compose.yml` mount thứ tự `init → seed → 002_ai_inputs`. Init scripts chỉ chạy khi volume PostgreSQL mới; git pull không tự nạp seed vào DB có sẵn. Seed có UPDATE/DELETE và dữ liệu nhân sự, nên không chạy lại cả file chỉ để kiểm tra sản phẩm.

## Hai database theo kế hoạch

Theo `db/README.md`, hai **logical database**: ERP do Spring Boot sở hữu và AI do AI_service sở hữu. Không cần hai máy chủ vật lý. AI đọc ERP bằng user SELECT giới hạn, không tạo bảng AI trong ERP và không dùng Alembic lên ERP.

| Phần | Bằng chứng local | Kết luận |
|---|---|---|
| AI DB | PostgreSQL Docker ở localhost:5433, DB `ai`, Alembic `0006`; 280 document active, 14.639 chunk active và 65 archived | Đã chạy và có corpus/chat thực |
| ERP DB trên PostgreSQL Docker AI | Danh sách DB không có `erp` hay `smallbiz_manager`; các DB còn lại là AI và DB kiểm thử | Chưa có ERP trên server này |
| ERP PostgreSQL native | Cổng 5432 đang listen; cấu hình Java mặc định chỉ DB `smallbiz_manager`; lần đọc bằng cấu hình mặc định lỗi xác thực | Chưa xác nhận DB/tables/seed thực tế; không kết luận DB platform không tồn tại |
| Kết nối AI → ERP | `erp_read_database_url` không được cấu hình trong settings hiện tại | Chưa nối |
| User chỉ đọc ERP | Không có `ai_reader` trên server AI đã kiểm tra; chưa truy cập được server ERP | Chưa xác nhận provision theo kế hoạch trên ERP |
| Đường gọi sản phẩm trong chat | Có `ERPDataTool.products()` và `company_context()`, nhưng bootstrap/chat use case hiện chưa inject/gọi tool này | Chưa có luồng hỏi đáp sản phẩm platform đầu cuối |

Role `ai_service` trên Docker local hiện là superuser do bootstrap dev. Điều đó không chứng minh đã có ranh giới quyền SELECT của ERP như thiết kế; cần cấu hình user ERP riêng khi nối.

Kết quả đọc thực tế (không chứa mật khẩu/token): [PLATFORM_DATABASE_AUDIT_20261027.json](verification/PLATFORM_DATABASE_AUDIT_20261027.json). Tất cả truy vấn thực hiện trong transaction READ ONLY. Không ghi dữ liệu nghiệp vụ, không gọi LLM.

## Ý nghĩa cho yêu cầu hỏi thuế sản phẩm

Hỏi pháp luật chung có thể dùng thông tin người dùng nhập. Hỏi một sản phẩm đang có của doanh nghiệp cần chọn đúng sản phẩm từ ERP và đọc thuộc tính của nó. Chỉ có tên hoặc `tax_category_id` không đủ để luôn kết luận thuế suất pháp lý; phải phân biệt dữ liệu doanh nghiệp đang khai báo với căn cứ luật tại ngày/giao dịch được hỏi.

Luồng cần nối: **chọn SKU/product ID → đọc dữ liệu ERP bằng quyền SELECT → xác nhận dữ kiện giao dịch còn thiếu → truy xuất luật từ AI DB → trả kết luận có điều kiện/citation → người dùng đối chiếu**. Không đưa thuế suất seed thẳng vào câu trả lời như kết quả kiểm chứng pháp luật.

Các bước còn lại theo thứ tự:

1. Xác định connection ERP thực tế, đọc danh sách bảng và đếm sản phẩm; nếu DB chưa có dữ liệu thì chuẩn bị seed có phạm vi, không xóa volume AI.
2. Kiểm tra `002_ai_inputs` với schema dev mới, provision `ai_reader` và cấu hình `ERP_READ_DATABASE_URL` trong môi trường local.
3. Kiểm tra tool đọc được đúng công ty/sản phẩm, không có quyền ghi; dữ liệu thiếu giữ UNKNOWN/UNCLASSIFIED.
4. Nối chọn sản phẩm vào request/chat, xử lý tên trùng và SKU, lưu dấu vết dữ liệu sản phẩm dùng cho mỗi câu.
5. Nghiệm thu riêng từng ca sản phẩm và căn cứ tại ngày giao dịch; không gọi lại bộ 50 chỉ để kiểm tra kết nối DB.

Root Compose và AI dev Compose cùng publish PostgreSQL cổng 5433; không khởi chạy chồng hai stack trên cổng ấy và không xóa volume để đổi cấu hình. `db/ai_schema.sql` vẫn là bootstrap revision 0004 trong khi AI runtime đã ở 0006; cài DB AI mới cần chạy Alembic head, không coi bootstrap cũ là đầy đủ snapshot hội thoại.
