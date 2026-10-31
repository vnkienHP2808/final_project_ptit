# Đợt 5: chuyển nhóm Nhân sự, quản trị, Dashboard, trang lỗi sang design system

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Duyệt:** người dùng duyệt trước (tối 01/11/2026).
**Spec gốc:**
- quy tắc ở Đợt 2 §4 và kiểm thử ở Đợt 2 §6;
- `MonthPicker` và cách bỏ `Form` của Ant Design ở Đợt 4 §3.

## 1. Mục tiêu
- Các trang `/employees`, `/attendances`, `/leave-requests`, `/admin/users`, `/` (Dashboard), `/403`, `*` (404) không còn import `antd` hay `@ant-design/icons`.
- Mỗi trang xong là một commit:
  - `Hoàn thiện Trang Nhân viên`, `Hoàn thiện Trang Chấm công`, `Hoàn thiện Trang Nghỉ phép`, `Hoàn thiện Trang Tài khoản`, `Hoàn thiện Trang chủ`;
  - riêng hai trang lỗi gộp một commit `Hoàn thiện Trang 403 và 404`.

## 2. Hiện trạng và điểm khó
| Trang | File / dòng | Điểm cần chú ý |
|---|---|---|
| Nhân viên | 1 / 907 | **Một file duy nhất.** `Form` Ant Design nhiều trường (họ tên, ngày sinh, BHXH, lương đóng BHXH, người phụ thuộc…); `Upload` (nhập danh sách); `Popconfirm`; form liên kết tài khoản |
| Chấm công | 5 / 1.476 | Chọn tháng; lịch chấm công (`attendance-calendar`, `Popover` theo ngày, `Segmented`); modal nhập Excel (`Upload.Dragger`); modal ngày nghỉ, ngày lễ |
| Nghỉ phép | 3 / 766 | `Form` (loại nghỉ, từ ngày–đến ngày, lý do); duyệt / từ chối; `StatusBadge kind='leave'` |
| Tài khoản | 20 / 1.934 | Bảng người dùng; form có chọn nhiều vai trò (`role-picker`, Checkbox); khóa / mở khóa; đặt lại mật khẩu |
| Dashboard | 10 / 1.197 | Thẻ số liệu (`StatCard`); biểu đồ doanh thu `recharts`; `Progress` công nợ; chọn tháng chi phí nhân sự; trạng thái lỗi (`Result`) |
| 403 / 404 | 2 / 37 | `Result` |

## 3. Quyết định riêng
- **Nhân viên:**
  - **Ruling:** tách `index.tsx` (907 dòng) thành `components/` (bảng, form, modal liên kết tài khoản) và `hooks/` theo khuôn các trang khác, vì không viết lại giao diện an toàn được trong một file 900 dòng.
  - Logic gọi service và luật kiểm tra giữ nguyên câu chữ.
- **Dashboard:**
  - Giữ `recharts`, đổi màu theo token: dùng `getComputedStyle` để lấy giá trị CSS var `--blue-600`, `--cyan-500`, `--slate-400` khi render.
  - Trục và lưới dùng `--border-subtle` / `--text-muted`; tooltip dùng nền `--surface-card`. Số tiền dùng `formatMoney(v, { compact: true })`.
- **403/404:** `StateView` (`permission` / `no-results`) kèm nút "Về trang chủ". Mã lỗi hiện ở `code`.
- **Chấm công:** lịch tháng là lưới tự dựng bằng Tailwind theo token. Popover theo ngày dùng `Popover`; `Segmented` → `SegmentedControl`; nhập Excel dùng `FileUpload accept='.xlsx,.xls'`.

## 4. Kiểm thử
Như Đợt 2 §6. Thêm:
- **Nhân viên:** các luật bắt buộc và định dạng email báo đúng câu cũ; sửa thì điền sẵn; xóa qua `useConfirm`.
- **Chấm công:** đổi tháng tải lại; bấm một ngày mở Popover chỉnh trạng thái; Esc chỉ đóng Popover.
- **Nghỉ phép:** từ ngày lớn hơn đến ngày thì báo lỗi theo logic cũ; duyệt / từ chối hỏi xác nhận.
- **Tài khoản:** chọn nhiều vai trò gửi đúng mảng; khóa tài khoản hỏi xác nhận.
- **Dashboard:** mỗi khối hiện trạng thái lỗi riêng kèm nút thử lại; số liệu dạng tiền rút gọn.
- **403/404:** nút về trang chủ.
- Thêm các thư mục vào `DONE_PAGES`.
