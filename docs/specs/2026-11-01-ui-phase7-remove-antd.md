# Đợt 7: gỡ Ant Design khỏi frontend

**Ngày:** 01/11/2026 · **Nhánh:** `feature/ui-ux` · **Duyệt:** người dùng duyệt trước (tối 01/11/2026).

## 1. Điều kiện bắt đầu
- Đợt 2–6 đã xong.
- `src/app/pages/no-antd.test.ts` gồm mọi thư mục trang.

## 2. Việc cần làm
1. **Thành phần dùng chung còn dùng Ant Design:**
   - `shared/components/loading` (`Spin`) → `Spinner` của design system trên lớp phủ dùng token.
   - `shared/components/check-box` → `Checkbox` của design system. Đổi nơi dùng, rồi xóa thư mục nếu không còn ai dùng.
   - `shared/components/modal/pin-modal`: không còn nơi nào import thì xóa.
   - `shared/components/form-field`: đổi các nơi còn dùng sang `Field`, rồi xóa.
   - Layout `footer`: không còn dùng thì xóa.
2. **`app/Root.tsx`:** bỏ `ConfigProvider`, `AntdApp`, `StyleProvider`, `viVN`, `theme`. Giữ `ToastProvider`, `ConfirmProvider`, `LoadingProvider`, `AuthProvider`.
3. **`index.html`:** thứ tự layer bỏ `antd` (`@layer theme, base, components, utilities;`).
4. **`app/styles/index.css`:** bỏ khối z-index tạm cho Ant Design (`--z-overlay: 1100`…), trả về token gốc. Giữ `--layout-dialog-xl`.
5. **`vite.config.ts`:** `manualChunks` bỏ nhánh `antd`/`rc-*`/`@ant-design`; `dayjs` chuyển sang chunk `vendor`.
6. **`package.json`:**
   - Gỡ `antd` và `@ant-design/cssinjs`.
   - **Ruling:** giữ `@ant-design/icons-svg` vì `Icon` lấy dữ liệu glyph từ đó.
   - Gỡ `@ant-design/icons` nếu không còn import nào. `useNotificationHook` không còn dùng `App` của Ant Design.
7. **Bật lại giao diện tối:**
   - **Ruling:** chỉ bật lại `DARK_MODE_ENABLED = true` nếu ảnh chụp theme tối của mọi trang đọc được. Nếu còn trang lệch thì để `false` và ghi danh sách vào NOTES.
8. **Test toàn cục:** thay `no-antd.test.ts` bằng test quét toàn bộ `src/`, không file nào import `antd` hay `@ant-design/icons`.

## 3. Kiểm thử
- `npm ci` sạch.
- `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build` đều xanh.
- So kích thước bundle trước và sau, ghi vào NOTES.
- Chụp lại ảnh mọi trang ở theme sáng (và theme tối nếu bật lại).

## 4. Commit
`Gỡ Ant Design khỏi giao diện platform`
