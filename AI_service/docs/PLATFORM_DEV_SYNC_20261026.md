# Đồng bộ dev và ngữ cảnh Platform — 26/10/2026

## Trạng thái Git

- Người dùng yêu cầu lấy code dev để hiểu Platform hiện tại; làm trên nhánh feature/ai.
- Fetch cập nhật origin/dev từd9e674e tới**1e82e98**;32 commit của dev chưa nằm trong HEAD cũ2baf4c5.
- Merge hoàn tất tại**13e5383**, parents2baf4c5 và1e82e98. origin/dev là ancestor của HEAD sau merge.
- Dev thay291 đường dẫn: backend138,frontend124,api-specs18,db4,attendance-inbox4 và3 đường dẫn khác. Không có fileAI_service trong diff incoming.
- Một conflict ởdocker-compose.yml, liên quan bootstrap seed của dev và migrationAI hiện có. Giữ schema01,seed02,migrationAI03. Migration đặt sau seed để backfill trườngtax_categories.code cho các dòng mẫu; không áp dụng migration/seed lên DB đang chạy.
-447 fileAI đang sửa/chưa track, kèm.env, được soSHA256 trước/sau hoàn tất merge,0 file thay đổi; loại log chạy liên tục khỏi kiểm tra. PhầnAI chưa commit không được đưa vào merge index.
- YAML Compose đã parse và kiểm tra thứ tự3 init script. Chưa chạy build/test toàn bộ Platform hoặc khởi động lại các dịch vụ ERP. Đây không phải kết quả kiểm chứng runtime của Platform mới.

## Những phần hiện có trong mã nguồn Platform

| Phần | Dữ liệu/hành vi thấy trong source |
|---|---|
| Backend | Spring Boot4.1.1,Java21; RESTAPI theo các module trongapi-specs00–16; phân quyền theo vai trò. |
| Frontend | React18,TypeScript,Vite,AntDesign; đã có route xác thực/hồ sơ công ty/nhóm thuế/quy tắc lương/nhân viên/chấm công/nghỉ phép/tài khoản. Không suy mọi API nghiệp vụ đều có màn hình hoàn chỉnh. |
| Hồ sơ doanh nghiệp | CompanyInfo một dòng về cửa hàng: tên,MST,địa chỉ,liên hệ,tài khoản nhận chuyển khoản,lịch nghỉ. Các field bổ sungAI trong migrationSQL chưa tự trở thành field củaJava/APIcompany. |
| Sản phẩm | Product liên kếtCategory vàTaxCategory;ProductVariant cóSKU,barcode,attributes,cost_price,sale_price,minimum_stock. |
| Danh mục thuế | TaxCategory córate,effective_from,effective_to;Product gán nhóm thuế. Không đồng nhất thuế suất đã cấu hình với kết luận hợp pháp về loại hàng/điều kiện giao dịch. |
| Bán hàng/POS | Invoice cóSALE/RETURN,trạng tháiDRAFT/COMPLETED/CANCELLED; chiết khấu,subtotal,tax_amount,total_amount;InvoiceItem lưuvariant,quantity,unit_price,tax_category_id,tax_rate,tax_amount,line_total. |
| Nhập hàng/kho | PurchaseOrderItem lưuunit_cost và snapshot thuế;StockMovement theo biến thể/kho,loại biến động,số lượng có dấu,tham chiếu chứng từ. |
| Nhân sự/lương | Nhân viên,HĐLĐ,chấm công,nghỉ phép,quy tắc lương,Payroll có snapshot lương/phụ cấp/bảo hiểm/TNCN,trạng thái phê duyệt. |
| Dashboard | Tổng hợp doanh thu/giá vốn/chi phí nhân sự/lợi nhuận,tồn kho,công nợ. |

## Liên hệ với scope AI

Platform **đã có cấu trúc SKU và gán nhóm thuế**. Vì vậy kết quả kiểm kêAI.tax_rules=0 trước đó không có nghĩa Platform thiếu danh mục sản phẩm/thuế suất. Lượt này đọc source vàschema, chưa kiểm tra dữ liệu thật củaERP. Hướng tích hợp là kết nối dữ liệu hiện có với căn cứ pháp luật/ngày áp dụng và quyền người dùng, không dựng lại danh mục tương tự ởAI.

AI_service đã cóERPReader cho company/product catalog/sales quantities/stock; chưa thấy adapter tổng hợp đủ dữ kiện tài chính và điều chỉnh thuế cho taskước tínhTNDN. Phải kiểm tra tương thích field giữaERPReader,migration002 vàAPI/entity mới trước khi nối luồng.

Các giới hạn trực tiếp thấy từ source liên quan taskTNDN:

1. InvoiceService tínhgrandTotal=subtotal−discount+tax, lưu vàoinvoices.total_amount. InvoiceRepository.sumNetRevenue cộng/trừtotal_amount choSALE/RETURN đãCOMPLETED. Chỉ sốrevenue dashboard đang mang tổng tiền gồmVAT, chưa tự là doanh thu dùng cho một phương pháp tính thuế cụ thể.
2. sumNetCogs lấyquantity×product_variants.cost_price tại lúc truy vấn. InvoiceItem chưa có field snapshotgiávốn; không dùng cách tổng hợp này để khẳng định đã có giá vốn lịch sử theo bình quân gia quyền.
3. Dashboard.profit=revenue−cogs−staffCost là chỉ số quản trị giản lược. Chưa có đủ chứng minh về chi phí được trừ,thu nhập khác,thu nhập miễn,lỗ chuyển kỳ,ưu đãi hoặc thuế tạm nộp cho quyết toánTNDN.
4. Có thể hỗ trợ ước tính dựa số liệuERP và bổ sung các đầu vào còn thiếu, nhưng phải ghi rõ độ đầy đủ và giả định. TNDN vẫn làtaskchưa được nghiệm thu trọn luồng.

## Các vị trí đã đối chiếu

- `api-specs/README.md`, `api-specs/15-dashboard.yaml`, `docs/authorization-matrix.md`.
- `backend/.../entity/{CompanyInfo,Product,ProductVariant,TaxCategory,Invoice,InvoiceItem,StockMovement,Payroll}.java`.
- `backend/.../repository/InvoiceRepository.java`, `backend/.../service/{InvoiceService,DashboardService,PurchaseOrderService}.java`.
- `frontend/src/app/router.tsx`, `frontend/package.json`, `backend/pom.xml`.
- `db/init.sql`, `db/seed.sql`, `db/migrations/002_ai_inputs.sql`, `docker-compose.yml`.
- `AI_service/app/infrastructure/erp/reader.py`.

Tái kiểm tra trạng thái merge: `git log -1 --format="%h %p %s"`, `git merge-base --is-ancestor origin/dev HEAD`, `git ls-files -u`. Không có conflict còn lại và merge index đã hoàn tất.
