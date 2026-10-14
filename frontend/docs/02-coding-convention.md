# 02. Quy ước code TypeScript + React

Cấu hình là nguồn chân lý: `.prettierrc`, `eslint.config.js`, `tsconfig.app.json`. Tài liệu này giải thích và bổ sung những gì công cụ không tự bắt được.

## Định dạng (Prettier đã chốt, đừng tranh luận lại)

| Thiết lập | Giá trị |
|---|---|
| Dấu chấm phẩy | **không** (`semi: false`) |
| Nháy | nháy đơn, kể cả trong JSX |
| Độ rộng dòng | 120 |
| Thụt lề | 2 dấu cách |
| Dấu phẩy cuối | không |
| Dấu ngoặc arrow function | luôn có (`(x) => x`) |

Cài extension Prettier và bật format-on-save. Không format lại file người khác trong PR của mình: diff nhiễu sẽ che mất thay đổi thật.

## TypeScript

`strict`, `noUnusedLocals`, `noUnusedParameters`, `noFallthroughCasesInSwitch` đang bật.

- **Không dùng `any`.** Chưa biết kiểu thì dùng `unknown` rồi thu hẹp.
- **Không `@ts-ignore`.** Cần thật thì `@ts-expect-error` kèm một dòng giải thích vì sao.
- **Hạn chế `!`** (non-null assertion). Ngoại lệ đã chấp nhận: `document.getElementById('root')!` ở `app/index.tsx`.
- `verbatimModuleSyntax` đang bật nên **phải tách import kiểu**:

```ts
// Đúng
import type { RouteObject } from 'react-router-dom'
import { useState } from 'react'

// Sai: sẽ lỗi biên dịch
import { RouteObject } from 'react-router-dom'
```

- Ưu tiên `interface` cho hình dạng đối tượng, `type` cho union và kiểu dẫn xuất.
- Export kiểu theo lối `export type { A, B }` ở cuối file, giống `shared/types/*.type.ts` hiện có.

## React

- Chỉ dùng function component. Không viết class component mới.
- Một file một component được export. Component con chỉ dùng nội bộ thì để cùng file, không export.
- Thứ tự trong component: hook → state dẫn xuất → side effect → handler → `return`.

```tsx
function ProductTable({ categoryId }: ProductTableProps) {
  const [products, setProducts] = useState<Product[]>([])
  const { showLoading, hideLoading } = useLoadingHook()

  useEffect(() => {
    // ...
  }, [categoryId])

  const handleDelete = (id: number) => {
    // ...
  }

  return <Table dataSource={products} />
}
```

- **Props phải có kiểu tường minh**, đặt tên `<Component>Props`, khai báo ngay trên component.
- `key` trong danh sách dùng id thật từ server, **không dùng index**.
- Mọi `useEffect` phải khai báo đủ dependency. Không tắt cảnh báo `react-hooks/exhaustive-deps` để cho qua.
- Hàm thuần (format tiền, format ngày) để ở `shared/utils/`, không viết lại trong từng component.

## Xử lý bất đồng bộ

- Dùng `async/await`, không chuỗi `.then()`.
- Mọi lời gọi API phải có `try/catch/finally`; `finally` để tắt loading.
- Không nuốt lỗi im lặng. Bắt được lỗi thì phải hiện thông báo cho người dùng (xem [03](03-api-integration.md)).

## Những thứ cấm

| Cấm | Vì sao | Thay bằng |
|---|---|---|
| `console.log` còn sót trong PR | rác log production | xoá, hoặc dùng `console.error` cho lỗi thật |
| `axios` gọi thẳng trong component | mất interceptor, mất token | `http` service |
| URL backend hardcode | không đổi được theo môi trường | biến `VITE_*` |
| Style inline cho layout | khó bảo trì, lệch design | class Tailwind |
| Sửa trực tiếp DOM (`document.querySelector`) | xung đột với React | state và ref |
| `any`, `@ts-ignore`, `!` tuỳ tiện | mất toàn bộ lợi ích của TS | thu hẹp kiểu đúng cách |

## Bình luận

Viết tiếng Việt có dấu, giải thích **vì sao** chứ không mô tả lại code.

```ts
// Đúng: backend trả về phút, UI hiển thị theo giờ
const hours = minutes / 60

// Vô nghĩa: chia minutes cho 60
const hours = minutes / 60
```
