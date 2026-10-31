# Nâng cấp FE platform theo design system — Đợt 1: Nền tảng — Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:**
- Đưa token, font và component của design system SmallBiz vào `frontend/`.
- Bổ sung các component còn thiếu bằng `react-day-picker` và `@floating-ui/react`.
- Dựng lại vỏ app (Sidebar, TopBar) và trang Đăng nhập theo design system.
- Các trang Ant Design cũ vẫn chạy, cùng tông màu với vỏ mới.

**Architecture:**
- Thư viện nằm ở `frontend/src/shared/design-system/`. Component là bản port TSX của `.jsx` gốc: giữ nguyên DOM và class `sb-*`, kiểu lấy từ `.d.ts`.
- `extra/` chứa component tự bổ sung. `providers/` chứa `ToastProvider` và `ConfirmProvider`.
- Token đi vào Tailwind 4 qua `@theme`. Ant Design tạm dùng một theme khớp token và bị gỡ ở đợt 7.

**Tech Stack:** React 18.3, TypeScript 5.8 (strict), Vite 6.3, Tailwind 4, react-hook-form 7, dayjs, `@ant-design/icons` 5, `react-day-picker` ^9.14, `@floating-ui/react` ^0.27, `@fontsource/be-vietnam-pro` ^5.3, `@fontsource/jetbrains-mono` ^5.3; Vitest ^3.2, `@testing-library/react` ^16, `@testing-library/user-event` ^14, `@testing-library/jest-dom` ^6, `jsdom` ^26.

**Spec:** `docs/specs/2026-11-01-ui-design-system-foundation.md` (đọc hết trước khi làm).

**Nguồn design system:** bản export gốc nằm ở `C:\Users\Admin\AppData\Local\Temp\claude\C------n-Tailieu\334b7c5d-8a96-4ab4-be7a-d2127928bda7\scratchpad\ds_import\`. Task 1 chép bản tham chiếu vào repo ở `docs/design-system-export/`; từ Task 2 trở đi chỉ đọc từ đường dẫn trong repo đó.

## Global Constraints
- **Thư mục làm việc:** `C:\Đồ_án\final_project_ptit-uiux` (worktree, nhánh `feature/ui-ux`). Mọi lệnh FE chạy trong `frontend/`.
- **Git:**
  - Không tạo nhánh. Không commit theo task.
  - Chỉ commit khi một trang đã hoàn thiện, thông điệp dạng `Hoàn thiện Trang <tên trang>`. Commit không có dòng ghi công AI; tác giả `tnaw <tuannam5604@gmail.com>`.
  - Khoảng 2 tiếng push một lần, mỗi lần một commit. Đưa người dùng xem và sửa commit trước khi push.
  - Commit đầu tiên gộp cả nền tảng (Task 1–8), khung app (Task 9) và trang Đăng nhập (Task 10): `Hoàn thiện Trang Đăng nhập và khung giao diện`.
  - Mỗi task kết thúc bằng danh sách file đã sửa.
- **Phạm vi file:** chỉ sửa `frontend/` và `docs/`. Không đụng `backend/`, `AI_service/`, `db/`.
- **Không đổi:** logic nghiệp vụ, API, route, quyền (`menu.constant.ts`, `role.constant.ts`), cách lưu phiên đăng nhập.
- **Nội dung hiển thị:** tiếng Việt có dấu; nút là động từ; không emoji; không dấu chấm than. Tiền viết `1.250.000 đ`, số âm dùng dấu trừ thật `−`; ngày `DD/MM/YYYY`; giờ 24h. Cyan chỉ dành cho AI.
- **Port component:** giữ nguyên class `sb-*`, cấu trúc DOM và giá trị mặc định của `.jsx` gốc. Props đúng như `.d.ts`; chỉ thêm, không bớt. Không dùng `any` khi có kiểu cụ thể.
- **Phong cách code:** giống code FE xung quanh (dấu nháy đơn, không dấu chấm phẩy, Prettier của repo); comment tiếng Việt ngắn giải thích lý do.
- **Sau mỗi task, chạy trong `frontend/`:**
  - `npx tsc -b`, `npm run lint`, `npx vitest run`: sạch hoặc xanh;
  - `npm run build`: thành công (từ Task 1).

## Review Focus
1. **Theme tối.** Mọi màu trong component mới phải dùng biến alias (`--surface-*`, `--text-*`, `--border-*`), không dùng mã hex cố định, để `data-theme="dark"` đổi được màu. Test ở Task 1 (kiểm biến) và Task 9 (bật tắt theme).
2. **Ô tiền và ô ngày khi người dùng gõ dở hoặc gõ sai** (`1.2`, `abc`, `31/02/2026`, xóa trắng). Ô không được ném lỗi; giá trị trả về là `null` hoặc báo lỗi rõ. Test ở Task 6.
3. **Người dùng có nhiều role.** Sidebar phải hợp các mục của mọi role, giống logic hiện tại (`roles.some`). Test ở Task 9.
4. **Đóng popover hoặc dialog bằng phím Esc và bằng bấm ra ngoài** khi đang có nhiều lớp chồng nhau (dropdown trong dialog). Chỉ lớp trên cùng được đóng. Test ở Task 5 và Task 8.
5. **Đăng nhập lỗi hoặc API chậm.** Trang Đăng nhập hiện lỗi cụ thể, nút có trạng thái loading, không gửi hai lần. Test ở Task 10.

---

### Task 1: Dependency, Vitest, token, font, Tailwind `@theme`, bản tham chiếu design system

**Files:**
- Create: `docs/design-system-export/` (chép từ nguồn, xem Step 1)
- Modify: `frontend/package.json`, `frontend/package-lock.json`, `frontend/vite.config.ts`, `frontend/src/app/styles/index.css`
- Create: `frontend/src/shared/design-system/tokens/*.css`, `styles.css`, `assets/`, `index.ts`
- Create: `frontend/src/test/setup.ts`, `frontend/src/shared/design-system/tokens.test.ts`

**Interfaces:**
- Produces:
  - script `"test": "vitest run"`;
  - `@/shared/design-system` (`index.ts`, ban đầu rỗng);
  - CSS `design-system/styles.css`;
  - các class Tailwind `text-text-*`, `bg-surface-*`, `border-border-*`, `rounded-control|menu|card|dialog|tag`, `font-sans`, `font-mono`.

- [ ] **Step 1: Chép bản tham chiếu vào repo.** Trong Git Bash:
```bash
SRC="/c/Users/Admin/AppData/Local/Temp/claude/C------n-Tailieu/334b7c5d-8a96-4ab4-be7a-d2127928bda7/scratchpad/ds_import"
DST="/c/Đồ_án/final_project_ptit-uiux/docs/design-system-export"
mkdir -p "$DST" && cd "$SRC" && cp -r readme.md SKILL.md styles.css tokens components guidelines ui_kits assets "$DST"/ && rm -rf "$DST/assets/reference"
```
Không chép `uploads/`, `_ds_bundle.js`, `_ds_manifest.json`, `.thumbnail`, `thumbnail.html`, `_adherence.oxlintrc.json`.

- [ ] **Step 2: Cài dependency.** Trong `frontend/`:
```bash
npm ci
npm install react-day-picker@^9.14.0 @floating-ui/react@^0.27.0 @fontsource/be-vietnam-pro@^5.3.0 @fontsource/jetbrains-mono@^5.3.0
npm install -D vitest@^3.2.4 @testing-library/react@^16.3.0 @testing-library/user-event@^14.6.0 @testing-library/jest-dom@^6.6.0 jsdom@^26.1.0
```
Thêm `"test": "vitest run"` vào `scripts`.

- [ ] **Step 3: Cấu hình Vitest.** Trong `frontend/vite.config.ts`, thêm khối `test` (giữ nguyên phần còn lại):
```ts
/// <reference types="vitest/config" />
// ... trong defineConfig({...}):
  test: {
    environment: 'jsdom',
    globals: true,
    setupFiles: ['./src/test/setup.ts'],
    css: false
  }
```
Tạo `frontend/src/test/setup.ts`:
```ts
import '@testing-library/jest-dom/vitest'
```
Thêm `"vitest/globals"` vào `compilerOptions.types` của `tsconfig.app.json` nếu `tsc -b` báo thiếu `describe`/`it`.

- [ ] **Step 4: Chép token và asset vào thư viện.**
  - Chép `docs/design-system-export/tokens/*.css` sang `frontend/src/shared/design-system/tokens/`.
  - Trong bản chép `fonts.css`, **xóa mọi dòng `@import url(...fonts.googleapis...)`** và thay bằng:
```css
@import '@fontsource/be-vietnam-pro/400.css';
@import '@fontsource/be-vietnam-pro/500.css';
@import '@fontsource/be-vietnam-pro/600.css';
@import '@fontsource/be-vietnam-pro/700.css';
@import '@fontsource/jetbrains-mono/400.css';
@import '@fontsource/jetbrains-mono/500.css';
```
    Các biến `--font-sans`, `--font-mono` trong `fonts.css` giữ nguyên.
  - Chép `assets/smallbiz-mark.png`, `assets/smallbiz-lockup.png`, `assets/images/login-bg.jpg` sang `frontend/src/shared/design-system/assets/`.
  - Tạo `frontend/src/shared/design-system/styles.css` gồm đúng 7 dòng `@import "./tokens/..."` theo thứ tự của `docs/design-system-export/styles.css`: `fonts`, `colors`, `typography`, `spacing`, `effects`, `theme-dark`, `base`. Các dòng import CSS component sẽ do Task 2–4 thêm.

- [ ] **Step 5: Viết test thất bại cho `@theme`.** Tạo `frontend/src/shared/design-system/tokens.test.ts`:
```ts
import { readFileSync, readdirSync } from 'node:fs'
import { join } from 'node:path'

const dsDir = join(__dirname)
const tokenText = readdirSync(join(dsDir, 'tokens')).map((f) => readFileSync(join(dsDir, 'tokens', f), 'utf8')).join('\n')
const defined = new Set([...tokenText.matchAll(/(--[\w-]+)\s*:/g)].map((m) => m[1]))
const indexCss = readFileSync(join(dsDir, '../../app/styles/index.css'), 'utf8')
const themeBlock = indexCss.split('@theme')[1] ?? ''

describe('Tailwind @theme ↔ design tokens', () => {
  it('has a @theme block', () => expect(themeBlock).not.toBe(''))
  it('every var() it references exists in tokens/*.css', () => {
    const used = [...themeBlock.matchAll(/var\((--[\w-]+)\)/g)].map((m) => m[1])
    expect(used.length).toBeGreaterThan(20)
    expect(used.filter((v) => !defined.has(v))).toEqual([])
  })
  it('fonts.css no longer loads Google Fonts', () => {
    expect(readFileSync(join(dsDir, 'tokens/fonts.css'), 'utf8')).not.toMatch(/fonts\.googleapis/)
  })
})
```
Run: `npx vitest run src/shared/design-system/tokens.test.ts`. Expected: FAIL, chưa có `@theme`.

- [ ] **Step 6: Viết `index.css`.** Thay `frontend/src/app/styles/index.css` bằng:
```css
@import 'tailwindcss';
@import '../../shared/design-system/styles.css';

/* Token design system dùng được như class Tailwind: text-text-muted, bg-surface-card, rounded-card… */
@theme {
  --font-sans: var(--font-sans);
  --font-mono: var(--font-mono);
  --color-text-strong: var(--text-strong);
  --color-text-body: var(--text-body);
  --color-text-secondary: var(--text-secondary);
  --color-text-muted: var(--text-muted);
  --color-text-disabled: var(--text-disabled);
  --color-text-link: var(--text-link);
  --color-surface-app: var(--surface-app);
  --color-surface-card: var(--surface-card);
  --color-surface-subtle: var(--surface-subtle);
  --color-surface-sunken: var(--surface-sunken);
  --color-surface-hover: var(--surface-hover);
  --color-surface-selected: var(--surface-selected);
}
```
  - Bổ sung vào `@theme`, đúng tên có trong `tokens/colors.css`:
    - các alias viền (`--color-border-default`, `--color-border-strong`; đọc `colors.css` để lấy tên alias viền thật);
    - các bậc `--color-blue-50` … `--color-blue-900`, `slate`, `cyan`, `green`, `amber`, `red`, `orange`, mỗi bậc trỏ về `var(--blue-50)`, …;
    - bo góc `--radius-tag/control/menu/card/dialog`, trỏ về biến bo góc trong `tokens/spacing.css` hoặc `effects.css`. Nếu không có biến thì dùng số thật `4px 6px 8px 12px 16px`.
  - **Mọi `var()` phải có trong token**; test ở Step 5 kiểm điều này.
  - Nếu `--font-sans: var(--font-sans)` tạo vòng tham chiếu trong Tailwind (font không áp), đặt thẳng chuỗi font của `fonts.css` vào `@theme`.

- [ ] **Step 7: Chạy test và build.** `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build`. Expected: xanh. Liệt kê file. Không commit.

---

### Task 2: Port nhóm `core` và `Icon` dựa trên `@ant-design/icons`

**Files:**
- Create: `frontend/src/shared/design-system/core/{Icon,Button,IconButton,Badge,StatusBadge,Tag,Money,DateText,Avatar,Tooltip,Spinner,Skeleton}.tsx`, `core/core.css`, `core/icon-map.ts`
- Modify: `design-system/styles.css` (thêm `@import './core/core.css'`), `design-system/index.ts`
- Test: `frontend/src/shared/design-system/core/core.test.tsx`

**Interfaces:**
- Produces:
  - `Icon` (props `name: IconName`, `size?: number`, `className?`, `title?`);
  - `IconName` (99 tên design system cộng 17 tên bổ sung);
  - `ICON_NAMES: readonly IconName[]`;
  - các component core theo `.d.ts`; tất cả export qua `index.ts`.

- [ ] **Step 1: Test thất bại.**
```tsx
import { render, screen } from '@testing-library/react'
import { ICON_NAMES, Icon, Money, DateText, Button, StatusBadge } from '@/shared/design-system'

it('renders every icon name, including the 17 added for the app', () => {
  for (const name of ICON_NAMES) {
    const { container, unmount } = render(<Icon name={name} />)
    expect(container.querySelector('svg')).not.toBeNull()
    unmount()
  }
  for (const extra of ['save', 'mail', 'phone', 'tag', 'folder', 'user-add', 'caret-down'] as const) {
    expect(ICON_NAMES).toContain(extra)
  }
})
it('formats money the Vietnamese way', () => {
  render(<Money value={-1250000} />)
  expect(screen.getByText(/1\.250\.000/)).toHaveTextContent('−1.250.000 đ')
})
it('formats dates as DD/MM/YYYY', () => {
  render(<DateText value='2026-11-05' />)
  expect(screen.getByText('05/11/2026')).toBeInTheDocument()
})
it('button shows spinner and is disabled while loading', () => {
  render(<Button variant='primary' loading>Lưu</Button>)
  expect(screen.getByRole('button', { name: /Lưu/ })).toBeDisabled()
})
it('status badge renders a label', () => {
  const { container } = render(<StatusBadge kind='invoice' status='PAID' />)
  expect(container.textContent).not.toBe('')
})
```
Phần ký tự trừ trong `Money` và các `kind`/`status` hợp lệ của `StatusBadge` phải lấy đúng từ `Money.jsx`/`StatusBadge.jsx` gốc. Nếu gốc khác test, sửa **test** theo gốc và ghi lại trong báo cáo.
Run: FAIL (chưa có module).

- [ ] **Step 2: `Icon` và `icon-map.ts`.**
  - `icon-map.ts` xuất `ICON_COMPONENTS: Record<IconName, React.ComponentType<{ style?: React.CSSProperties; className?: string }>>`, ánh xạ tên kebab sang component `*Outlined` của `@ant-design/icons` (`'shopping-cart'` → `ShoppingCartOutlined`).
  - Danh sách tên:
    - 99 tên = tên file trong `docs/design-system-export/assets/icons/*.svg`;
    - cộng 17 tên: `caret-down caret-up clear disconnect field-time folder mail money-collect phone profile rollback safety-certificate save tag thunderbolt unlock user-add`.
  - `IconName` là union của các key; `ICON_NAMES = Object.keys(ICON_COMPONENTS) as IconName[]`.
  - `Icon.tsx` giữ API và class của `Icon.jsx` gốc. Phần thân vẽ `<Comp style={{ fontSize: size }} className=... />` thay cho SVG nhúng; giữ `aria-hidden` như gốc.
- [ ] **Step 3: Port 11 component còn lại** từ `docs/design-system-export/components/core/*.jsx`, kiểu theo `.d.ts` cùng tên. Chép `core.css` nguyên văn. Thêm import CSS vào `styles.css`, export vào `index.ts`.
- [ ] **Step 4:** `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build`: xanh. Liệt kê file.

---

### Task 3: Port nhóm `forms` và `navigation`

**Files:**
- Create: `design-system/forms/{Field,Input,Select,Textarea,Checkbox,Radio,Switch,SegmentedControl}.tsx`, `forms/forms.css`
- Create: `design-system/navigation/{Sidebar,TopBar,Breadcrumbs,PageHeader,Tabs,Pagination}.tsx`, `navigation/navigation.css`
- Modify: `styles.css`, `index.ts`
- Test: `design-system/forms/forms.test.tsx`, `design-system/navigation/navigation.test.tsx`

**Interfaces:**
- Produces: các component theo `.d.ts`; `NavItem`, `NavSection`, `RoleCode` (kiểu của Sidebar).
- `Input`, `Textarea`, `Select` **phải `forwardRef`** tới phần tử gốc, để `react-hook-form` `register` hoạt động.
- `Sidebar` nhận thêm prop không bắt buộc `renderItem?: (item: NavItem, content: React.ReactNode) => React.ReactNode`, để vỏ app bọc mục bằng `NavLink`. Mặc định giữ `<button>` như gốc.

- [ ] **Step 1: Test thất bại.**
```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { useForm } from 'react-hook-form'
import { Field, Input, Sidebar, Pagination } from '@/shared/design-system'

it('Input works with react-hook-form register', async () => {
  let submitted = ''
  const Form = () => {
    const { register, handleSubmit } = useForm<{ name: string }>()
    return (
      <form onSubmit={handleSubmit((v) => { submitted = v.name })}>
        <Field label='Tên'><Input {...register('name')} aria-label='Tên' /></Field>
        <button type='submit'>Lưu</button>
      </form>
    )
  }
  render(<Form />)
  await userEvent.type(screen.getByLabelText('Tên'), 'Sữa')
  await userEvent.click(screen.getByRole('button', { name: 'Lưu' }))
  expect(submitted).toBe('Sữa')
})
it('Field shows the error instead of the hint', () => {
  render(<Field label='Tên' hint='Gợi ý' error='Vui lòng nhập tên'><Input /></Field>)
  expect(screen.getByText('Vui lòng nhập tên')).toBeInTheDocument()
  expect(screen.queryByText('Gợi ý')).toBeNull()
})
it('Sidebar marks the active item and calls onNavigate', async () => {
  const go = vi.fn()
  render(<Sidebar sections={[{ items: [{ key: '/products', label: 'Sản phẩm', icon: 'shopping' }] }]} activeKey='/products' onNavigate={go} />)
  const item = screen.getByRole('button', { name: /Sản phẩm/ })
  expect(item).toHaveAttribute('aria-current', 'page')
  await userEvent.click(item)
  expect(go).toHaveBeenCalledWith('/products')
})
it('Pagination calls onChange with the next page', async () => {
  const change = vi.fn()
  render(<Pagination page={1} pageSize={20} total={95} onChange={change} />)
  await userEvent.click(screen.getByRole('button', { name: /sau|tiếp|next/i }))
  expect(change).toHaveBeenCalled()
})
```
Tên props của `Pagination` (`page`, `pageSize`, `total`, `onChange`) và nhãn nút phải theo `.d.ts`/`.jsx` gốc. Sai thì sửa test theo gốc.

- [ ] **Step 2: Port 14 component** từ `docs/design-system-export/components/{forms,navigation}/`. Chép CSS nguyên văn, thêm vào `styles.css` và `index.ts`. Thêm `forwardRef` cho `Input`, `Textarea`, `Select`, và `renderItem` cho `Sidebar` như mục Interfaces.
- [ ] **Step 3:** test, `tsc`, `lint`, `build` xanh. Liệt kê file.

---

### Task 4: Port nhóm `data` (thêm `summary` cho `DataTable`) và `feedback`

**Files:**
- Create: `design-system/data/{Card,DataTable,FilterBar,StatCard,DescriptionList,TransactionSummary,Thumb}.tsx`, `data/data.css`
- Create: `design-system/feedback/{Alert,Dialog,SidePanel,Toast,StateView}.tsx`, `feedback/feedback.css`
- Modify: `styles.css`, `index.ts`
- Test: `design-system/data/data.test.tsx`, `design-system/feedback/feedback.test.tsx`

**Interfaces:**
- Produces:
  - `DataTable<T>` với props theo `.d.ts` cộng `summary?: React.ReactNode`, render trong `<tfoot>` (một hàng, ô gộp hết cột, class `sb-table__summary`; CSS mới đặt cuối `data.css`, dùng `--surface-subtle` và chữ đậm 600);
  - `DataColumn<T>`;
  - `Dialog`, có Esc/overlay gọi `onClose` như gốc. Nếu gốc chưa có thì thêm: Esc chỉ đóng dialog trên cùng (theo dõi bằng một ngăn xếp module-level);
  - `Toast`, `ToastStack`, `SidePanel`, `StateView`, `Alert`.

- [ ] **Step 1: Test thất bại.**
```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DataTable, Dialog, StateView } from '@/shared/design-system'

const rows = [{ id: 1, name: 'Sữa', total: 50000 }, { id: 2, name: 'Bánh', total: 30000 }]
const columns = [{ key: 'name', title: 'Tên' }, { key: 'total', title: 'Tổng', align: 'num' as const }]
it('DataTable renders rows and a summary footer', () => {
  render(<DataTable rows={rows} columns={columns} rowKey='id' summary={<span>Tổng cộng 80.000 đ</span>} />)
  expect(screen.getByText('Sữa')).toBeInTheDocument()
  expect(screen.getByText('Tổng cộng 80.000 đ').closest('tfoot')).not.toBeNull()
})
it('DataTable shows the empty node when there are no rows', () => {
  render(<DataTable rows={[]} columns={columns} empty={<StateView kind='empty' title='Chưa có dữ liệu' compact />} />)
  expect(screen.getByText('Chưa có dữ liệu')).toBeInTheDocument()
})
it('Dialog closes on Escape', async () => {
  const close = vi.fn()
  render(<Dialog open title='Xóa sản phẩm' onClose={close}>Nội dung</Dialog>)
  await userEvent.keyboard('{Escape}')
  expect(close).toHaveBeenCalled()
})
```
Props của `StateView` (`kind`, `title`, `compact`) theo `.d.ts`; sai thì sửa test theo gốc.

- [ ] **Step 2: Port 12 component** cùng CSS. Thêm `summary` cho `DataTable` và xử lý Esc cho `Dialog` theo Interfaces.
- [ ] **Step 3:** xanh. Liệt kê file.

---

### Task 5: `Popover`, `DropdownMenu`, `Combobox` (`@floating-ui/react`)

**Files:**
- Create: `design-system/extra/{Popover,DropdownMenu,Combobox}.tsx`, `extra/extra.css`
- Modify: `styles.css` (`@import './extra/extra.css'`), `index.ts`
- Test: `design-system/extra/floating.test.tsx`

**Interfaces:**
- Produces:
  - `Popover({ open?, onOpenChange?, trigger: React.ReactElement, children, placement?: Placement, offset?: number })`. Không truyền `open` thì tự quản lý trạng thái; bấm `trigger` để mở/đóng.
  - `DropdownMenu({ trigger, items: DropdownItem[], placement? })` với `DropdownItem = { key: string; label: React.ReactNode; icon?: IconName; danger?: boolean; disabled?: boolean; onSelect?: () => void } | { type: 'divider'; key: string }`.
  - `Combobox<T>({ value: T | null, onChange(v: T | null), options: T[], getLabel(o: T): string, getKey(o: T): string | number, onSearch?(q: string): void, loading?: boolean, placeholder?: string, emptyText?: string, disabled?: boolean, error?: boolean })`.
- **Hành vi chung:**
  - Esc và bấm ra ngoài thì đóng (`useDismiss`); `useRole` đúng vai ARIA (`menu`, `listbox`); `FloatingPortal`; `flip`, `shift`, `offset(6)`;
  - menu dùng `useListNavigation` (mũi tên, Enter chọn);
  - lớp nổi dùng class `sb-float` (nền `--surface-card`, viền, bo 8, `--shadow-md`, z-index cao hơn `Dialog`).

- [ ] **Step 1: Test thất bại.**
```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { DropdownMenu, Combobox, Button, Dialog } from '@/shared/design-system'

it('DropdownMenu opens, navigates with arrows and selects with Enter', async () => {
  const pick = vi.fn()
  render(<DropdownMenu trigger={<Button>Tài khoản</Button>} items={[
    { key: 'pw', label: 'Đổi mật khẩu', onSelect: () => {} },
    { key: 'out', label: 'Đăng xuất', danger: true, onSelect: pick }
  ]} />)
  await userEvent.click(screen.getByRole('button', { name: 'Tài khoản' }))
  expect(screen.getByRole('menu')).toBeInTheDocument()
  await userEvent.keyboard('{ArrowDown}{ArrowDown}{Enter}')
  expect(pick).toHaveBeenCalled()
})
it('Escape inside a dialog closes only the menu', async () => {
  const closeDialog = vi.fn()
  render(<Dialog open title='Hộp thoại' onClose={closeDialog}>
    <DropdownMenu trigger={<Button>Mở</Button>} items={[{ key: 'a', label: 'A' }]} />
  </Dialog>)
  await userEvent.click(screen.getByRole('button', { name: 'Mở' }))
  await userEvent.keyboard('{Escape}')
  expect(screen.queryByRole('menu')).toBeNull()
  expect(closeDialog).not.toHaveBeenCalled()
})
it('Combobox filters client-side and returns the chosen option', async () => {
  const change = vi.fn()
  const opts = [{ id: 1, name: 'Sữa tươi' }, { id: 2, name: 'Bánh mì' }]
  render(<Combobox value={null} onChange={change} options={opts} getLabel={(o) => o.name} getKey={(o) => o.id} placeholder='Chọn sản phẩm' />)
  await userEvent.type(screen.getByPlaceholderText('Chọn sản phẩm'), 'bánh')
  await userEvent.click(screen.getByRole('option', { name: 'Bánh mì' }))
  expect(change).toHaveBeenCalledWith(opts[1])
})
```
Run: FAIL.
- [ ] **Step 2: Viết 3 component** theo Interfaces. Lọc phía client của `Combobox`: so sánh không dấu (`normalize('NFD')`, bỏ dấu, `toLowerCase`), để "banh" khớp "Bánh". Khi có `onSearch` thì không lọc phía client mà gọi `onSearch` (debounce 250 ms).
- [ ] **Step 3:** xanh. Liệt kê file.

---

### Task 6: Số, tiền và ngày: `vn-format`, `NumberInput`, `MoneyInput`, `DatePicker`, `DateRangePicker`

**Files:**
- Create: `design-system/extra/vn-format.ts`, `extra/{NumberInput,MoneyInput,DatePicker,DateRangePicker}.tsx`
- Modify: `extra/extra.css` (style lịch: `.sb-calendar` phủ class của `react-day-picker`), `index.ts`
- Test: `design-system/extra/vn-format.test.ts`, `design-system/extra/inputs.test.tsx`

**Interfaces:**
- `vn-format.ts`:
  - `parseVnNumber(text: string, opts?: { decimals?: number }): number | null`: bỏ dấu chấm nhóm nghìn, dấu phẩy là phần thập phân, chấp nhận `-` và `−`; rỗng hoặc không hợp lệ trả `null`.
  - `formatVnNumber(n: number | null, opts?: { decimals?: number }): string`: nhóm bằng dấu chấm, thập phân bằng dấu phẩy, âm dùng `−`, `null` trả `''`.
  - `parseVnDate(text: string): Dayjs | null`: chỉ nhận đúng `DD/MM/YYYY` và ngày có thật (`31/02/2026` trả `null`).
  - `formatVnDate(d: Dayjs | null): string`.
- Component:
  - `NumberInput({ value: number | null, onChange(v: number | null), decimals?, min?, max?, suffix?, ...InputProps })`: hiển thị theo `formatVnNumber` khi blur; khi gõ giữ nguyên chuỗi người dùng nhập; `onChange` gọi với số đã parse.
  - `MoneyInput`: là `NumberInput` với `decimals=0`, `suffix='đ'`, `min=0` mặc định.
  - `DatePicker({ value: Dayjs | null, onChange(v: Dayjs | null), minDate?, maxDate?, placeholder?='DD/MM/YYYY', disabled?, error? })`: ô nhập (gõ được) cùng nút lịch mở `Popover` chứa `DayPicker` (`mode="single"`, `locale={vi}` từ `react-day-picker/locale`, `weekStartsOn={1}`).
  - `DateRangePicker({ value: [Dayjs | null, Dayjs | null], onChange(...) , ... })`: hai ô nhập; lịch `mode="range"`; ngày đầu lớn hơn ngày cuối thì tự đảo.
  - Trạng thái lỗi định dạng hiện qua `error` của `Field` ở nơi dùng. Riêng component thì đặt `aria-invalid` và class lỗi của `Input`.

- [ ] **Step 1: Test thất bại.**
```ts
import dayjs from 'dayjs'
import { parseVnNumber, formatVnNumber, parseVnDate, formatVnDate } from './vn-format'

it.each([
  ['1.250.000', 1250000], ['1250000', 1250000], ['−1.250.000', -1250000], ['-300', -300],
  ['12,5', 12.5], ['', null], ['abc', null], ['1.2.3,4,5', null]
])('parseVnNumber(%s)', (t, n) => expect(parseVnNumber(t, { decimals: 2 })).toBe(n))
it('formatVnNumber', () => {
  expect(formatVnNumber(1250000)).toBe('1.250.000')
  expect(formatVnNumber(-300)).toBe('−300')
  expect(formatVnNumber(12.5, { decimals: 1 })).toBe('12,5')
  expect(formatVnNumber(null)).toBe('')
})
it('parseVnDate / formatVnDate', () => {
  expect(parseVnDate('05/11/2026')?.format('YYYY-MM-DD')).toBe('2026-11-05')
  expect(parseVnDate('31/02/2026')).toBeNull()
  expect(parseVnDate('2026-11-05')).toBeNull()
  expect(formatVnDate(dayjs('2026-11-05'))).toBe('05/11/2026')
})
```
```tsx
import { render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import dayjs from 'dayjs'
import { MoneyInput, DatePicker, DateRangePicker } from '@/shared/design-system'

it('MoneyInput reports numbers and reformats on blur', async () => {
  const change = vi.fn()
  render(<MoneyInput value={null} onChange={change} aria-label='Giá' />)
  await userEvent.type(screen.getByLabelText('Giá'), '1250000')
  expect(change).toHaveBeenLastCalledWith(1250000)
  await userEvent.tab()
  expect(screen.getByLabelText('Giá')).toHaveValue('1.250.000')
})
it('DatePicker accepts typed DD/MM/YYYY and respects minDate', async () => {
  const change = vi.fn()
  render(<DatePicker value={null} onChange={change} minDate={dayjs('2026-11-01')} />)
  const input = screen.getByPlaceholderText('DD/MM/YYYY')
  await userEvent.type(input, '05/11/2026'); await userEvent.tab()
  expect(change.mock.lastCall?.[0]?.format('DD/MM/YYYY')).toBe('05/11/2026')
  await userEvent.clear(input); await userEvent.type(input, '20/10/2026'); await userEvent.tab()
  expect(input).toHaveAttribute('aria-invalid', 'true')
})
it('DateRangePicker swaps a reversed range', async () => {
  const change = vi.fn()
  render(<DateRangePicker value={[null, null]} onChange={change} />)
  const [from, to] = screen.getAllByPlaceholderText('DD/MM/YYYY')
  await userEvent.type(from, '10/11/2026'); await userEvent.type(to, '01/11/2026'); await userEvent.tab()
  const [a, b] = change.mock.lastCall![0]
  expect(a.format('DD/MM/YYYY')).toBe('01/11/2026'); expect(b.format('DD/MM/YYYY')).toBe('10/11/2026')
})
```
Run: FAIL.
- [ ] **Step 2: Viết `vn-format.ts` và 4 component.** `parseVnDate` dùng `dayjs(text, 'DD/MM/YYYY', true)` với plugin `customParseFormat`, gọi `dayjs.extend` một lần trong `vn-format.ts`. Kiểm `isValid()`, đồng thời so lại `format('DD/MM/YYYY') === text` để loại `31/02`.
- [ ] **Step 3:** xanh. Liệt kê file.

---

### Task 7: `FileUpload`, `Progress`, `PasswordInput`, `SearchInput`, `Divider`, `Text`, `Heading`

**Files:**
- Create: `design-system/extra/{FileUpload,Progress,PasswordInput,SearchInput,Divider,Text,Heading}.tsx`
- Modify: `extra/extra.css`, `index.ts`
- Test: `design-system/extra/misc.test.tsx`

**Interfaces:**
- `FileUpload({ accept?: string, multiple?: boolean, maxSizeMb?: number, files: File[], onChange(files: File[]): void, disabled?, hint?: React.ReactNode })`:
  - vùng kéo thả, có `role="button"`, nhấn Enter hoặc Space để mở hộp chọn file;
  - danh sách file kèm nút xóa;
  - file quá `maxSizeMb` hoặc sai `accept` bị loại và hiện lỗi tại chỗ, ví dụ "Tệp vượt quá 20 MB".
- `Progress({ value: number, tone?: 'primary'|'success'|'warning'|'danger', label?: React.ReactNode })`: `role="progressbar"` và `aria-valuenow`; giá trị kẹp trong 0–100.
- `PasswordInput`: `Input` với `type` đổi giữa `password` và `text`; nút có `aria-label` "Hiện mật khẩu" / "Ẩn mật khẩu"; `forwardRef`.
- `SearchInput({ value, onChange(v: string), onSearch?(v: string), placeholder?='Tìm kiếm' })`: icon `search`; nút xóa khi có chữ; nhấn Enter gọi `onSearch`.
- `Divider({ label?: React.ReactNode })`: `<hr>` hoặc `role="separator"`.
- `Text({ tone?: 'strong'|'body'|'secondary'|'muted', size?: 'xs'|'sm'|'md'|'lg', weight?: 400|500|600|700, mono?: boolean, as?: 'span'|'p'|'div', className?, children })`.
- `Heading({ level: 1|2|3|4, children, className? })`: cỡ chữ theo `tokens/typography.css` (h1 = 24px tiêu đề trang).

- [ ] **Step 1: Test thất bại.** Gồm:
  - `FileUpload` loại file vượt `maxSizeMb` và hiện lỗi; giữ file hợp lệ; nút xóa bỏ file khỏi danh sách;
  - `Progress` kẹp `150` về `aria-valuenow="100"`;
  - `PasswordInput` bấm nút thì `type` đổi sang `text`;
  - `SearchInput` nhấn Enter gọi `onSearch` với chuỗi đã gõ; nút xóa gọi `onChange('')`.

  Dùng `new File(['x'.repeat(N)], 'a.pdf', { type: 'application/pdf' })` để tạo file và `userEvent.upload` vào `input[type=file]`. Run: FAIL.
- [ ] **Step 2: Viết 7 component.** **Step 3:** xanh. Liệt kê file.

---

### Task 8: `ToastProvider`/`useToast`, `ConfirmProvider`/`useConfirm`, `useNotificationHook` chạy trên toast

**Files:**
- Create: `design-system/providers/{ToastProvider,ConfirmProvider}.tsx`
- Modify: `index.ts`, `frontend/src/shared/hook/useNotificationHook.ts`
- Test: `design-system/providers/providers.test.tsx`

**Interfaces:**
- `useToast()` trả `{ success, warning, danger, info }(title: string, description?: React.ReactNode)`, identity ổn định qua các lần render:
  - toast thành công, cảnh báo, thông tin tự đóng sau 4 s; toast lỗi (`danger`) sau 6 s;
  - tối đa 4 toast cùng lúc (cũ nhất bị bỏ);
  - render bằng `ToastStack` và `Toast` qua portal.
- `useConfirm()` trả `(opts: { title: React.ReactNode; description?: React.ReactNode; confirmText?: string='Xác nhận'; cancelText?: string='Hủy'; tone?: 'info'|'warning'|'danger' }) => Promise<boolean>`:
  - render bằng `Dialog`; footer gồm `Button` "Hủy" và nút xác nhận (`variant="danger"` khi `tone="danger"`, ngược lại `primary`);
  - Esc hoặc Hủy trả `false`.
- **Ruling (ghi vào báo cáo):** `useNotificationHook` giữ nguyên chữ ký `{ showSuccess, showInfo, showError }`, nhưng đổi sang gọi `useToast` (`showError` gọi `danger`). Nhờ vậy các trang cũ dùng ngay toast của design system mà không phải sửa trang. Hàm này không dùng `App.useApp()` nữa.

- [ ] **Step 1: Test thất bại.**
```tsx
import { act, render, screen } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { ToastProvider, useToast, ConfirmProvider, useConfirm } from '@/shared/design-system'

it('toast appears and auto-dismisses after 4s', () => {
  vi.useFakeTimers()
  const Btn = () => { const t = useToast(); return <button onClick={() => t.success('Đã lưu sản phẩm')}>go</button> }
  render(<ToastProvider><Btn /></ToastProvider>)
  act(() => screen.getByText('go').click())
  expect(screen.getByText('Đã lưu sản phẩm')).toBeInTheDocument()
  act(() => { vi.advanceTimersByTime(4100) })
  expect(screen.queryByText('Đã lưu sản phẩm')).toBeNull()
  vi.useRealTimers()
})
it('confirm resolves true on confirm and false on Escape', async () => {
  const results: boolean[] = []
  const Btn = () => { const confirm = useConfirm(); return <button onClick={async () => results.push(await confirm({ title: 'Xóa sản phẩm', tone: 'danger', confirmText: 'Xóa' }))}>ask</button> }
  render(<ConfirmProvider><Btn /></ConfirmProvider>)
  await userEvent.click(screen.getByText('ask')); await userEvent.click(screen.getByRole('button', { name: 'Xóa' }))
  await userEvent.click(screen.getByText('ask')); await userEvent.keyboard('{Escape}')
  expect(results).toEqual([true, false])
})
```
Run: FAIL.
- [ ] **Step 2: Viết 2 provider** và sửa `useNotificationHook`.
- [ ] **Step 3:** xanh. Liệt kê file.

---

### Task 9: Vỏ app: điều hướng, Sidebar, TopBar, theme tối, đổi mật khẩu, theme Ant Design tạm

**Files:**
- Create: `frontend/src/app/layout/nav.config.ts`, `frontend/src/shared/hook/useThemeMode.ts`
- Modify: `frontend/src/app/index.tsx`, `app/layout/main/index.tsx`, `app/layout/sidebar/index.tsx`, `app/layout/header/index.tsx`, `app/layout/header/components/change-password-modal/index.tsx`
- Delete: `app/layout/sidebar/management-menu.constant.ts` (sau khi không còn chỗ nào import)
- Test: `frontend/src/app/layout/nav.config.test.ts`, `frontend/src/shared/hook/useThemeMode.test.tsx`

**Interfaces:**
- `nav.config.ts`:
  - xuất `buildNavSections(roles: RoleCode[]): NavSection[]`;
  - lấy mục từ `MENU_ITEMS` và lọc bằng `!item.roles || item.roles.some(r => roles.includes(r))`, đúng logic hiện tại;
  - nhóm theo thứ tự sau (path → icon):
    - (không tiêu đề): `/` home;
    - **Bán hàng**: `/invoices` shopping-cart, `/customers` contacts;
    - **Kho & mua hàng**: `/products` shopping, `/purchase-orders` inbox, `/stocktakes` audit, `/suppliers` shop;
    - **Tài chính & thuế**: `/bank-transactions` bank, `/tax-categories` percentage, `/salary-rules` calculator, `/payrolls` money-collect;
    - **Nhân sự**: `/employees` team, `/attendances` calendar, `/leave-requests` file-text;
    - **Hệ thống**: `/company` shop, `/admin/users` user.
  - Nhãn lấy từ `MENU_ITEMS`. Path có trong `MENU_ITEMS` mà không thuộc nhóm nào thì đặt cuối nhóm "Hệ thống" với icon `appstore`, để không làm mất mục.
  - Sidebar nhận mục đã lọc, không truyền `role`.
- `useThemeMode()` trả `{ mode: 'light'|'dark', toggle(): void }`:
  - đặt hoặc xóa `data-theme="dark"` trên `document.documentElement`;
  - lưu lựa chọn ở `localStorage` khóa `sb-theme` (đọc và ghi trong `try/catch`); mặc định là sáng.
- `index.tsx` bọc app theo thứ tự `ConfigProvider` → `AntdApp` → `ToastProvider` → `ConfirmProvider` → `LoadingProvider` → `AuthProvider`.
  - `ConfigProvider` có `locale={viVN}` và theme:
```ts
theme={{
  algorithm: mode === 'dark' ? theme.darkAlgorithm : theme.defaultAlgorithm,
  token: { colorPrimary: '#2456E0', fontFamily: "'Be Vietnam Pro', system-ui, sans-serif", borderRadius: 6, colorBgLayout: '#F4F6FA', colorText: '#1E293B' }
}}
```
  - `mode` lấy từ `useThemeMode`. Đưa phần render vào một component `Root` để dùng được hook.
- **Layout** (`main/index.tsx`): `div.sb-app` gồm `Sidebar` | (`TopBar`, `main` có nền `--surface-app`, padding 24, `max-width: 1440`, cuộn dọc). Bỏ `Header` ngang và `Footer`.
- **Sidebar** (`sidebar/index.tsx`):
  - dùng `Sidebar` của design system với `sections = buildNavSections(user.roles)`, `logoSrc` = ảnh mark của design system (import qua Vite), `workspaceName` lấy từ dữ liệu công ty nếu `AuthContext` có sẵn, không có thì bỏ qua;
  - `activeKey` là path hiện tại; mục khớp dài nhất thắng, `/` chỉ khớp đúng `/`;
  - `renderItem` bọc bằng `NavLink`;
  - thu gọn lưu ở khóa `localStorage` hiện có `home-sidebar-collapsed`.
- **TopBar** (`header/index.tsx`):
  - `title` là `Breadcrumbs` (Trang chủ › nhãn của mục khớp từ `MENU_ITEMS`);
  - `user = { name: user.fullName, role: user.roles.map(r => ROLE_LABELS[r]).join(', ') }`;
  - bấm vào user mở `DropdownMenu` gồm: Đổi mật khẩu (`key`), Giao diện tối/sáng (`moon` không có trong danh sách icon, dùng `bulb`), divider, Đăng xuất (`logout`, danger). Giữ nguyên `handleLogout` hiện tại.
- **`ChangePasswordModal`:** chuyển sang `Dialog`, `Field`, `PasswordInput`, `Button` và `react-hook-form`. Giữ nguyên API service, các luật kiểm tra và câu thông báo hiện có trong file.

- [ ] **Step 1: Test thất bại.**
```ts
import { buildNavSections } from './nav.config'
import { MENU_ITEMS } from '@/shared/constants/menu.constant'
import type { RoleCode } from '@/shared/types/auth.type'

const ALL: RoleCode[] = ['ADMIN', 'OWNER', 'ACCOUNTANT', 'SALES_STAFF', 'WAREHOUSE_STAFF', 'HR_STAFF']
const visiblePaths = (roles: RoleCode[]) =>
  buildNavSections(roles).flatMap((s) => s.items.map((i) => i.key)).sort()
const legacy = (roles: RoleCode[]) =>
  MENU_ITEMS.filter((i) => !i.roles || i.roles.some((r) => roles.includes(r))).map((i) => i.path).sort()

it.each(ALL)('role %s sees exactly the same items as the old menu', (r) => expect(visiblePaths([r])).toEqual(legacy([r])))
it('multi-role user sees the union', () => expect(visiblePaths(['ACCOUNTANT', 'HR_STAFF'])).toEqual(legacy(['ACCOUNTANT', 'HR_STAFF'])))
it('every item has an icon and no section is empty', () => {
  for (const s of buildNavSections(ALL)) { expect(s.items.length).toBeGreaterThan(0); s.items.forEach((i) => expect(i.icon).toBeTruthy()) }
})
```
```tsx
import { act, renderHook } from '@testing-library/react'
import useThemeMode from './useThemeMode'
it('toggles data-theme on <html> and persists it', () => {
  const { result } = renderHook(() => useThemeMode())
  expect(document.documentElement.dataset.theme).toBeUndefined()
  act(() => result.current.toggle())
  expect(document.documentElement.dataset.theme).toBe('dark')
  expect(localStorage.getItem('sb-theme')).toBe('dark')
})
```
Run: FAIL.
- [ ] **Step 2: Viết** `nav.config.ts`, `useThemeMode.ts`; sửa `index.tsx`, layout, sidebar, header, modal đổi mật khẩu. Kiểm không còn import `management-menu.constant` rồi mới xóa file.
- [ ] **Step 3:** `npx vitest run`, `npx tsc -b`, `npm run lint`, `npm run build`: xanh. Liệt kê file.

---

### Task 10: Trang Đăng nhập

**Files:**
- Modify: `frontend/src/app/pages/login/index.tsx`
- Test: `frontend/src/app/pages/login/login.test.tsx`

**Interfaces:**
- Consumes: `Field`, `Input`, `PasswordInput`, `Button` và ảnh `login-bg.jpg`, `smallbiz-lockup.png`, `smallbiz-mark.png` (Task 1–7).
- **Bố cục** theo `LoginScreen` trong `docs/design-system-export/ui_kits/web-app/screens.jsx`:
  - nền `login-bg.jpg` có lớp phủ `rgba(15,23,42,.55)`;
  - thẻ đăng nhập rộng 380 px, nền `--surface-card`, bo 16, `--shadow-lg`;
  - lockup logo; ở theme tối dùng mark kèm chữ "SmallBiz Manager";
  - dòng phụ "Hệ thống hỗ trợ quản lý doanh nghiệp";
  - ô Tên đăng nhập (icon `user`), Mật khẩu (`PasswordInput`), nút "Đăng nhập" (`primary`, `lg`, `block`, `loading` khi đang gửi).
- **Giữ nguyên toàn bộ logic hiện có trong file:**
  - gọi API đăng nhập qua context hoặc service;
  - các luật kiểm tra và câu báo lỗi;
  - chuyển hướng sau đăng nhập.
- Bỏ `antd`, chuyển sang `react-hook-form` nếu file đang dùng `Form` của Ant Design.
- **Không gửi hai lần:** nút bị khóa trong lúc đang gửi.

- [ ] **Step 1: Test thất bại.** Mock hàm đăng nhập mà trang đang gọi (đọc file để biết nó gọi gì: `useAuthenHook().login` hay service). Kiểm:
  - bỏ trống thì hiện câu lỗi hiện có, ví dụ "Vui lòng nhập tên đăng nhập";
  - đăng nhập lỗi thì hiện `getErrorMessage(error)`;
  - trong lúc chờ, nút ở trạng thái loading và bị khóa; bấm thêm lần nữa không gọi hàm đăng nhập lần thứ hai;
  - thành công thì gọi `navigate` tới đích hiện tại của trang.

  Bọc test trong `MemoryRouter`, `ToastProvider` và provider mà trang cần. Run: FAIL.
- [ ] **Step 2: Viết lại giao diện** trang Đăng nhập. **Step 3:** xanh. Liệt kê file.

---

### Task 11: Đối chiếu giao diện

**Files:**
- Create: `docs/verification/ui-foundation-20261101/` (ảnh chụp và `NOTES.md`)

- [ ] **Step 1: Chạy dev server.** Trong `frontend/`, chạy `npm run dev`.
  - Nếu có backend platform (cổng 8080), đăng nhập bằng tài khoản dev trong `db/seed.sql`.
  - Nếu không có, chụp trang Đăng nhập và ghi rõ trong `NOTES.md` các trang nào chưa chụp được.
- [ ] **Step 2: Chụp màn hình** ở theme sáng và tối, rộng 1440 px. Dùng Playwright, đã có trong `AI_service/test_ui` (chạy `npx playwright` từ thư mục đó với script tạm trong scratchpad), hoặc trình duyệt. Các trang cần chụp:
  - Đăng nhập;
  - Trang chủ (vỏ app);
  - Sản phẩm (trang Ant Design cũ trong vỏ mới);
  - menu tài khoản đang mở;
  - hộp thoại Đổi mật khẩu.
- [ ] **Step 3: Viết `NOTES.md`.** So từng ảnh với `ui_kits/web-app` của design system, ghi điểm khớp và điểm lệch. Các điểm lệch để người dùng quyết định, không tự sửa ngoài phạm vi.
