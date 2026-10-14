# 10. Viết component

## Đặt ở đâu

| Trường hợp | Vị trí |
|---|---|
| Dùng ở từ 2 màn hình trở lên, không chứa nghiệp vụ riêng | `src/shared/components/<ten>/index.tsx` |
| Chỉ một màn hình dùng | `src/app/pages/<man-hinh>/components/<ten>/index.tsx` |
| Khung trang (header, menu, footer) | `src/app/layout/<ten>/index.tsx` |

Đừng đưa lên `shared/` "phòng khi sau này dùng lại". Khi có chỗ thứ hai cần thì mới chuyển.

## Component đang có

| Component | Vị trí | Ghi chú |
|---|---|---|
| `AppCheckbox` | `shared/components/check-box` | Bọc `Checkbox` của AntD kèm style riêng |
| `GlobalLoading` | `shared/components/loading` | Lớp phủ loading toàn trang, dùng với `LoadingProvider` |
| `PinInputModal` | `shared/components/modal/pin-modal` | Hộp thoại nhập mã PIN 6 số |
| `ProtectedRoutes` | `shared/components/protected-routes` | **Đang lỗi, không chặn được ai.** Xem [09](09-routing-and-permission.md) |
| `Header`, `Footer` | `app/layout` | Mới là khung giữ chỗ |

Xem bảng này trước khi viết component mới, tránh làm trùng.

## Đặt tên

- Tên component `PascalCase`, thư mục `kebab-case`.
- Component bọc lại một thành phần AntD có tiền tố `App`: `AppCheckbox`, `AppTable`, `AppSelect`.
- Prop nhận hàm gọi lại bắt đầu bằng `on` (`onSubmit`, `onChange`). Hàm xử lý bên trong bắt đầu bằng `handle` (`handleSubmit`).
- Prop kiểu đúng/sai bắt đầu bằng `is`, `has`, `can` (`isLoading`, `hasError`, `canEdit`).

## Props

```tsx
import type { ModalProps } from 'antd'

interface ConfirmDeleteModalProps extends Pick<ModalProps, 'open' | 'onCancel'> {
  itemName: string
  onConfirm: () => Promise<void>
}
```

- Luôn khai báo kiểu props, tên là `<Component>Props`.
- Bọc AntD thì **kế thừa kiểu props của AntD** (`extends ModalProps` như `PinInputModal` đang làm), đừng tự khai báo lại từng prop.
- Chỉ lấy đúng những prop cần dùng bằng `Pick`, để người đọc biết ngay component nhận gì.
- Giá trị mặc định đặt ngay khi lấy prop: `({ size = 'middle' }: Props)`.

## Giữ component nhỏ

- Trên khoảng 200 dòng là dấu hiệu nên tách.
- Một component lo một việc. Tách theo vai trò:
  - **Trang** (`pages/x/index.tsx`): lấy dữ liệu, giữ state, gọi service.
  - **Component hiển thị**: nhận dữ liệu qua props, báo sự kiện ra ngoài qua `onXxx`, không tự gọi API.
- Logic dài (lọc, tính tổng tiền giỏ hàng) tách thành custom hook hoặc hàm trong `utils/`.

## Style

Thứ tự ưu tiên:

1. Class Tailwind.
2. Token của AntD qua `ConfigProvider` (đổi màu, bo góc, padding cho cả một nhóm component). `PinInputModal` có ví dụ.
3. File `<ten>.style.css` cạnh component, khi phải ghi đè sâu vào AntD.

Hạn chế dấu `!` (important) của Tailwind. `PinInputModal` hiện dùng rất nhiều `!` để đè style của `Button`; cách sạch hơn là đặt token cho `Button` trong `ConfigProvider`.

## Truy cập (accessibility) tối thiểu

- Thứ bấm được thì dùng `<button>` hoặc `Button` của AntD, không dùng `<div onClick>`.
- Ảnh có `alt`. Ô nhập có nhãn (`Form.Item label=...`).
- Không chỉ dùng màu để báo trạng thái: thẻ trạng thái phải có chữ.

## Hiệu năng

- Không bọc `memo`, `useMemo`, `useCallback` theo thói quen. Chỉ dùng khi thấy chậm thật, hoặc khi truyền hàm/mảng vào component con đã bọc `memo`.
- Danh sách dài (hàng nghìn dòng) dùng phân trang server, đừng tải hết về rồi lọc trên trình duyệt.

## Mẫu component mới

```tsx
interface ProductStatusTagProps {
  isActive: boolean
}

const ProductStatusTag = ({ isActive }: ProductStatusTagProps) => {
  return (
    <span className={isActive ? 'text-green-600' : 'text-gray-400'}>{isActive ? 'Đang bán' : 'Ngừng bán'}</span>
  )
}

export default ProductStatusTag
```
