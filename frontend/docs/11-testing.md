# 11. Kiểm thử

## Hiện trạng

- FE **chưa có test tự động** và **chưa cài công cụ test** nào.
- Hiện chỉ có hai lớp kiểm tra tự động: TypeScript (`tsc -b` trong `npm run build`) và ESLint (`npm run lint`).

Phần dưới là **đề xuất**. Thêm thư viện test là thêm dependency, nên phải được nhóm đồng ý trước (quy tắc 5 trong [FE_CONVENTIONS.md](FE_CONVENTIONS.md)).

## Công cụ đề xuất

| Công cụ | Dùng cho | Vì sao chọn |
|---|---|---|
| Vitest | Chạy test | Dùng chung cấu hình với Vite (alias `@`, plugin), không phải cấu hình lại như Jest |
| React Testing Library | Test component | Test theo cách người dùng thao tác (tìm chữ, bấm nút), không phụ thuộc chi tiết bên trong |
| `@testing-library/user-event` | Giả lập gõ phím, bấm chuột | Sát hành vi thật hơn `fireEvent` |
| `@testing-library/jest-dom` | So sánh DOM dễ đọc | `toBeInTheDocument()`, `toBeDisabled()` |
| jsdom | Môi trường DOM giả trong Node | Vitest cần để render component |

## Cài đặt (khi nhóm đã đồng ý)

```bash
npm i -D vitest jsdom @testing-library/react @testing-library/jest-dom @testing-library/user-event
```

Tạo `vitest.config.ts` **riêng**, để không phải sửa `vite.config.ts` dùng chung:

```ts
import { defineConfig, mergeConfig } from 'vitest/config'
import viteConfig from './vite.config'

export default mergeConfig(
  viteConfig,
  defineConfig({
    test: {
      environment: 'jsdom',
      setupFiles: ['./src/test/setup.ts']
    }
  })
)
```

```ts
// src/test/setup.ts
import '@testing-library/jest-dom/vitest'
```

Thêm vào `scripts` trong `package.json`:

```json
"test": "vitest",
"test:run": "vitest run"
```

## Viết test ở đâu, đặt tên thế nào

- File test đặt **cạnh** file được test, đuôi `.test.ts` hoặc `.test.tsx`: `number.util.ts` → `number.util.test.ts`.
- Tên test là câu mô tả hành vi, viết tiếng Việt được: `it('khoá nút Lưu khi đang gửi')`.
- Mỗi test theo ba bước: chuẩn bị dữ liệu → thực hiện → kiểm tra kết quả.
- Mỗi test chạy độc lập, không phụ thuộc thứ tự chạy hay kết quả của test khác.

## Nên test gì trước

Theo thứ tự lợi ích trên công sức:

1. **Hàm thuần trong `utils/`**: format tiền, format ngày, tính tiền giỏ hàng, tính thuế. Dễ viết nhất và sai thì hậu quả lớn.
2. **Service**: kiểm tra gọi đúng URL, đúng tham số (giả lập `http`).
3. **Custom hook** có logic: ví dụ `useAuthenHook` xử lý đăng nhập, đăng xuất.
4. **Luồng quan trọng**: đăng nhập, bán hàng tại quầy (POS), tạo đơn mua hàng.

Không viết snapshot test cho cả trang: sửa một chữ là hỏng test, mà không bắt được lỗi thật.

## Ví dụ

Test hàm thuần:

```ts
// src/shared/utils/cart.util.test.ts
import { describe, expect, it } from 'vitest'
import { calcLineTotal } from './cart.util'

describe('calcLineTotal', () => {
  it('nhân số lượng với đơn giá', () => {
    expect(calcLineTotal(3, 25000)).toBe(75000)
  })

  it('trả về 0 khi số lượng bằng 0', () => {
    expect(calcLineTotal(0, 25000)).toBe(0)
  })
})
```

Test component:

```tsx
// src/app/pages/product-list/components/product-status-tag/index.test.tsx
import { describe, expect, it } from 'vitest'
import { render, screen } from '@testing-library/react'
import ProductStatusTag from '.'

describe('ProductStatusTag', () => {
  it('hiện "Đang bán" khi sản phẩm đang hoạt động', () => {
    render(<ProductStatusTag isActive />)
    expect(screen.getByText('Đang bán')).toBeInTheDocument()
  })
})
```

## Lưu ý về định dạng số

`formatNumber` trong `number.util.ts` hiện gọi `value.toLocaleString()` **không truyền ngôn ngữ**, nên kết quả phụ thuộc cài đặt máy: máy tiếng Việt ra `1.250.000`, máy tiếng Anh ra `1,250,000`. Test cho hàm này sẽ đúng trên máy này nhưng sai trên máy khác. Cần truyền `'vi-VN'` trước khi viết test.

## Kiểm tra thủ công trước khi mở PR

Khi chưa có test tự động, tự bấm qua những trường hợp sau:

- [ ] Đăng nhập bằng `OWNER` và một vai trò nhân viên: menu, nút hiện đúng theo quyền
- [ ] Danh sách rỗng hiện thông báo, không để trắng trang
- [ ] Tắt backend rồi thao tác: hiện thông báo lỗi tiếng Việt, không treo màn hình loading
- [ ] Nhập sai dữ liệu form: hiện lỗi dưới ô nhập
- [ ] Bấm nút Lưu hai lần liên tiếp: chỉ tạo một bản ghi
- [ ] Chuyển trang ở bảng: số trang và số bản ghi đúng
- [ ] Màn hình rộng 1280px không vỡ layout
