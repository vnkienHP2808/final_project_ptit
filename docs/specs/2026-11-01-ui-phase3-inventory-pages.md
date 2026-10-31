# Đợt 3: chuyển nhóm Kho và mua hàng sang design system — Nhà cung cấp, Phiếu nhập, Kiểm kê

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux`
**Duyệt:** người dùng duyệt trước spec các đợt còn lại (tối 01/11/2026: "Duyệt hết Spec của Các đợt còn lại").
**Spec gốc:**
- `docs/specs/2026-11-01-ui-design-system-foundation.md`
- `docs/specs/2026-11-01-ui-phase2-sales-pages.md`: quy tắc chuyển đổi ở §4, kiểm thử ở §6 dùng lại nguyên cho đợt này.

## 1. Mục tiêu
- Ba trang `/suppliers`, `/purchase-orders`, `/stocktakes` cùng mọi modal con không còn import `antd` hay `@ant-design/icons`.
- Nghiệp vụ và luồng giữ nguyên, như Đợt 2 §1.
- Mỗi trang xong là một commit: `Hoàn thiện Trang Nhà cung cấp`, `Hoàn thiện Trang Phiếu nhập`, `Hoàn thiện Trang Kiểm kê`.

## 2. Hiện trạng
| Trang | File | Dòng | Điểm cần chú ý |
|---|---|---|---|
| Nhà cung cấp | 16 | 2.816 | Tabs; modal thanh toán (415 dòng): phân bổ FIFO/MANUAL vào phiếu nhập, `InputNumber` tiền, `DatePicker`; công nợ; `Descriptions`; `modal.confirm` |
| Phiếu nhập | 11 | 1.723 | Modal tạo phiếu (609 dòng): dòng hàng sửa trong bảng, chọn sản phẩm/biến thể có tìm kiếm, tiền, VAT, tổng; `DatePicker`; trạng thái thanh toán |
| Kiểm kê | 10 | 1.332 | Modal chi tiết (396 dòng): số lượng thực tế theo từng dòng, chênh lệch; duyệt/từ chối (`StatusBadge kind='stocktake'`) |

## 3. Bổ sung thư viện
Không cần component mới.
- Tiền dùng `MoneyInput`, số lượng dùng `NumberInput`.
- Chọn sản phẩm, nhà cung cấp có tìm kiếm dùng `Combobox` với `onSearch`; ngày dùng `DatePicker`.
- Bảng nhập dòng hàng dùng `DataTable compact` với ô nhập trong `render`, kèm hàng tổng `summary`.

## 4. Từng trang
- **Nhà cung cấp:**
  - danh sách (`FilterBar` + `DataTable` + `Pagination`);
  - form nhà cung cấp `md`;
  - chi tiết `xl`, có tab phiếu nhập và lịch sử thanh toán;
  - modal thanh toán `lg`: chọn cách phân bổ bằng `SegmentedControl` FIFO/Thủ công; bảng phân bổ với `MoneyInput` từng dòng; tổng đã phân bổ phải bằng số tiền trả (giữ đúng kiểm tra hiện có).
  - Trạng thái dùng `StatusBadge kind='purchase'`.
- **Phiếu nhập:**
  - danh sách có lọc ngày và trạng thái;
  - modal tạo phiếu `xl`: nhà cung cấp `Combobox`, thêm dòng bằng `Combobox` sản phẩm/biến thể, số lượng `NumberInput`, giá `MoneyInput`, bỏ dòng; `TransactionSummary` tạm tính / VAT / tổng;
  - chi tiết `xl`, có hàng tổng;
  - hủy phiếu qua `useConfirm` (`tone='danger'`).
- **Kiểm kê:**
  - danh sách có lọc trạng thái;
  - tạo phiếu `md`;
  - chi tiết `xl`: cột tồn hệ thống, thực tế (`NumberInput`), chênh lệch tô màu (dương xanh, âm đỏ, dùng `--money-positive` / `--money-negative`);
  - gửi duyệt / duyệt / từ chối qua `useConfirm`.

## 5. Kiểm thử
Như Đợt 2 §6. Thêm:
- **Thanh toán nhà cung cấp:** phân bổ thủ công vượt hoặc thiếu so với số tiền trả thì không gửi và hiện câu lỗi hiện có; FIFO gửi đúng payload.
- **Phiếu nhập:** thêm cùng biến thể hai lần thì xử lý đúng như logic cũ (cộng dồn hoặc báo trùng, đọc code); tổng tiền đúng; nhập số lượng sai không ra NaN.
- **Kiểm kê:** chênh lệch = thực tế − hệ thống; nút duyệt chỉ hiện với đúng vai trò.
- Thêm `suppliers`, `purchase-orders`, `stocktakes` vào `DONE_PAGES` của `src/app/pages/no-antd.test.ts`.

## 6. Ngoài phạm vi
Giống Đợt 2 §7.
