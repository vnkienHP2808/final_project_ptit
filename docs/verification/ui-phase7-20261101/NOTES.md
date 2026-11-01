# Đối chiếu giao diện Đợt 7: gỡ Ant Design (01/11/2026)

## Đã làm theo spec
- Lớp chờ toàn trang (`shared/components/loading`) dùng `Spinner` của design system trên nền `--surface-overlay`.
  - Nằm trên hộp thoại, dưới toast (`z-toast - 1`) để thông báo lỗi vẫn đọc được.
- `Root.tsx` bỏ `StyleProvider`, `ConfigProvider` (viVN, theme), `App` của Ant Design. Còn `ToastProvider > ConfirmProvider > LoadingProvider > AuthProvider`.
- Xóa thành phần không còn nơi dùng: `check-box`, `modal/pin-modal`, `form-field`, `app/layout/footer`.
- `index.html`: `@layer theme, base, components, utilities;` (bỏ `antd`).
- `index.css`: bỏ khối z-index tạm cho Ant Design (1100/1110/2100/2200), dùng lại token gốc (overlay 40, dialog 50, toast 60, tooltip 70). Vẫn giữ `--layout-dialog-xl`.
- `package.json`: gỡ `antd`, `@ant-design/icons`, `@ant-design/cssinjs`. **Giữ** `@ant-design/icons-svg` vì `Icon` lấy glyph từ đó.
- Test toàn cục `src/test/no-antd-anywhere.test.ts` thay `src/app/pages/no-antd.test.ts`:
  - không file nào trong `src` import `antd`, `@ant-design/icons` hay `@ant-design/cssinjs`;
  - `package.json` không còn ba gói đó;
  - `index.html` không còn layer `antd`.
- Trong DOM của cả 19 trang không còn phần tử nào có class `ant-*` (kiểm bằng Playwright trên bản build).

## Sửa thêm trong lúc kiểm tra (mỗi mục có test đỏ rồi xanh)
- **Ảnh phóng to (`.sb-lightbox`) ngang tầng với toast** sau khi trả z-index về token gốc (dialog + 10 = 60 = toast).
  - Hạ xuống dialog + 8, dưới lớp chờ toàn trang và toast.
  - Test: `tokens.test.ts`.
- **Bảng Nhân viên bị cắt cột Thao tác ở màn 1440 px** (lỗi từ Đợt 5; nút xóa bị che một nửa).
  - Cột Thao tác dính bên phải (`sticky: 'right'`), giống Phiếu nhập và Bảng lương. Ảnh: `p7-13-employees`.
- **Build báo vòng chunk `vendor -> react -> vendor`.**
  - Nguyên nhân: mẫu `'/react/'` bắt nhầm `@floating-ui/react/`.
  - Chunk `react` giờ chỉ gồm `react`, `react-dom`, `scheduler`.
- **Thư viện biểu đồ (recharts) bị gom vào `vendor`**, tức tải ở mọi trang dù chỉ Trang chủ dùng.
  - Đã để Rollup xếp vào chunk lazy của Trang chủ.

## Review độc lập
- **Kết quả:** 0 Critical, 0 Important, 5 Minor.
- **Reviewer đã kiểm, không thấy lỗi:**
  - không còn phụ thuộc ngầm vào Ant Design (locale, plugin dayjs, reset CSS, `App`);
  - thứ tự lớp nổi đúng trong CSS build: panel 30 < overlay 40 < dialog 50 < lớp nổi 55 < ảnh phóng to 58 < lớp chờ 59 < toast 60 < tooltip 70;
  - chunk không vòng;
  - file đã xóa không còn bị tham chiếu;
  - test không bị làm yếu đi.
- **Đã sửa (test đỏ rồi xanh):**
  - **#1 Màu không theo theme:** vài màu Tailwind (`emerald`, `rose`) chưa trỏ sang token nên không đổi ở theme tối. Đã đổi sang `green`/`red` theo token.
    - Test toàn cục mới `src/test/theme-colors.test.ts` cấm thang màu không theo theme và `bg-white`.
  - **#2 Code chết mang màu cứng:** các trường màu cũ không còn ai dùng trong `shared/utils/attendance.util.ts`. Đã xóa, chỉ giữ nhãn.
  - **#3 Nháy trắng khi tải trang ở theme tối:** `index.html` có đoạn script nhỏ đặt `data-theme` từ localStorage trước khi CSS và bundle nạp.
    - Test `src/test/theme-boot.test.ts` chạy đúng đoạn script đó.
- **Ghi lại, chưa sửa (Minor):**
  - **#4** Đổi theme ở một tab thì tab khác chưa đổi theo, đến khi tải lại.
  - **#5** Test quét antd chỉ bắt dạng `from '…'` trong file ts/tsx. Hiện grep tay toàn bộ frontend không còn dấu vết antd.
  - Chữ "Hôm nay" (10px, xanh) trong lịch chấm công ở theme tối có tương phản khoảng 3,6:1, dưới mức AA 4,5:1.

## Bật lại giao diện tối
- **Ruling:** `DARK_MODE_ENABLED = true`.
  - **Vì:** đã chụp theme tối cả 19 trang và các lớp nổi chính: hộp thoại, lỗi kiểm tra form, danh sách gợi ý, POS, lịch chọn ngày, menu tài khoản, toast. Tất cả đọc được.
  - **Nếu sai:** đặt lại `false` trong `src/shared/hook/useThemeMode.ts`. Lựa chọn đã lưu vẫn được nhớ, menu tự ẩn mục đổi giao diện.
- Kiểm theo đường thật trên bản build:
  - menu tài khoản → "Giao diện tối";
  - tải lại trang vẫn tối;
  - menu đổi thành "Giao diện sáng";
  - đăng xuất thì trang đăng nhập tối, logo chữ sáng.
- Biểu đồ Trang chủ đọc lại màu khi đổi theme (`use-chart-colors`).
- Ảnh nền trang đăng nhập là ảnh cố định, giống nhau ở cả hai theme.

## Kích thước bundle (`npm run build`, JS + CSS)
| | Thô | gzip |
|---|---|---|
| Trước (HEAD Đợt 6, còn chunk `antd`) | 1,84 MB | 587 KB |
| Sau | 1,57 MB | 499 KB (−15%) |
| Tải lần đầu sau (các file trong `index.html`) | 0,76 MB | 244 KB |

- Tải lần đầu trước Đợt 7: entry + `react` + `antd` + `vendor` + CSS ≈ 1,41 MB thô, tức giảm khoảng 46%.
  - Số này ước theo tên chunk của bản build cũ, vì thư mục `dist` cũ đã bị ghi đè trước khi kịp đo gzip từng file.
- Vite vẫn cảnh báo chunk lớn hơn 500 kB: chunk lazy của Trang chủ (recharts, khoảng 400 kB). Đây không phải file tải lần đầu.

## Cách chụp
- Backend platform thật chạy cục bộ (dữ liệu seed). Frontend là **bản build production** (`vite build` + `vite preview`), không phải dev server.
- Chụp cả 19 trang ở theme sáng và tối, cùng hộp thoại, form lỗi, POS, lịch, menu, toast.
  - Trong repo chỉ giữ bộ ảnh đại diện dưới đây. Bộ đầy đủ không đưa vào repo cho nhẹ.
- Ảnh:
  - `p7-01-dashboard`, `p7-01-dashboard-dark`: Trang chủ, biểu đồ đổi màu theo theme.
  - `p7-13-employees`: bảng Nhân viên sau khi sửa cột Thao tác.
  - `p7-14-attendances-dark`: lịch chấm công tối (ô màu trạng thái, chú thích).
  - `p7-20-dialog`, `p7-20-dialog-dark`: hộp thoại chi tiết sản phẩm.
  - `p7-31-dark-menu`: menu tài khoản có mục "Giao diện sáng" sau khi bật tối.
  - `p7-32-login-dark`: trang đăng nhập tối.
  - `p7-40-po-errors-dark`: form phiếu nhập báo lỗi ở theme tối.
  - `p7-41-pos-dark`: POS có giỏ hàng.
  - `p7-42-datepicker-dark`: lịch chọn khoảng ngày.
- Không có lỗi JavaScript trên trang.
- Lỗi API duy nhất: 404 `/api/ai/chat/sessions`, do nhánh này chưa có proxy AI (đã biết từ Đợt 6).

## Kiểm thử
- `npm ci` sạch.
- `npx vitest run`: 56 file, 623 test xanh.
  - Số test giảm so với Đợt 6 (632) vì test cũ chạy một lần cho mỗi thư mục trang, nay thay bằng một test quét toàn bộ `src`.
- `npx tsc -b`, `npm run lint`, `npx prettier --check src`, `npm run build`: xanh. Không còn cảnh báo vòng chunk.
