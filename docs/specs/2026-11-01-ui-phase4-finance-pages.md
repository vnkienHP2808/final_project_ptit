# Đợt 4: chuyển nhóm Tài chính, thuế, lương sang design system — Đối soát ngân hàng, Mức thuế VAT, Bảng lương, Quy tắc lương, Doanh nghiệp

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Duyệt:** người dùng duyệt trước (tối 01/11/2026).
**Spec gốc:** quy tắc ở Đợt 2 §4 và kiểm thử ở Đợt 2 §6 dùng lại nguyên cho đợt này.

## 1. Mục tiêu
- Năm trang `/bank-transactions`, `/tax-categories`, `/payrolls`, `/salary-rules`, `/company` không còn import `antd` hay `@ant-design/icons`.
- Nghiệp vụ và luồng giữ nguyên.
- Mỗi trang xong là một commit `Hoàn thiện Trang <tên>`, với các tên: Đối soát ngân hàng, Mức thuế VAT, Bảng lương, Quy tắc lương, Doanh nghiệp.

## 2. Hiện trạng và điểm khó
| Trang | File / dòng | Điểm cần chú ý |
|---|---|---|
| Đối soát ngân hàng | 9 / 1.087 | `StatusBadge kind='bank'` đã có; modal gán hóa đơn (chọn nhiều bằng Checkbox); hoàn tiền; lọc ngày |
| Mức thuế VAT | 14 / 1.179 | Bảng mức thuế; form có `InputNumber` phần trăm và ngày hiệu lực |
| Bảng lương | 10 / 1.184 | **Chọn tháng** (`DatePicker picker='month'`); `Form` của Ant Design trong modal sửa lương; `Popconfirm`; duyệt và chi trả (`DRAFT` → `APPROVED` → `PAID`) |
| Quy tắc lương | 21 / 2.137 | `Tabs`; `Drawer` "quy tắc đang hiệu lực"; `Form` + `Row`/`Col`; `Switch`; form chính sách thuế (331 dòng) |
| Doanh nghiệp | 3 / 593 | `AutoComplete` tên ngân hàng (gõ tự do hoặc chọn gợi ý); `Skeleton` |

## 3. Bổ sung thư viện (trước khi chuyển trang)
1. **`MonthPicker`** (mới, `extra/`):
   - Giá trị là `Dayjs | null`, luôn là ngày đầu tháng. Ô hiển thị `MM/YYYY`, gõ được; sai định dạng thì `aria-invalid`.
   - Nút lịch mở `Popover` với lưới 12 tháng và nút chuyển năm.
   - Có `minMonth`, `maxMonth`, `resetKey`. Hàm `parseVnMonth` / `formatVnMonth` đặt trong `vn-format.ts`.
   - Dùng ở Bảng lương; Đợt 5 dùng lại cho Chấm công và Dashboard.
2. **`Combobox` thêm chế độ `freeText`:**
   - `freeText?: boolean`, `onTextChange?(text)`: người dùng giữ được chữ tự gõ không có trong gợi ý (thay `AutoComplete` của Ant Design).
   - Chọn gợi ý thì gọi `onChange(option)` như cũ.
3. **Hướng dẫn bỏ `Form` của Ant Design:**
   - Thay bằng `react-hook-form` (`register` cho `Input`/`Select`/`Textarea`; `Controller` cho `NumberInput`, `MoneyInput`, `DatePicker`, `MonthPicker`, `Switch`, `Checkbox`, `Combobox`).
   - `rules` cũ chuyển nguyên câu lỗi sang `rules` của react-hook-form. Lỗi hiện qua `Field error`.
   - `Row`/`Col` thay bằng lưới Tailwind (`grid grid-cols-2 gap-4`).
4. `Drawer` → `SidePanel overlay`, đã có sẵn và đóng được bằng Esc.

## 4. Từng trang
- **Đối soát ngân hàng:**
  - danh sách với `StatusBadge kind='bank'`, số tiền dạng `Money tone='auto'`, lọc ngày bằng `DateRangePicker` và trạng thái;
  - modal gán hóa đơn `lg`: `DataTable selectable`, tổng đã chọn so với số tiền giao dịch;
  - hoàn tiền qua `useConfirm`.
- **Mức thuế VAT:** danh sách và form `md`. Thuế suất dùng `NumberInput decimals={2}` kèm `suffix='%'`; ngày hiệu lực dùng `DatePicker`.
- **Bảng lương:**
  - chọn tháng bằng `MonthPicker`;
  - bảng tổng hợp có hàng tổng;
  - chi tiết bảng lương bằng `DescriptionList` và `DataTable`;
  - modal sửa `md` dùng react-hook-form, các ô tiền dùng `MoneyInput`;
  - duyệt và chi trả qua `useConfirm` (thay `Popconfirm`).
- **Quy tắc lương:** các tab; bảng quy tắc; form quy tắc và form chính sách thuế dùng react-hook-form; "quy tắc đang hiệu lực" mở bằng `SidePanel overlay`; bật/tắt bằng `Switch`.
- **Doanh nghiệp:**
  - thẻ thông tin công ty (`Card` + `DescriptionList`, sửa tại chỗ như hiện tại);
  - thẻ tài khoản ngân hàng: tên ngân hàng bằng `Combobox freeText`;
  - đang tải hiện `Skeleton`.

## 5. Kiểm thử
Như Đợt 2 §6. Thêm:
- **`MonthPicker`:** gõ `11/2026` → ngày 01/11/2026; gõ `13/2026` báo lỗi; chọn trên lưới tháng; `resetKey`.
- **`Combobox freeText`:** giữ chữ tự gõ; chọn gợi ý vẫn hoạt động.
- **Bảng lương:** đổi tháng gọi lại hook; sửa lương báo lỗi bắt buộc như câu cũ; duyệt hỏi xác nhận.
- **Quy tắc lương:** `SidePanel` mở và đóng bằng Esc; form báo lỗi như cũ.
- **Đối soát:** gán hóa đơn gửi đúng danh sách id đã chọn.
- Thêm năm thư mục vào `DONE_PAGES`.

## 6. Ngoài phạm vi
Giống Đợt 2 §7.
