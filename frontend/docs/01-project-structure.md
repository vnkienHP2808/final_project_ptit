# 01. Cấu trúc thư mục và quy tắc đặt tên

## Cây thư mục

```
frontend/
├── src/
│   ├── app/                      # Phần riêng của ứng dụng này
│   │   ├── index.tsx             # Điểm vào: mount React, bọc provider toàn cục
│   │   ├── router.tsx            # Khai báo route (RouteObject[])
│   │   ├── layout/               # Khung trang dùng lại
│   │   │   ├── header/
│   │   │   └── footer/
│   │   ├── pages/                # Mỗi màn hình một thư mục
│   │   │   ├── home/
│   │   │   └── not-found/
│   │   └── styles/
│   │       └── index.css         # CSS toàn cục + import Tailwind
│   ├── assets/                   # Tài nguyên tĩnh
│   │   ├── fonts/
│   │   └── images/
│   ├── shared/                   # Dùng chung, không phụ thuộc vào màn hình cụ thể
│   │   ├── components/           # Component tái sử dụng
│   │   ├── context/              # React Context toàn cục
│   │   ├── hook/                 # Custom hook dùng chung
│   │   ├── services/             # http, storage, tích hợp ngoài
│   │   ├── types/                # Kiểu TypeScript dùng chung
│   │   └── utils/                # Hàm thuần, không phụ thuộc React
│   └── vite-env.d.ts
├── docs/                         # Tài liệu quy ước, bắt đầu từ FE_CONVENTIONS.md
└── <các file cấu hình>
```

> Tên thư mục là `context/` và `hook/` (số ít). README của base template ghi `contexts/`, `hooks/` là **sai**, đừng tạo thêm thư mục trùng nghĩa.

## Ranh giới `app/` và `shared/`

| | `app/` | `shared/` |
|---|---|---|
| Nội dung | Màn hình, route, layout của riêng dự án | Mảnh ghép dùng lại được ở bất kỳ màn hình nào |
| Được phép import | `shared/` | Chỉ `shared/` khác |
| Cấm | — | **Không import ngược từ `app/`** |

Quy tắc một chiều này giữ cho `shared/` luôn tách rời được. Nếu một component trong `shared/` cần biết về nghiệp vụ cụ thể, nó thuộc về `app/`.

## Quy tắc đặt tên

| Đối tượng | Quy ước | Ví dụ |
|---|---|---|
| Thư mục | `kebab-case` | `purchase-order/`, `pin-modal/` |
| File component | `index.tsx` trong thư mục của nó | `pages/home/index.tsx` |
| File CSS riêng | `<ten>.style.css` | `check-box.style.css` |
| Service | `<ten>.service.ts` | `http.service.ts` |
| Kiểu | `<mien>.type.ts` | `auth.type.ts` |
| Tiện ích | `<mien>.util.ts` | `date.util.ts` |
| Hằng số | `<mien>.constant.ts` | `role.constant.ts` |
| Custom hook | `use<Ten>Hook.ts` | `useLoadingHook.ts` |
| Component (React) | `PascalCase` | `function ProductTable()` |
| Biến, hàm | `camelCase` | `formatCurrency` |
| Hằng số | `UPPER_SNAKE_CASE` | `HTTP_STATUS` |

## Thêm một màn hình mới

1. Tạo `src/app/pages/<ten-man-hinh>/index.tsx`, export default component.
2. Khai báo route trong `src/app/router.tsx`.
3. Kiểu riêng của màn hình đặt cạnh nó; chỉ đưa lên `shared/types/` khi có từ hai nơi dùng.
4. Gọi API qua service, không gọi `axios` trực tiếp trong component.

## Import và alias

Alias `@` trỏ tới `src/` (khai báo ở `vite.config.ts` và `tsconfig`).

```ts
// Đúng
import http from '@/shared/services/http.service'

// Sai: đường dẫn tương đối nhiều cấp
import http from '../../../shared/services/http.service'
```

Đường dẫn tương đối chỉ dùng trong cùng một thư mục (`./index.tsx`, `./x.style.css`).
