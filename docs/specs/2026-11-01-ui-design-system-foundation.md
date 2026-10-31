# Spec: Nâng cấp FE platform theo design system — Đợt 1: Nền tảng

Ngày: 01/11/2026 · Trạng thái: người dùng duyệt thiết kế trong hội thoại, chờ duyệt bản viết · Nhánh: `feature/ui-ux` · Phạm vi code: `frontend/` (không đụng `backend/`, `AI_service/`, `db/`)

## 1. Bối cảnh và quyết định đã chốt

**Nguồn design system:** bản export "SmallBiz Manager Design System" từ Claude Design (project `43da45a8…`), do người dùng tải về ngày 01/11.
- Design system dựng từ chính codebase này: `frontend`, `menu.constant.ts`, các nhãn trạng thái, `AI_service/test_ui`.
- Đặc điểm kỹ thuật:
  - component React thuần, style bằng class `sb-*` và biến CSS;
  - kiểu khai báo trong `.d.ts`; có theme tối (`data-theme="dark"`);
  - icon là bộ Ant Design Outlined.

**Các quyết định người dùng đã chốt:**
1. **Thứ tự:** đổi giao diện toàn app trước, rồi mới làm trợ lý AI.
2. **Thay hẳn Ant Design** bằng component của design system (cách 3). Hiện có 137 file `.tsx` import `antd`.
3. **Phần design system chưa có:** dùng thư viện headless nhỏ rồi tự style bằng token (cách B).
   - `react-day-picker` cho lịch và khoảng ngày;
   - `@floating-ui/react` cho dropdown, popover và combobox;
   - các phần đơn giản thì tự viết.

**Chia đợt** (mỗi đợt có spec, kế hoạch và kiểm thử riêng; app chạy được sau mỗi đợt):

| Đợt | Nội dung |
|---|---|
| **1 (spec này)** | Nền tảng: token, font, thư viện component, component còn thiếu, vỏ app, trang Đăng nhập, Ant Design tạm sống chung |
| 2 | Bán hàng: Sản phẩm, Hóa đơn, Khách hàng |
| 3 | Kho, mua hàng: Nhà cung cấp, Phiếu nhập, Kiểm kê |
| 4 | Tài chính, thuế, lương: Đối soát ngân hàng, Mức thuế VAT, Bảng lương, Quy tắc lương, Doanh nghiệp |
| 5 | Nhân sự, quản trị: Nhân viên, Chấm công, Nghỉ phép, Tài khoản; Dashboard; trang 403/404 |
| 6 | Trợ lý AI: trang Trợ lý và panel phải, gọi `/api/ai/**`, gửi `Idempotency-Key`, dùng nhóm component `ai` |
| 7 | Gỡ `antd` khỏi `package.json`; không còn import `antd` |

## 2. Mục tiêu và ràng buộc của đợt 1
- **Sau đợt 1:**
  - vỏ app (Sidebar, TopBar, PageHeader, nền) và trang Đăng nhập mang giao diện design system;
  - có đủ thư viện component (cả phần tự bổ sung) để các đợt 2–5 chỉ còn việc chuyển trang;
  - các trang nghiệp vụ chưa chuyển vẫn chạy bằng Ant Design, nhưng tông màu, font và bo góc khớp vỏ mới.
- **Không đổi:** logic nghiệp vụ, API, route, quyền (`menu.constant.ts`, `role.constant.ts`), cách lưu token đăng nhập.
- **Giao diện và nội dung:** tuân `readme.md` của design system.
  - Copy toàn tiếng Việt có dấu; nút là động từ; không emoji.
  - Tiền viết `1.250.000 đ`; ngày `DD/MM/YYYY`; giờ 24h.
  - Màu cyan chỉ dành cho trợ lý AI.
- **Không** tải nội dung design system lên Claude Design và không sửa project gốc.

## 3. Thư viện component `frontend/src/shared/design-system/`

### 3.1 Cấu trúc
```
design-system/
  tokens/            fonts.css colors.css typography.css spacing.css effects.css theme-dark.css base.css
  styles.css         @import các token rồi CSS của từng nhóm component (đúng thứ tự styles.css gốc)
  core/ forms/ navigation/ data/ feedback/   <Name>.tsx + <group>.css (chép từ export)
  extra/             component tự bổ sung (§4)
  assets/            smallbiz-mark.png, smallbiz-lockup.png, login-bg.jpg
  index.ts           export công khai
```
- **Nguồn chép:** `tokens/*.css`, `components/<group>/*.css`, `.jsx`, `.d.ts`, `assets/` (chỉ 3 ảnh trên).
- **Không chép:** `_ds_bundle.js`, `_ds_manifest.json`, `uploads/`, `ui_kits/` (chỉ dùng làm mẫu đối chiếu), `guidelines/`.
- **Font tự host** bằng `@fontsource/be-vietnam-pro` (400/500/600/700) và `@fontsource/jetbrains-mono` (400/500), thay cho `@import` Google Fonts trong `tokens/fonts.css`.

### 3.2 Chuyển component sang TypeScript
- Mỗi `<Name>.jsx` thành `<Name>.tsx`. Props lấy đúng từ `.d.ts`; giữ nguyên class `sb-*` và cấu trúc DOM, để CSS gốc áp dụng không cần sửa.
- **Phạm vi đợt 1:** nhóm `core`, `forms`, `navigation`, `data`, `feedback` (~45 component). Nhóm `ai` để sang đợt 6.
- **`Icon`:**
  - giữ API theo tên (`<Icon name="shopping-cart" size={16} />`);
  - vẽ bằng `@ant-design/icons` (gói riêng, không phải `antd`, vẫn giữ sau đợt 7), qua một bảng ánh xạ từ tên kebab sang component `*Outlined`;
  - `IconName` gồm 99 tên của design system cộng 17 tên đang dùng trong app mà design system thiếu: `caret-down`, `caret-up`, `clear`, `disconnect`, `field-time`, `folder`, `mail`, `money-collect`, `phone`, `profile`, `rollback`, `safety-certificate`, `save`, `tag`, `thunderbolt`, `unlock`, `user-add`.
- **`DataTable`:** thêm prop `summary?: React.ReactNode` (dòng tổng ở `<tfoot>`, thay `Table.Summary`). Các prop khác giữ nguyên `.d.ts`.

### 3.3 Nối token vào Tailwind 4
Trong `frontend/src/app/styles/index.css`:
- `@import 'tailwindcss'`;
- `@import` `design-system/styles.css`;
- một khối `@theme` ánh xạ token sang tên Tailwind.
  - **Màu:** `--color-text-strong|body|secondary|muted|disabled|link`, `--color-surface-app|card|subtle|sunken|hover|selected`, `--color-border-default|strong`, cùng thang `blue`, `slate`, `cyan`, `green`, `amber`, `red`, `orange` trỏ về biến của design system.
  - **Bo góc:** `--radius-tag(4) control(6) menu(8) card(12) dialog(16)`.
  - **Font:** `--font-sans` (Be Vietnam Pro), `--font-mono` (JetBrains Mono).

Mọi tên trong `@theme` phải trỏ tới biến có thật trong `tokens/*.css`; có test kiểm (§7). Từ đợt 2, `Typography`, `Flex`, `Space`, `Row`, `Col` được thay bằng thẻ HTML với các class này.

## 4. Component tự bổ sung (`design-system/extra/`)
Tất cả style bằng token và class `sb-*` mới đặt trong `extra/extra.css`, theo đúng quy tắc của design system: bo 6 cho control, vòng focus `--focus-ring`, trạng thái disabled dùng `slate-100` và `slate-400`.

| Component | Thay cho | Cách làm |
|---|---|---|
| `DatePicker`, `DateRangePicker` | `DatePicker`, `DatePicker.RangePicker` (17 chỗ) | `react-day-picker` (locale `vi`) trong `Popover`. Ô nhập hiển thị và nhận gõ `DD/MM/YYYY`. Giá trị là `dayjs` (giống chỗ đang dùng), có `null`. Có `minDate`/`maxDate` |
| `Popover`, `DropdownMenu` | `Popover`, `Dropdown` | `@floating-ui/react`: định vị, đóng khi bấm ra ngoài hoặc nhấn Esc, điều hướng bằng phím mũi tên trong menu |
| `Combobox` | `AutoComplete`, `Select` có tìm kiếm | `@floating-ui/react`; lọc phía client hoặc gọi `onSearch` phía server; có trạng thái loading và rỗng |
| `NumberInput`, `MoneyInput` | `InputNumber` (15 chỗ) | Ô `text` có `inputMode="decimal"`. `MoneyInput` nhóm hàng nghìn bằng dấu chấm, hậu tố `đ`, giá trị số nguyên. Hàm thuần `parseVnNumber` và `formatVnNumber` |
| `FileUpload` | `Upload`, `Upload.Dragger` | `<input type="file">` cùng vùng kéo thả; có `accept`, `maxSizeMb`, danh sách file, lỗi từng file. Không tự upload, trả `File[]` cho trang |
| `Progress` | `Progress` | Thanh ngang, `value` 0–100, tone theo design system |
| `PasswordInput`, `SearchInput` | `Input.Password`, `Input.Search` | Bọc `Input` của design system; nút hiện/ẩn mật khẩu; icon tìm và nút xóa |
| `Divider`, `Text`, `Heading` | `Divider`, `Typography.*` | `Text` có `tone` (strong/body/secondary/muted), `size`, `mono`; `Heading` có `level` 1–4 theo thang chữ của design system |
| `ConfirmProvider` + `useConfirm()` | `Modal.confirm`, `Popconfirm` | Trả `Promise<boolean>`; render bằng `Dialog` (`tone="danger"` cho lệnh xóa) |
| `ToastProvider` + `useToast()` | `message`, `notification`, `App.useApp()` | `toast.success/warning/danger/info(title, description?)`; render bằng `ToastStack`/`Toast`; tự đóng sau 4 s (lỗi: 6 s) |

`react-hook-form` (đã có trong dự án) cùng `Field` thay `Form`/`Form.Item` ở các đợt sau. Đợt 1 chỉ cần trang Đăng nhập và modal đổi mật khẩu dùng cách này để làm mẫu.

## 5. Vỏ app và trang Đăng nhập

### 5.1 Layout
- `app/layout/main` dùng: `Sidebar` (248 px, thu gọn còn 72 px, lưu trạng thái trên trình duyệt) → `TopBar` (56 px) → vùng nội dung (`--surface-app`, padding 24, tối đa 1440).
- **Sidebar:**
  - mục lấy từ `MENU_ITEMS` (`shared/constants/menu.constant.ts`), lọc theo role người đăng nhập đúng như logic hiện có;
  - nhóm mục theo thứ tự trong `readme.md` / `ui_kits/web-app/shell.jsx`;
  - icon theo bảng "Navigation mapping" của `readme.md`;
  - `activeKey` lấy theo route hiện tại.
  - Menu ngang ở header hiện tại bị bỏ: mọi mục chuyển xuống Sidebar, và `management-menu.constant.ts` bị gỡ nếu không còn nơi nào dùng.
- **TopBar:**
  - `Breadcrumbs` sinh từ route;
  - menu tài khoản (`DropdownMenu`) gồm Đổi mật khẩu (giữ modal hiện có, chuyển sang `Dialog`, `Field`, `react-hook-form`), Giao diện sáng/tối, Đăng xuất;
  - hiện tên người dùng và nhãn role (`ROLE_LABELS`).
- **Theme tối:** gắn `data-theme="dark"` lên `<html>`, lưu lựa chọn trong `localStorage` (bọc `try/catch`), mặc định là sáng.
- `PageHeader` có sẵn để các đợt sau dùng. Đợt 1 dùng nó ở Trang chủ và trang 403/404 nếu cần cho vỏ app.

### 5.2 Trang Đăng nhập
- Bố cục theo `ui_kits/web-app/screens.jsx` (màn Login):
  - ảnh nền `login-bg.jpg` dưới lớp phủ slate 55%;
  - thẻ đăng nhập có lockup logo;
  - `Field`/`Input`/`PasswordInput`/`Button`.
- Giữ nguyên logic: gọi API đăng nhập, thông báo lỗi, chuyển hướng.

### 5.3 Ant Design tạm sống chung
- `ConfigProvider` giữ `locale=viVN` và thêm `theme.token`:
  - `colorPrimary` `#2456E0`; `fontFamily` là Be Vietnam Pro; `borderRadius` 6;
  - `colorBgLayout` `#F4F6FA`; `colorText` `#1E293B`;
  - `algorithm` đổi theo theme sáng/tối.
- Mục đích: trang chưa chuyển không lệch tông với vỏ mới. Toàn bộ khối này bị gỡ ở đợt 7.
- `ToastProvider` và `ConfirmProvider` bọc app; `AntdApp` giữ lại cho đến đợt 7.

## 6. Dependency mới (`frontend/package.json`)
- **Runtime:** `react-day-picker`, `@floating-ui/react`, `@fontsource/be-vietnam-pro`, `@fontsource/jetbrains-mono`.
- **Dev:** `vitest`, `@testing-library/react`, `@testing-library/user-event`, `jsdom`.
- Dùng phiên bản ổn định mới nhất tương thích React 18 tại thời điểm cài. `package-lock.json` cập nhật bằng `npm install`.

## 7. Kiểm thử
**Vitest và Testing Library** (`frontend/src/**/*.test.tsx`):
- `parseVnNumber`/`formatVnNumber` và `MoneyInput`: "1.250.000" thành `1250000`; số âm dùng dấu trừ thật `−`; ô rỗng thành `null`.
- `DatePicker`: gõ `05/11/2026` ra đúng ngày; ngày sai báo lỗi; hiển thị `DD/MM/YYYY`; `minDate` chặn ngày nhỏ hơn.
- `DateRangePicker`: chọn hai ngày; ngày đầu lớn hơn ngày cuối thì tự đảo.
- `useConfirm`: resolve `true` khi bấm xác nhận, `false` khi Hủy hoặc nhấn Esc.
- `useToast`: hiện toast, tự đóng sau thời gian quy định.
- `Combobox`, `DropdownMenu`: điều hướng bằng phím, nhấn Esc thì đóng.
- `Icon`: mọi tên trong `IconName` đều render được, gồm cả 17 tên bổ sung.
- Lọc Sidebar theo role: cùng kết quả như logic menu hiện tại cho cả 6 role.
- `DataTable`: render dòng tổng (`summary`).
- Token: mọi biến được `@theme` tham chiếu đều có trong `tokens/*.css`.

**Bắt buộc pass:** `npm run lint`, `tsc -b`, `npm run build`, `npx vitest run`.

**Đối chiếu giao diện:**
- Chạy `vite` dev, chụp màn hình vỏ app (Trang chủ), trang Đăng nhập và một trang cũ (ví dụ Sản phẩm), mỗi trang ở theme sáng và tối.
- Đặt cạnh `ui_kits/web-app` để người dùng duyệt.
- Khi chụp cần backend platform chạy, hoặc mock tối thiểu để vào được sau đăng nhập; nếu không có backend thì ghi rõ trang nào chưa chụp được.

## 8. Ngoài phạm vi đợt 1
- Chuyển các trang nghiệp vụ (đợt 2–5), trợ lý AI (đợt 6), gỡ `antd` (đợt 7).
- Thiết kế lại luồng nghiệp vụ hoặc thêm tính năng mới.
- Responsive dưới 1280 px (design system là desktop-first).

## 9. Rủi ro
| Rủi ro | Cách giảm |
|---|---|
| CSS `base.css` của design system xung đột preflight của Tailwind hoặc CSS reset của Ant Design | Thứ tự import: Tailwind → design system. Chụp đối chiếu trang cũ ở §7 để phát hiện lệch |
| Port 45 component có thể lệch hành vi so với bản `.jsx` | Giữ nguyên DOM và class; chỉ thêm kiểu. Test các component tương tác |
| `react-day-picker`/`@floating-ui` khác phiên bản giữa các tài liệu | Chốt phiên bản khi cài, ghi vào kế hoạch |
| Thời gian: chuyển 137 file ở các đợt sau | Đợt 1 làm đủ component để các đợt sau chỉ còn việc thay, không phải thiết kế thêm |
