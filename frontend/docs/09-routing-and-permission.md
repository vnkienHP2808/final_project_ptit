# 09. Định tuyến và phân quyền

## Khai báo route

Tất cả route nằm trong `src/app/router.tsx`, dạng mảng `RouteObject[]` của react-router-dom 6.

Cấu trúc nên theo:

```tsx
const router: RouteObject[] = [
  // Trang công khai
  { path: '/login', element: <LoginPage /> },

  // Trang cần đăng nhập: bọc chung một layout
  {
    path: '/',
    element: (
      <ProtectedRoute>
        <MainLayout />
      </ProtectedRoute>
    ),
    children: [
      { index: true, element: <DashboardPage /> },
      { path: 'products', element: <ProductListPage /> },
      { path: 'products/:id', element: <ProductDetailPage /> },
      {
        path: 'employees',
        element: (
          <ProtectedRoute roles={['ADMIN', 'OWNER']}>
            <EmployeeListPage />
          </ProtectedRoute>
        )
      }
    ]
  },

  { path: '/403', element: <ForbiddenPage /> },
  { path: '*', element: <NotFoundPage /> }
]
```

`MainLayout` chứa header, menu bên và `<Outlet />` để hiển thị trang con.

## Đặt tên đường dẫn

- `kebab-case`, danh từ số nhiều, **trùng với tên tài nguyên ở backend** để dễ dò: trang `/purchase-orders` gọi API `/api/purchase-orders`.
- Chi tiết: `/products/:id`. Tạo mới: `/products/new`. Sửa: `/products/:id/edit`.
- Không đưa động từ vào đường dẫn (`/create-product` là sai).
- Bộ lọc, trang hiện tại, từ khoá tìm kiếm để trên query string (`/products?page=2&search=ao`), để người dùng copy link vẫn ra đúng màn hình.

## Tải trang theo nhu cầu

Khi số màn hình nhiều lên, tải từng trang khi người dùng vào trang đó để bundle đầu nhỏ lại:

```tsx
{
  path: 'products',
  lazy: () => import('./pages/product-list').then((m) => ({ Component: m.default }))
}
```

## Chặn route (ProtectedRoute)

Mẫu đúng:

```tsx
import { Navigate, useLocation } from 'react-router-dom'
import type { ReactNode } from 'react'
import type { RoleCode } from '@/shared/types/auth.type'
import useAuthenHook from '@/shared/hook/useAuthenHook'

interface ProtectedRouteProps {
  children: ReactNode
  roles?: RoleCode[]
}

const ProtectedRoute = ({ children, roles }: ProtectedRouteProps) => {
  const { user } = useAuthenHook()
  const location = useLocation()

  if (!user) return <Navigate to='/login' replace state={{ from: location }} />
  if (roles && !roles.some((r) => user.roles.includes(r))) return <Navigate to='/403' replace />

  return <>{children}</>
}
```

Ba điểm phải đúng:

1. **Chuyển trang bằng `<Navigate />`, không gọi `navigate()` trong lúc render.** Gọi trong lúc render làm React cảnh báo, và trang vẫn hiện ra một nhịp trước khi chuyển.
2. **Lưu trang đang muốn vào** (`state.from`) để đăng nhập xong thì quay lại đúng chỗ.
3. **Kiểm tra vai trò**, không chỉ kiểm tra đã đăng nhập.

> **Lỗi hiện có:** `src/shared/components/protected-routes/index.tsx` viết `const isLogin = useAuthenHook()`. Hàm này trả về object `{ isLogin }`, mà object thì luôn được coi là "đúng", nên `!isLogin` luôn sai và **route không bao giờ chặn ai**. Component còn gọi `navigate('/')` ngay trong lúc render, và tên đang gõ nhầm là `ProtectedRotes`. Viết lại theo mẫu trên khi làm màn hình đăng nhập.

## Vai trò

Lấy từ bảng `roles` trong `db/init.sql`:

| Mã | Tên |
|---|---|
| `ADMIN` | Quản trị viên |
| `OWNER` | Chủ doanh nghiệp |
| `WAREHOUSE_STAFF` | Nhân viên kho |
| `SALES_STAFF` | Nhân viên bán hàng |
| `ACCOUNTANT` | Kế toán |

## Backend đang cho phép ai gọi API nào

Tổng hợp từ `@PreAuthorize` trong các controller ở nhánh `dev`. Mọi API ngoài `/api/auth/**` và `/api/webhooks/**` đều **bắt buộc đăng nhập** (`SecurityConfig`).

| API | Ai gọi được |
|---|---|
| `/api/auth` | Ai cũng gọi được `login`, `refresh`; `logout` và `change-password` cần đăng nhập |
| `/api/attendances`, `/api/company`, `/api/employees`, `/api/invoices`, `/api/products`, `/api/stocktakes`, `/api/tax-categories`, `/api/work-shifts`, `/api/admin/users` | Chỉ `ADMIN`, `OWNER` |
| `/api/customers` | 5/6 endpoint chỉ `ADMIN`, `OWNER`; còn lại chỉ cần đăng nhập |
| `/api/leave-requests` | 5/7 endpoint chỉ `ADMIN`, `OWNER`; 2 endpoint cho mọi người đã đăng nhập (nhân viên gửi và xem đơn của mình) |
| `/api/purchase-orders` | 2/3 endpoint chỉ `ADMIN`, `OWNER`; còn lại chỉ cần đăng nhập |
| `/api/suppliers`, `/api/variants` | Chỉ cần đăng nhập |

Nghĩa là **hiện tại ba vai trò nhân viên gần như chưa dùng được màn hình nào**, ngoài đơn nghỉ phép và vài màn hình chỉ cần đăng nhập. Khi backend mở thêm quyền, cập nhật bảng này cùng cấu hình menu.

**Backend là nơi chặn thật.** FE ẩn nút hay ẩn menu chỉ để giao diện gọn hơn, không phải cơ chế bảo mật. Người dùng vẫn gọi thẳng API được.

## Một nguồn cấu hình cho cả route và menu

Không khai báo danh sách vai trò ở hai nơi (router và menu) rồi tự giữ cho khớp. Đặt ở một nơi duy nhất:

```ts
// src/shared/constants/menu.constant.ts
import type { RoleCode } from '@/shared/types/auth.type'

interface MenuItemConfig {
  path: string
  label: string
  roles?: RoleCode[] // bỏ trống = mọi người đã đăng nhập
}

export const MENU_ITEMS: MenuItemConfig[] = [
  { path: '/products', label: 'Sản phẩm', roles: ['ADMIN', 'OWNER'] },
  { path: '/leave-requests', label: 'Đơn nghỉ phép' }
]
```

Menu lọc theo `roles`; router dùng cùng `roles` đó cho `ProtectedRoute`.

## 401 và 403

| Mã | Nghĩa | FE xử lý |
|---|---|---|
| `401` | Chưa đăng nhập hoặc token hết hạn | Interceptor thử `refresh` một lần; thất bại thì về `/login` |
| `403` | Đã đăng nhập nhưng không đủ quyền | Thông báo "Bạn không có quyền thực hiện thao tác này." hoặc chuyển tới `/403`. **Không** đăng xuất người dùng |
