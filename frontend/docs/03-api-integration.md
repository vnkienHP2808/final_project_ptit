# 03. Tích hợp API với Spring Boot

## Quy tắc nền

- Mọi lời gọi mạng đi qua `src/shared/services/http.service.ts`. Không `import axios` ở nơi khác.
- Mỗi miền nghiệp vụ có một file service riêng: `product.service.ts`, `invoice.service.ts`, ...
- Component **không** tự ghép URL. Component gọi service, service gọi `http`.
- FE **không gọi AI Service**. Các tính năng AI đi qua endpoint của Spring Boot.

## Tra cứu API

Khi backend đang chạy, xem toàn bộ API tại Swagger UI: `http://localhost:8080/swagger-ui.html`. Kiểu dữ liệu chính xác nằm trong `backend/.../dto/`; khi hai nơi nói khác nhau, tin code backend.

## Hợp đồng dữ liệu (theo backend thật)

Backend trả về `ApiResponse<T>`:

```ts
interface ApiResponse<T> {
  code: number      // 200, 201, ...
  message: string   // thông báo tiếng Việt, dùng được để hiện toast
  data: T
}
```

Các kiểu `ApiResponse`, `ErrorResponse`, `SpringPage` đã khai báo sẵn trong `src/shared/types/http.type.ts`. Import từ đó, không khai báo lại.

Khi lỗi, backend trả `ErrorResponse` kèm HTTP status tương ứng:

```ts
interface ErrorResponse {
  code: string       // mã nghiệp vụ, ví dụ 'ACCOUNT_LOCKED'
  status: number     // 400, 403, ...
  message: string    // thông báo tiếng Việt
  timestamp: string  // ISO-8601
}
```

Phân trang dùng `Page<T>` của Spring Data:

```ts
interface SpringPage<T> {
  content: T[]
  totalElements: number
  totalPages: number
  number: number       // trang hiện tại, bắt đầu từ 0
  size: number
  first: boolean
  last: boolean
}
```

Tham số phân trang: `page` (từ 0), `size` (1–100, mặc định 10). **Ant Design `Table` đánh số trang từ 1**, phải trừ 1 khi gửi lên.

## Tiền tố đường dẫn

Tiền tố là `/api`, **không phải** `/api/v1` như comment cũ trong `http.service.ts`.

```
VITE_BACKEND_URL=http://localhost:8080/api
```

| Miền | Đường dẫn |
|---|---|
| Xác thực | `/auth` |
| Sản phẩm | `/products`, `/variants` |
| Khách hàng | `/customers` |
| Nhà cung cấp | `/suppliers` |
| Hoá đơn | `/invoices` |
| Đơn mua | `/purchase-orders` |
| Kiểm kê | `/stocktakes` |
| Nhân sự | `/employees`, `/attendances`, `/leave-requests`, `/work-shifts` |
| Thuế | `/tax-categories` |
| Quản trị | `/admin/users` |

## Xác thực

`POST /auth/login` trả về:

```ts
interface LoginResponse {
  accessToken: string
  refreshToken: string
  tokenType: string      // 'Bearer'
  expiresIn: number
  userId: number
  username: string
  fullName: string
  phone: string
  email: string
  roles: string[]        // ['OWNER'], ['SALES_STAFF'], ...
}
```

Kiểu này và các kiểu request/response khác của `/auth` nằm trong `src/shared/types/auth.type.ts`.

Các endpoint khác: `POST /auth/logout`, `POST /auth/refresh` (trả `{ accessToken, refreshToken }`), `POST /auth/change-password`.

Quy tắc:

- Token lưu qua `storage.service.ts`, không rải `localStorage` khắp nơi.
- Request interceptor gắn `Authorization: Bearer <accessToken>` (phần này trong `http.service.ts` **đang bị comment**, cần bật).
- Response interceptor gặp `401` thì thử `refresh` một lần; thất bại thì xoá token và đưa về trang đăng nhập.
- **Không** gọi `refresh` song song nhiều lần: dùng một promise dùng chung để các request đang chờ cùng đợi.

## Phân quyền

Mã vai trò lấy từ bảng `roles`: `ADMIN`, `OWNER`, `WAREHOUSE_STAFF`, `SALES_STAFF`, `ACCOUNTANT`.

Backend là nơi chặn thật (`@PreAuthorize`). FE ẩn/hiện chỉ để trải nghiệm tốt hơn — **không bao giờ coi việc ẩn nút là bảo mật**.

## Mẫu một service

```ts
import http from '@/shared/services/http.service'
import type { ApiResponse, SpringPage } from '@/shared/types/http.type'
import type { Product, CreateProductRequest } from '@/shared/types/product.type'

const productService = {
  getList: (page: number, size: number, search?: string) =>
    http.get<ApiResponse<SpringPage<Product>>>('/products', { params: { page, size, search } }),

  create: (payload: CreateProductRequest) => http.post<ApiResponse<Product>>('/products', payload)
}

export default productService
```

Dùng trong component:

```tsx
const handleSubmit = async (values: CreateProductRequest) => {
  try {
    showLoading()
    const res = await productService.create(values)
    notify.success(res.data.message)
  } catch (error) {
    notify.error(getErrorMessage(error))
  } finally {
    hideLoading()
  }
}
```

## Xử lý lỗi

Viết một hàm dùng chung trong `shared/utils/error.util.ts`:

- Có `error.response?.data?.message` thì hiện đúng thông báo đó (backend đã viết tiếng Việt).
- `401` đã do interceptor lo, không hiện toast trùng.
- `403`: "Bạn không có quyền thực hiện thao tác này."
- Không có `response` (mất mạng, timeout): "Không kết nối được máy chủ. Vui lòng thử lại."
- Còn lại: "Có lỗi xảy ra. Vui lòng thử lại."

Không bao giờ hiện nguyên object lỗi hay stack trace cho người dùng.
