# 04. Quy ước giao diện: Ant Design + Tailwind

## Phân vai rõ ràng

| Dùng | Cho việc |
|---|---|
| **Ant Design** | Thành phần có hành vi: `Table`, `Form`, `Modal`, `Select`, `DatePicker`, `Button`, `notification` |
| **Tailwind** | Bố cục và khoảng cách: flex, grid, padding, margin, chiều rộng, responsive |
| **CSS file riêng** | Chỉ khi phải ghi đè sâu vào AntD; đặt cạnh component với tên `<ten>.style.css` |

Không tự viết lại component mà AntD đã có. Không dùng Tailwind để vẽ lại cái `Button` của AntD.

## Tailwind v4

Dự án dùng Tailwind **v4** qua plugin Vite (`@tailwindcss/vite`), **không có** `tailwind.config.js` kiểu v3. Cấu hình theme đặt bằng CSS trong `src/app/styles/index.css`:

```css
@import 'tailwindcss';

@theme {
  --color-primary: #1677ff;
}
```

`prettier-plugin-tailwindcss` tự sắp xếp thứ tự class. Đừng sắp tay rồi thắc mắc vì sao bị đổi.

## Quy ước viết class

```tsx
// Đúng: gọn, để Prettier sắp xếp
<div className='flex items-center justify-between gap-4 px-6 py-4'>

// Sai: style inline cho layout
<div style={{ display: 'flex', padding: 16 }}>
```

Khi chuỗi class quá dài (> 120 ký tự), tách thành biến hoặc chia nhỏ component.

## Form

Dùng `react-hook-form` cho trạng thái và validate, AntD cho phần hiển thị. Không dùng `Form` của AntD làm nơi giữ state song song với react-hook-form — chọn một.

Quy tắc:

- Validate ở FE để phản hồi nhanh; **backend vẫn validate lại**, đừng tin FE.
- Thông báo lỗi tiếng Việt, đặt ngay dưới ô nhập.
- Nút submit phải `disabled` trong lúc đang gửi để tránh double-submit.
- Trường tiền tệ, số lượng: chặn ký tự không hợp lệ ngay khi nhập.

## Bảng dữ liệu

- `Table` của AntD, phân trang **phía server** (xem [03](03-api-integration.md)).
- `rowKey` là id thật từ server, không dùng index.
- Cột tiền căn phải, cột ngày định dạng `DD/MM/YYYY`, cột trạng thái dùng `Tag` có màu nhất quán.
- Bảng dài phải có `loading` và trạng thái rỗng có ý nghĩa ("Chưa có sản phẩm nào"), không để trắng.

## Định dạng hiển thị

Dùng hàm chung trong `shared/utils/`, **không format rải rác**:

| Loại | Định dạng | Hàm | Hiện trạng |
|---|---|---|---|
| Tiền | `1.250.000 đ` | `formatCurrency` trong `number.util.ts` | **Chưa có**, cần viết |
| Ngày | `DD/MM/YYYY` | `formatDate` trong `date.util.ts` (dayjs) | Có, truyền định dạng vào |
| Ngày giờ | `DD/MM/YYYY HH:mm` | `formatDate` trong `date.util.ts` | Có |
| Số lượng | phân cách hàng nghìn | `formatNumber` trong `number.util.ts` | Có, nhưng chưa truyền `'vi-VN'` nên kết quả phụ thuộc máy |

Backend trả thời gian dạng ISO-8601. Parse bằng `dayjs`, không dùng `new Date()` tự chế.

## Thông báo và loading

- Thông báo: dùng `useNotificationHook`, không gọi `message`/`notification` của AntD rải rác.
- Loading toàn trang: `LoadingContext` + `useLoadingHook`.
- Loading cục bộ (nút, bảng): dùng prop `loading` của chính component đó, đừng che cả màn hình.
- Thao tác xoá hoặc không hoàn tác được: bắt buộc có `Modal.confirm`.

## Ngôn ngữ và nhất quán

- Toàn bộ chữ hiển thị là **tiếng Việt có dấu**.
- Thuật ngữ thống nhất toàn hệ thống: "Nhà cung cấp", "Đơn mua hàng", "Kiểm kê", "Hoá đơn", "Phiếu nghỉ phép".
- Nút hành động dùng động từ: "Lưu", "Thêm mới", "Cập nhật", "Xoá", "Huỷ".

## Responsive

Ưu tiên desktop (phần mềm quản lý dùng trên máy tính), nhưng không được vỡ layout dưới 1280px. Dùng breakpoint của Tailwind (`sm` 640, `md` 768, `lg` 1024, `xl` 1280).
