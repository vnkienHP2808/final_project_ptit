# Thư viện giao diện SmallBiz (`@/shared/design-system`)

Bản TypeScript của design system SmallBiz (gốc ở `docs/design-system-export/`), kèm các component bổ sung cho app.
Mọi thứ import từ `@/shared/design-system`. Kiểu và props đầy đủ xem trong từng file `.tsx`.

## Nhóm component

| Nhóm       | Component                                                                                                                                                                                                                                     | Ghi chú                                                                                                                                                                                                                                                                                                                                                                                                         |
| ---------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- | --------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------------- |
| core       | `Icon` (`IconName`: 117 tên kebab-case của Ant Design Outlined), `Button`, `IconButton`, `Badge`, `StatusBadge`, `Tag`, `Money`, `DateText`, `Avatar`, `Tooltip`, `Spinner`, `Skeleton`                                                       | `Button`/`IconButton` nhận `ref`. `IconButton` bắt buộc có `label` (dùng làm aria-label và tooltip)                                                                                                                                                                                                                                                                                                             |
| forms      | `Field`, `Input`, `Select`, `Textarea`, `Checkbox`, `Radio`, `Switch`, `SegmentedControl`                                                                                                                                                     | `Input`/`Select`/`Textarea` dùng được `register()` của react-hook-form. `Checkbox`/`Radio`/`Switch` là controlled, đi với `Controller`                                                                                                                                                                                                                                                                          |
| navigation | `Sidebar`, `TopBar`, `Breadcrumbs`, `PageHeader`, `Tabs`, `Pagination`                                                                                                                                                                        | `Pagination`: `page` đếm từ 1; có `onPageSizeChange` thì hiện ô chọn số dòng (`pageSizeOptions`, mặc định 10/20/50)                                                                                                                                                                                                                                                                                             |
| data       | `Card`, `DataTable`, `FilterBar`, `StatCard`, `DescriptionList`, `TransactionSummary`, `Thumb`                                                                                                                                                | `DataTable`: `columns` (`key`, `title`, `align: 'num'` cho tiền/số lượng, `render`), `rowKey`, `loading`, `empty`, `summary` (hàng tổng ở `tfoot`). Ô nhập đặt trong ô bảng rộng đúng bằng ô, không đẩy cột rộng hơn `width`                                                                                                                                                                                    |
| feedback   | `Alert`, `Dialog` (`sm` 420 · `md` 560 · `lg` 760 · `xl` 1120), `SidePanel`, `Toast`, `StateView`                                                                                                                                             | `Dialog` render vào `body`, giữ focus bên trong, Esc và bấm nền chỉ đóng lớp trên cùng. Nút chính đặt cuối `footer`. Phần tử có `data-autofocus` sẽ nhận focus khi mở                                                                                                                                                                                                                                           |
| extra      | `Popover`, `DropdownMenu`, `Combobox`, `NumberInput`, `MoneyInput`, `DatePicker`, `DateRangePicker`, `MonthPicker`, `FileUpload`, `Progress`, `PasswordInput`, `SearchInput`, `Divider`, `Text`, `Heading`, `ImagePreview`, `ImageUploadGrid` | `Combobox`: lọc tiếng Việt không dấu; có `onSearch` thì để server lọc (chờ 250 ms), trong lúc chờ chỉ hiện "Đang tìm…". Ô số và ô ngày nhận `resetKey` để xóa chữ gõ dở khi "Xóa lọc". `NumberInput` có `decimals` nhận "7.5" là 7,5 nhưng "1.500" vẫn báo mơ hồ; `onInvalidChange(message)` báo câu lỗi khi rời ô hoặc nhấn Enter, để trang phân biệt ô trống với chữ gõ sai (cả hai đều cho `onChange(null)`) |
| ai         | `AIMessage`, `AIPanel`, `AISuggestion`, `CalculationCard`, `CitationList` + `CitationRef`, `ClarificationCard`, `Composer` + `TypingIndicator` + `StarterPrompts`, `ContextChip`, `LimitationNote`                                            | Màu cyan chỉ dùng cho AI; trích dẫn màu xanh dương. `AIMessage` thêm `feedbackValue`/`feedbackDisabled`/`onCopy`, `ClarificationCard` thêm `disabled` so với bản gốc                                                                                                                                                                                                                                            |
| providers  | `ToastProvider` + `useToast()`, `ConfirmProvider` + `useConfirm()`                                                                                                                                                                            | Đã bọc sẵn ở `app/Root.tsx`. `useNotificationHook` cũ cũng hiện bằng toast này                                                                                                                                                                                                                                                                                                                                  |

## Chọn tháng và ô gợi ý tự gõ

- `MonthPicker`: giá trị là ngày đầu tháng (`Dayjs`). Gõ được `MM/YYYY` hoặc chọn trên lưới 12 tháng; nhận `minMonth`, `maxMonth`, `resetKey`.
- `Combobox freeText text onTextChange`: giữ được chữ tự gõ không có trong gợi ý (thay `AutoComplete` của Ant Design). Chọn một gợi ý thì `onChange(option)` và chữ trong ô thành nhãn của gợi ý đó.

## Hàm định dạng

- `formatMoney(v, { unit?, signed?, compact? })` → `1.250.000 đ`, số âm dùng dấu trừ thật `−`.
- `formatVnNumber(n, { decimals })`, `parseVnNumber(text, { decimals })` (sai thì trả `null`).
- `formatDateText(v, mode)`, `formatVnDate(d)`, `parseVnDate('DD/MM/YYYY')`, `formatVnMonth(d)`, `parseVnMonth('MM/YYYY')`.
- `foldVietnamese(text)`: bỏ dấu để so khớp.

## Quy tắc khi chuyển một trang từ Ant Design

Xem bảng ở `docs/specs/2026-11-01-ui-phase2-sales-pages.md` §4. Tóm tắt:

- `Table` → `Card flush` gồm `FilterBar`, `DataTable` và `Pagination` ở chân thẻ (`<div className='border-t border-border-subtle px-[18px] py-3'>`).
- `Modal` → `Dialog`; `modal.confirm` → `await confirm({ title, description, tone: 'danger', confirmText: 'Xóa' })`.
- `Descriptions` → `DescriptionList`; `Empty` → `StateView`; `Spin` → `loading` của `DataTable` hoặc `StateView kind='loading'`.
- `InputNumber` → `NumberInput`/`MoneyInput`; `Select` có tìm kiếm → `Combobox`; `RangePicker` → `DateRangePicker`; `Radio.Group` → `SegmentedControl`.
- `Typography`/`Flex`/`Space` → thẻ HTML + class Tailwind theo token: `text-text-strong|body|secondary|muted`, `bg-surface-card|subtle`, `border-border-subtle|default`, `rounded-card|control`.
- Tiền dùng `Money`; ngày dùng `DateText`; mã (hóa đơn, SKU, barcode) dùng class `sb-mono`.
- Không đổi hook, service, quyền và câu chữ thông báo.

## Lớp CSS

Thứ tự layer được khai báo trong `index.html`: `theme, base, antd, components, utilities`.

- `foundation.css` (token, reset phần tử) nằm ở layer `base`; `components.css` ở layer `components`.
- Class Tailwind luôn ghi đè được component. Ant Design (khi còn dùng) nằm dưới design system.
