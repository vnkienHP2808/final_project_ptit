# Đợt 2: nhóm Bán hàng (Sản phẩm, Hóa đơn, Khách hàng) — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Ba trang `/products`, `/invoices`, `/customers` cùng mọi modal con chỉ dùng `@/shared/design-system`.
- Nghiệp vụ và luồng giữ nguyên.

**Architecture:**
- Hook (`hooks/use-*.ts`), service, kiểu dữ liệu và `*.util.ts` giữ nguyên. Chỉ viết lại phần hiển thị trong `components/*` và `index.tsx` của từng trang, theo bảng chuyển đổi ở spec §4.
- `modal.confirm` trong các hook `use-*-actions` chuyển sang `useConfirm()`.
- Thư viện bổ sung trước:
  - `Dialog` cỡ `xl`;
  - `Pagination` có chọn số dòng;
  - `ImagePreview`, `ImageUploadGrid`;
  - ba lỗi nhỏ còn lại từ review Đợt 1.

**Tech Stack:** như Đợt 1: React 18, TypeScript strict, Tailwind 4, react-hook-form, Vitest + Testing Library, `@/shared/design-system`.

**Spec:** `docs/specs/2026-11-01-ui-phase2-sales-pages.md`. Spec gốc: `docs/specs/2026-11-01-ui-design-system-foundation.md`.

## Global Constraints
- **Thư mục và nhánh:** worktree `C:\Đồ_án\final_project_ptit-uiux`, nhánh `feature/ui-ux`. Lệnh FE chạy trong `frontend/`. Chỉ sửa `frontend/` và `docs/`.
- **Commit theo trang** (luật của người dùng):
  - `Hoàn thiện Trang Sản phẩm` gồm Task 1–3; `Hoàn thiện Trang Hóa đơn` gồm Task 4–5; `Hoàn thiện Trang Khách hàng` gồm Task 6.
  - Tác giả `tnaw <tuannam5604@gmail.com>`, không có dòng ghi công AI, stage theo đường dẫn. Không push; người dùng xem commit rồi tự push.
- **Không đổi:**
  - hook, service, type, quyền, câu chữ thông báo và nhãn hiện có;
  - các tham số URL (`?tab=`) và kích thước trang mặc định.
- **Phạm vi import:** trong `src/app/pages/{products,invoices,customers}/**` không còn `from 'antd'`, `antd/…` hay `@ant-design/icons`. Có test kiểm.
- **Nội dung hiển thị:** tiếng Việt có dấu, không emoji, không dấu chấm than. Tiền dùng `Money` hoặc `formatMoney`; ngày dùng `DateText`; mã (hóa đơn, SKU, barcode) dùng class `sb-mono`.
- **Phong cách code:** giống Đợt 1 (Prettier của repo, comment tiếng Việt ngắn nói lý do).
- **Mỗi task phải xanh:** `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build`.

## Review Focus
1. **Form sản phẩm khi sửa:** biến thể cũ không có barcode (`originalBarcode` null) không bị bắt nhập, và payload giữ `barcode: undefined`. Ảnh xóa/khôi phục/ảnh chính gửi đúng. Test ở Task 3.
2. **POS:**
   - quét cùng barcode hai lần thì cộng số lượng, không thêm dòng mới;
   - số lượng gõ sai hoặc bằng 0 không làm tổng tiền thành NaN;
   - bấm "Thu tiền mặt" hai lần chỉ gửi một lần.
   Test ở Task 5.
3. **Quyền chỉ đọc:** ở cả ba trang, người không có quyền ghi không thấy nút thêm/sửa/xóa. Test ở Task 2, 4, 6.
4. **Bộ lọc hóa đơn:** bấm "Xóa lọc" thì xóa cả chữ gõ sai trong ô ngày (lỗi nhỏ #7 của Đợt 1). Test ở Task 1 và Task 4.
5. **Xem ảnh lớn trong hộp thoại chi tiết:** bấm Esc chỉ đóng lớp xem ảnh, hộp thoại chi tiết vẫn mở. Test ở Task 1.

---

### Task 1: Bổ sung thư viện và sửa 3 lỗi nhỏ của Đợt 1
**Files:**
- `design-system/feedback/Dialog.tsx` + `feedback.css`: thêm cỡ `xl`.
- `design-system/navigation/Pagination.tsx`: thêm chọn số dòng.
- `design-system/extra/ImagePreview.tsx` và `extra/ImageUploadGrid.tsx` (mới), CSS trong `extra.css`.
- `extra/NumberInput.tsx`, `DatePicker.tsx`, `DateRangePicker.tsx`, `vn-format.ts`: sửa lỗi nhỏ.
- `shared/hook/useThemeMode.ts`: sửa lỗi nhỏ.
- Test mới: `design-system/extra/media.test.tsx`, `src/app/pages/no-antd.test.ts`; bổ sung test vào các file test có sẵn.

**Interfaces (Produces):**
- **`Dialog`:** `size?: 'sm' | 'md' | 'lg' | 'xl'`.
  - CSS `.sb-dialog--xl { max-width: var(--layout-dialog-xl) }`; token `--layout-dialog-xl: 1120px` khai báo trong `app/styles/index.css`, không sửa file token gốc.
  - `.sb-dialog { max-width: min(<cỡ>, calc(100vw - 48px)) }`.
  - Thân hộp cuộn được (`.sb-dialog__body { overflow: auto; min-height: 0 }`).
- **`Pagination`:** thêm `pageSizeOptions?: number[]`, `onPageSizeChange?: (size: number) => void`.
  - Có `onPageSizeChange` thì hiện `Select` cỡ `sm` với nhãn "/ trang" (aria-label "Số dòng mỗi trang"). Đổi số dòng thì gọi `onPageSizeChange(size)`.
  - Không có thì giao diện như cũ.
- **`ImagePreview`:** `{ images: { src: string; alt?: string }[]; size?: number; className?: string }`.
  - Hiện ảnh đầu tiên dạng `Thumb` bấm được (`role='button'`, `aria-label='Xem ảnh lớn'`). Không có ảnh thì hiện `Thumb` với icon `picture`.
  - Bấm vào thì mở lớp `.sb-lightbox` qua portal, có `useLayer`: Esc đóng (chỉ khi là lớp trên cùng), bấm nền đóng, ← → chuyển ảnh, kèm số đếm "1/3".
  - Ảnh lỗi (`onError`) thì hiện `Thumb` thay thế.
- **`ImageUploadGrid`:**
  ```
  {
    existing: { id: number; url: string; name: string; sizeText?: string }[];
    deletedIds: number[];
    primaryId?: number;
    onTogglePrimary(id: number);
    onToggleDelete(id: number);
    newFiles: File[];
    onNewFilesChange(files: File[]);
    maxSizeMb?: number;
    disabled?: boolean
  }
  ```
  - Mỗi ảnh có sẵn: ảnh nhỏ, nút "Đặt làm ảnh chính" (`aria-pressed` khi đang là ảnh chính), nút "Xóa ảnh"/"Khôi phục ảnh". Ảnh đã đánh dấu xóa thì mờ đi.
  - Ảnh mới: xem trước bằng `URL.createObjectURL` (thu hồi khi gỡ hoặc unmount) và nút "Bỏ ảnh <tên>".
  - Thêm ảnh qua `FileUpload` (`accept='image/*'`, `multiple`).
- **`NumberInput` / `DatePicker` / `DateRangePicker`:**
  - Khi `value` từ ngoài là `null` (hoặc `[null, null]`) và giá trị cuối cùng đã emit cũng là `null` nhưng ô đang có chữ, thì xóa chữ và bỏ trạng thái lỗi.
  - Cách làm: so sánh với một khóa reset. Nhận thêm prop không bắt buộc `resetKey?: unknown`; đổi `resetKey` thì đồng bộ lại hiển thị từ `value`. Bộ lọc tăng `resetKey` khi bấm "Xóa lọc".
- **`parseVnNumber(text, { decimals })`:** khi `decimals > 0` và chuỗi có dấu chấm thì trả `null`. `NumberInput` khi đó hiện gợi ý qua thuộc tính `title`, đồng thời gọi `onInvalidHint?.('Dùng dấu phẩy cho phần thập phân')`.
  - **Ruling:** chỉ gắn `aria-invalid` và `title`. Thông báo hiển thị do `Field` của nơi dùng quyết định.
- **`useThemeMode`:** trạng thái giữ trong module (`let current`), khởi tạo một lần. Trình duyệt chặn localStorage thì vẫn đổi được trong phiên. Export `__resetThemeModeForTests()` để test khởi tạo lại.

- [ ] **Step 1: Viết test đỏ.**
  - `Dialog size='xl'` có class `sb-dialog--xl`.
  - `Pagination`: đổi `Select` số dòng gọi `onPageSizeChange(50)`; không truyền thì không có Select.
  - `ImagePreview`:
    - bấm ảnh mở lớp xem; ArrowRight hiện ảnh 2 và chữ "2/2"; Esc đóng;
    - đặt trong `Dialog`: Esc lần 1 đóng lớp xem, hộp thoại vẫn còn; Esc lần 2 mới đóng hộp thoại.
  - `ImageUploadGrid`:
    - bấm "Xóa ảnh" gọi `onToggleDelete(id)`;
    - ảnh trong `deletedIds` hiện nút "Khôi phục ảnh";
    - "Đặt làm ảnh chính" gọi `onTogglePrimary`;
    - upload hai file gọi `onNewFilesChange` với hai file; "Bỏ ảnh a.png" bỏ file đó;
    - `URL.revokeObjectURL` được gọi khi unmount (mock `URL.createObjectURL` / `revokeObjectURL`).
  - Lỗi reset:
    - `NumberInput` gõ "abc", blur, rồi đổi `resetKey` → ô trống, không còn `aria-invalid`;
    - tương tự với `DatePicker` ("31/02/2026") và `DateRangePicker`.
  - `parseVnNumber('8.5', { decimals: 1 })` → null; `parseVnNumber('1.500', { decimals: 2 })` → null; `parseVnNumber('1.500')` → 1500.
  - `useThemeMode({ enabled: true })`: khi `localStorage.getItem`/`setItem` ném lỗi, `toggle()` vẫn đổi `mode` sang `dark`.
  - `no-antd.test.ts`: với danh sách thư mục `DONE_PAGES` (ban đầu `[]`, mỗi task thêm thư mục của mình), không file `.ts`/`.tsx` nào chứa `from 'antd`, `from "antd` hay `@ant-design/icons`.

  Chạy `npx vitest run` → các test mới đỏ.
- [ ] **Step 2: Viết code** theo Interfaces.
- [ ] **Step 3: Kiểm tra** — vitest, tsc, lint, build đều xanh.

### Task 2: Sản phẩm — danh sách, tab Nhóm hàng, hook thao tác
**Files:**
- `pages/products/index.tsx`
- `components/{product-header,product-toolbar,product-table,category-tab,category-form-modal}/index.tsx`
- `hooks/use-product-actions.tsx`, `hooks/use-category-actions.tsx` (`modal.confirm` → `useConfirm`)
- Test: `pages/products/products.test.tsx`

Đọc từng file trước khi sửa; giữ props interface của component (trang cha không đổi cách gọi), trừ khi spec yêu cầu.

- [ ] **Step 1: Test đỏ** (mock `use-product-list`, `use-product-categories`, `use-category-list` bằng `vi.mock`, trả dữ liệu mẫu; mock `useAuthenHook` theo role):
  - Người có `PRODUCT_WRITE_ROLES`:
    - bảng hiện tên, nhóm, tồn kho; có nút "Thêm sản phẩm", "Sửa sản phẩm", "Xóa sản phẩm";
    - bấm "Xóa sản phẩm" mở hộp xác nhận; "Hủy" thì không gọi service xóa, "Xóa" thì gọi (mock `product.service`).
  - Người chỉ đọc: thấy Alert "Bạn đang xem ở chế độ chỉ đọc", không có nút sửa/xóa/thêm.
  - Phân trang: bấm "Trang sau" gọi `handlePageChange(2, pageSize)` theo đúng chữ ký hook (đọc hook để biết số trang tính từ 0 hay 1); đổi số dòng gọi `handlePageChange(1, 50)`.
  - Tab "Nhóm hàng" cập nhật `?tab=categories`.
  - Thêm `'products'` vào `DONE_PAGES`. Test này đỏ cho tới khi Task 3 xong. **Ruling:** thêm ở Task 3, không thêm ở Task 2.
- [ ] **Step 2: Chuyển giao diện** theo spec §4 và §5.1: `PageHeader`, `Tabs`, `Card flush`, `FilterBar`, `DataTable`, `Pagination`, `Alert`, `StateView`.
- [ ] **Step 3:** xanh.

### Task 3: Sản phẩm — chi tiết, form, tra cứu POS
**Files:** `components/{product-detail-modal,product-form-modal,product-pos-lookup-modal}/index.tsx`. Test: `pages/products/product-form.test.tsx`.

- [ ] **Step 1: Test đỏ** (render trực tiếp `ProductFormModal` với `categories` mẫu; mock `product.service` nếu form gọi trực tiếp):
  - **Tạo mới:**
    - biến thể thiếu barcode thì không gửi và hiện câu lỗi hiện có (đọc từ code);
    - hai biến thể trùng barcode cũng vậy;
    - đủ dữ liệu thì `onSubmit` nhận payload có tên, nhóm, biến thể với giá dạng số.
  - **Sửa** (product mẫu có biến thể cũ `barcode: null`):
    - không bắt nhập barcode cho biến thể đó; payload biến thể đó có `barcode: undefined`;
    - đánh dấu xóa ảnh 1, đặt ảnh 2 làm ảnh chính → payload hoặc tham số gửi đi có `deletedImageIds=[1]`, `primaryImageId=2` (theo đúng tên field trong code).
  - **Chi tiết:** hiện tên, biến thể (SKU dạng `sb-mono`), giá dạng `Money`; bấm ảnh mở lớp xem lớn.
  - **Tra cứu POS:** nhập barcode rồi Enter gọi service tra cứu; kết quả hiện tên và giá.
  - Thêm `'products'` vào `DONE_PAGES`.
- [ ] **Step 2: Chuyển giao diện** (`Dialog xl` / `sm`, `ImageUploadGrid`, `ImagePreview`, `MoneyInput` / `NumberInput`, `Combobox` nhóm hàng). Logic trạng thái và handler giữ nguyên.
- [ ] **Step 3:** xanh.
- [ ] **Step 4:** chụp nhanh trang Sản phẩm bằng API giả (xem Task 7), sửa lệch hiển thị nếu có.
- [ ] **Step 5: Commit** `Hoàn thiện Trang Sản phẩm` (gồm cả Task 1), không push.

### Task 4: Hóa đơn — danh sách, bộ lọc, chi tiết, hook thao tác
**Files:** `pages/invoices/index.tsx`, `components/{invoice-header,invoice-toolbar,invoice-table,invoice-detail-modal}/index.tsx`, `hooks/use-invoice-actions.tsx`. Test: `pages/invoices/invoices.test.tsx`.

- [ ] **Step 1: Test đỏ:**
  - bảng hiện số hóa đơn (`sb-mono`), trạng thái bằng `StatusBadge` ("Hoàn tất", "Đã hủy"…), tổng tiền dạng `Money`;
  - bộ lọc:
    - đổi phương thức gọi handler của hook;
    - gõ "31/02/2026" vào ô ngày, blur, bấm "Xóa lọc" → ô ngày trống, không còn lỗi, handler reset được gọi;
  - hủy hóa đơn qua `useConfirm` (`tone='danger'`);
  - chi tiết hóa đơn: bảng dòng hàng có hàng tổng (`tfoot`) bằng đúng tổng hóa đơn;
  - người không có quyền tạo hóa đơn không thấy nút mở POS.
- [ ] **Step 2: Chuyển giao diện. Step 3:** xanh.

### Task 5: Hóa đơn — POS và QR chuyển khoản
**Files:** `components/{invoice-pos-modal,invoice-transfer-modal}/index.tsx`. Test: `pages/invoices/invoice-pos.test.tsx`.

- [ ] **Step 1: Test đỏ** (mock service tra barcode, kho và tạo hóa đơn):
  - mở POS thì focus ở ô barcode;
  - quét "893…" + Enter thêm một dòng; quét lại thì số lượng 2, vẫn một dòng; focus quay về ô barcode;
  - sửa số lượng thành "abc" hoặc 0 → tổng không phải NaN, xử lý theo đúng logic hiện có (đọc code);
  - nút chính bị khóa khi giỏ trống;
  - chọn "Chuyển khoản" thì nút đổi thành "Tạo QR chuyển khoản";
  - bấm "Thu tiền mặt" hai lần nhanh → `createCash` được gọi một lần;
  - QR: nút sao chép gọi `navigator.clipboard.writeText` (mock) và hiện toast "Đã sao chép nội dung QR".
  - Thêm `'invoices'` vào `DONE_PAGES`.
- [ ] **Step 2: Chuyển giao diện. Step 3:** xanh. **Step 4:** chụp nhanh. **Step 5: Commit** `Hoàn thiện Trang Hóa đơn`.

### Task 6: Khách hàng
**Files:** `pages/customers/index.tsx`, mọi `components/*/index.tsx`, `hooks/use-customer-actions.tsx`. Test: `pages/customers/customers.test.tsx`.

- [ ] **Step 1: Test đỏ:**
  - bảng và quyền (chỉ đọc thì không có nút ghi);
  - form: giữ luật kiểm tra hiện có (đọc code: tên bắt buộc, định dạng điện thoại…); sửa thì điền sẵn dữ liệu;
  - xóa qua `useConfirm`;
  - lịch sử mua: hiện danh sách hóa đơn, phân trang; bấm một hóa đơn mở chi tiết, Esc chỉ đóng hộp chi tiết;
  - tra cứu POS: nhập điện thoại rồi Enter gọi service.
  - Thêm `'customers'` vào `DONE_PAGES`.
- [ ] **Step 2: Chuyển giao diện. Step 3:** xanh. **Step 4:** chụp nhanh. **Step 5: Commit** `Hoàn thiện Trang Khách hàng`.

### Task 7: Đối chiếu ảnh với API giả
- Script Playwright trong scratchpad (dựa trên `ui-shots/shoot.mjs` của Đợt 1):
  - chặn `**/api/**` và trả fixture JSON đúng hình dạng response mà service đọc (đọc `*.service.ts` để lấy đường dẫn và hình dạng);
  - chụp ở 1440 px: danh sách sản phẩm, tab nhóm hàng, chi tiết sản phẩm, form sản phẩm, danh sách hóa đơn có bộ lọc, POS có 3 dòng, QR, chi tiết hóa đơn, danh sách khách hàng, form khách hàng, lịch sử khách hàng.
- Ghi `docs/verification/ui-phase2-20261101/NOTES.md`: điểm khớp, điểm lệch, những gì chưa kiểm được vì không có backend thật.
- Ảnh và NOTES đi kèm commit của trang tương ứng (Task 3, 5, 6) hoặc một commit tài liệu cuối nếu người dùng muốn.
