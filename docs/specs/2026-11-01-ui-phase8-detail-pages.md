# Đợt 8: bỏ cột Thao tác, bấm dòng mở trang chi tiết hoặc panel (theo bản Design)

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Duyệt:** người dùng duyệt 01/11/2026 ("cứ tiến hành thử"), giữ mũi tên `›` cuối dòng.

**Nguồn:** UI kit `docs/design-system-export/ui_kits/web-app/screens.jsx`:
- `ProductsScreen`: bảng không có cột Thao tác, cuối dòng có mũi tên `›`, `onRowClick` sang trang chi tiết.
- `ProductDetailScreen`: `PageHeader` có tên, badge và các nút "Hỏi trợ lý về sản phẩm này", Sửa, Xóa; có tab; cột phải là thẻ tóm tắt.
- `BankScreen`: bấm dòng mở `SidePanel overlay`, nút xử lý nằm ở chân panel.

**Sửa lại quyết định cũ:**
- Spec Đợt 2 §1 ghi "Giữ nguyên luồng: không tách trang chi tiết riêng, không thêm route". Ghi chú đó trái với bản Design và **bị thay** bằng spec này.
- Người dùng đã chọn hướng "Trang riêng + panel" ngày 01/11/2026.

## 1. Mục tiêu
- Không bảng nào còn cột Thao tác. Cuối mỗi dòng có thể bấm là mũi tên `›`.
- Bấm vào dòng sẽ mở:
  - **trang chi tiết riêng** (có route) với đối tượng nhiều thông tin;
  - **panel bên phải** với danh mục nhỏ.
- Mọi nút đang có ở cột Thao tác và ở các modal chi tiết đều chuyển vào đầu trang chi tiết hoặc chân panel. **Không mất chức năng nào.** Điều kiện hiện nút giữ nguyên: theo vai trò và theo trạng thái bản ghi.
- Các form tạo và sửa vẫn là hộp thoại (`Dialog`), vì bản Design không vẽ form sửa. Nút "Sửa" mở đúng form đang có.

## 2. Thư viện và khung chung (commit đầu tiên)
1. **`DataTable`**
   - Dòng có `onRowClick` thì có `tabIndex=0`; phím Enter hoặc Space mở dòng; có viền focus.
   - Thêm cột mũi tên `›` ở cuối dòng.
   - Bấm trúng nút, link hay ô nhập trong dòng thì không mở dòng (phần này đã sửa, đang chờ commit).
2. **`DetailPage`** (`app/layout/detail-page` hoặc `shared/components/detail-page`)
   - Khung theo `ProductDetailScreen`: `PageHeader` (title, meta, description, actions), `Tabs` tùy chọn, lưới gồm nội dung chính và cột phải 300 px.
   - Có sẵn các trạng thái đang tải, không tìm thấy (404, có nút "Về danh sách") và lỗi tải (nút "Thử lại").
3. **Breadcrumb động**
   - Trang chi tiết đặt nhãn cấp ba qua context. Ví dụ: Trang chủ › Sản phẩm (link về danh sách, giữ bộ lọc cũ nếu có) › Nước suối.
   - `nav.config` vẫn khớp nhãn menu theo tiền tố như hiện nay.
4. **Route con**
   - Thêm `products/:id`, `invoices/:id`, `purchase-orders/:id`, `stocktakes/:id`, `customers/:code`, `suppliers/:code`, `employees/:code`.
   - Đều dùng `lazy` và cùng điều kiện vai trò với route danh sách. Sidebar vẫn sáng mục cha.
5. **Panel trợ lý nhận ngữ cảnh sản phẩm**
   - Context `useAssistantPanel()` có thêm `openWith({ products: [{ id, name }] })`.
   - `AssistantSidePanel` và `AssistantConversation` nhận `initialProducts`. Sản phẩm hiện thành chip ngữ cảnh, tối đa 3 như hiện nay, và câu hỏi gửi kèm `product_ids`.
   - Panel đang mở thì thêm sản phẩm vào ngữ cảnh, không xóa hội thoại.

## 3. Trang chi tiết riêng
| Trang | Route và nguồn dữ liệu | Nút ở đầu trang | Nội dung |
|---|---|---|---|
| Sản phẩm | `/products/:id`, `GET /products/{id}` | **Hỏi trợ lý về sản phẩm này**; Sửa, Xóa (`canWrite`). Xóa xong về danh sách | Tab Thông tin (ảnh, nhóm, đơn vị, VAT, mô tả) và tab Biến thể (bảng biến thể, thêm cột Tồn tối thiểu). Cột phải: thẻ Tồn kho có giá trị tồn = Σ tồn × giá vốn; thẻ Hình ảnh |
| Hóa đơn | `/invoices/:id`, `GET /invoices/{id}` | Xác nhận đã nhận chuyển khoản, Hủy (khi `DRAFT` và chuyển khoản); In và các nút đang có trong modal chi tiết | Nội dung modal chi tiết hiện nay. Cột phải: tổng tiền, thanh toán, khách hàng |
| Phiếu nhập | `/purchase-orders/:id`, `GET /purchase-orders/{id}` | Sửa nháp, Chốt, Hủy nháp (`canWrite` và `DRAFT`) | Thông tin phiếu và bảng dòng hàng. Cột phải: tổng tiền, đã trả, còn nợ |
| Kiểm kê | `/stocktakes/:id`, `GET /stocktakes/{id}` | Gửi duyệt, Duyệt, Từ chối, Xóa (theo trạng thái như hiện nay) | Bảng nhập số đếm, lọc nhóm hàng như trong modal hiện nay |
| Khách hàng | `/customers/:code` (xem §4) | Sửa, Xóa (`canWrite`) | Thông tin khách. Lịch sử hóa đơn là bảng trên trang; bấm dòng sang `/invoices/:id`. Cột phải: nhóm, điểm tích lũy |
| Nhà cung cấp | `/suppliers/:code` (xem §4) | Sửa, Khóa/Mở khóa (`canWrite`); Trả tiền, Trả nợ đầu kỳ (`canManageDebt`) | Tab Thông tin, Phiếu nhập (bấm dòng sang `/purchase-orders/:id`), Phiếu chi (bấm dòng mở panel chi tiết phiếu chi), Công nợ (chỉ `canManageDebt`). Tab công nợ ở trang danh sách: bấm dòng sang trang NCC, tab Công nợ |
| Nhân viên | `/employees/:code` (xem §4) | Sửa, Liên kết/Gỡ liên kết tài khoản, Xóa | Thông tin cá nhân, công việc, bảo hiểm/thuế, tài khoản, tệp hợp đồng |

Từ trang chi tiết, bấm "Sửa" mở form như hiện nay. Lưu xong thì tải lại trang chi tiết.

## 4. Khách hàng, Nhà cung cấp, Nhân viên: backend không có API lấy theo id
- Backend chỉ có `GET /customers`, `/suppliers`, `/employees` dạng danh sách. Không có `/{id}`.
- **Ruling:**
  - Route dùng **mã** (`KH-00001`, `NCC-00001`, `NV-00001`).
  - Trang gọi API danh sách với `search=<mã>` rồi lấy đúng bản ghi có mã khớp tuyệt đối. Không khớp thì hiện trạng thái không tìm thấy.
  - **Vì:** tải lại trang và chia sẻ link vẫn đúng mà không phải sửa Java.
  - **Nếu sai** (mã trùng, hoặc API tìm kiếm không tìm theo mã): báo người dùng và đề nghị nhóm platform thêm `GET /{id}`.
- Ghi đề nghị cho nhóm platform: thêm `GET /api/customers/{id}`, `/api/suppliers/{id}`, `/api/employees/{id}`. Khi có thì đổi sang id.

## 5. Panel bên phải (`SidePanel overlay`, rộng 480–560)
| Bảng | Nội dung panel | Nút ở chân panel |
|---|---|---|
| Đối soát ngân hàng | Nội dung modal chi tiết hiện nay | Gán hóa đơn, Đánh dấu đã hoàn tiền (theo trạng thái) |
| Mức thuế VAT | Tên, thuế suất, hiệu lực, mô tả/căn cứ, số sản phẩm | Sửa, Gán sản phẩm, Xóa (`canWrite`) |
| Nhóm hàng (tab) | Tên, chiết khấu tối đa, số sản phẩm | Sửa, Xóa (`canWrite`) |
| Quy tắc lương | Các trường của quy tắc, hiệu lực | Sửa, Xóa |
| Biểu thuế TNCN | Hiện là thẻ, không phải bảng. Bấm vào thẻ mở panel hiện các bậc thuế | Sửa, Xóa |
| Nghỉ phép | Nội dung modal chi tiết hiện nay | Duyệt, Từ chối (quản lý và `PENDING`) |
| Tài khoản | Thông tin, vai trò, trạng thái | Sửa, Khóa/Mở khóa/Kích hoạt, Vô hiệu hóa (theo `canManageUser`) |
| Bảng lương | Thu nhập và khấu trừ (nội dung Dialog hiện nay) | Sửa dòng lương (khi `DRAFT`) |

Các modal đang lồng nhiều tầng (lịch sử NCC → phiếu chi → phiếu nhập) đổi thành điều hướng sang trang chi tiết hoặc panel tương ứng.

## 6. Ngoài phạm vi (bản Design có nhưng backend chưa có API)
- Tab **Lịch sử kho** của sản phẩm: DB có bảng `stock_movements` nhưng chưa có API.
- Công tắc **Đang kinh doanh**: bảng `products` không có cờ bật/tắt bán.
- Bộ lọc **Tồn kho** (Còn hàng / Sắp hết / Hết hàng) ở danh sách Sản phẩm: API danh sách không hỗ trợ.
- Ghi ba mục này vào NOTES để nhóm platform bổ sung. Chấm công, Trang chủ, Doanh nghiệp không có bảng dạng danh sách nên không đổi.

## 7. Kiểm thử
- Mỗi trang có test:
  - bấm dòng và nhấn Enter đều mở đúng trang hoặc panel;
  - nút trong trang hoặc panel hiện đúng theo vai trò và trạng thái;
  - xóa xong thì về danh sách;
  - id hoặc mã không tồn tại thì hiện trạng thái không tìm thấy.
- Test toàn cục: không file bảng nào còn cột `key: 'actions'`.
- `npx vitest run`, `tsc -b`, `npm run lint`, prettier, build đều xanh.
- Chụp ảnh với backend thật cho từng trang chi tiết và từng panel, ở cả theme sáng và tối.
- Review độc lập theo nhóm trang.

## 8. Commit (local, người dùng xem rồi tự push)
1. `Khung trang chi tiết và panel theo Design` (§2, gồm cả sửa bấm dòng đang chờ).
2. Mỗi trang chi tiết một commit `Hoàn thiện Trang chi tiết <tên>`: Sản phẩm, Hóa đơn, Phiếu nhập, Kiểm kê, Khách hàng, Nhà cung cấp, Nhân viên.
3. `Hoàn thiện panel chi tiết các danh mục` (§5).
