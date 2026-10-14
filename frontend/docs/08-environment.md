# 08. Môi trường và cách chạy

## Yêu cầu

- Node.js 18 trở lên (khuyến nghị 20 LTS)
- npm
- Backend Spring Boot chạy ở `localhost:8080` (hoặc qua `docker compose up` ở thư mục gốc repo)

## Chạy lần đầu

```bash
cd frontend
npm install
cp .env.example .env     # rồi điền giá trị
npm run dev              # mở http://localhost:3000
```

## Script

| Lệnh | Việc |
|---|---|
| `npm run dev` | Dev server, cổng 3000, hot reload |
| `npm run build` | `tsc -b` rồi build production vào `dist/` |
| `npm run preview` | Xem thử bản đã build |
| `npm run lint` | ESLint toàn bộ |

> README cũ của base template nhắc `npm run prod` — **script này không tồn tại**.

## Biến môi trường

Vite chỉ expose biến có tiền tố `VITE_` ra client. Biến không có tiền tố này sẽ **không** đọc được bằng `import.meta.env`.

| Biến | Bắt buộc | Ví dụ | Ghi chú |
|---|---|---|---|
| `VITE_BACKEND_URL` | có | `http://localhost:8080/api` | Tiền tố là `/api`, không phải `/api/v1` |

Cách dùng:

```ts
const baseURL = import.meta.env.VITE_BACKEND_URL
```

### Quy tắc bí mật

**Mọi biến `VITE_*` đều nằm trong bundle và người dùng cuối đọc được.** Không bao giờ đặt mật khẩu, khoá API, chuỗi kết nối vào đó. Bí mật thuộc về backend.

Hiện trạng cần xử lý:

- `frontend/.env` từng bị commit trong commit `init` (`6edd8cc`), kèm `MQTT_USERNAME` và `MQTT_PASSWORD` thật của một tài khoản HiveMQ do base template mang theo. Nhánh `Hotfix/FE_env` đã ngừng track file này (`git rm --cached`), nhưng **mật khẩu vẫn nằm trong lịch sử git trên GitHub**. Việc còn lại: đổi mật khẩu hoặc xoá tài khoản HiveMQ đó. Viết lại lịch sử git chỉ cần khi không đổi được mật khẩu, vì cả nhóm sẽ phải clone lại.
- Dự án **không dùng MQTT** ở đâu cả, cả FE lẫn backend. Các biến `MQTT_*` và gói `mqtt` có thể bỏ.
- Sau khi nhánh này được merge vào `dev`, lần `git pull` tiếp theo sẽ **xoá `frontend/.env` trên máy mỗi người** (vì file không còn được track). Đó là bình thường: tạo lại từ mẫu.
- Mẫu biến môi trường nằm ở `.env.example`:

```bash
# frontend/.env.example
VITE_BACKEND_URL=http://localhost:8080/api
```

`frontend/.env` có trong `.gitignore` ở thư mục gốc. Không bao giờ commit file này; nếu `git status` hiện nó, dừng lại và kiểm tra.

## Cổng đang dùng trong hệ thống

| Dịch vụ | Cổng |
|---|---|
| Frontend (dev) | 3000 |
| Backend Spring Boot | 8080 |
| PostgreSQL | 5433 |
| Redis | 6379 |
| MinIO (API / Console) | 9000 / 9001 |

Nếu cổng 3000 bị chiếm, đổi trong `vite.config.ts` và báo cả nhóm, đừng sửa im lặng.

## Build production

```bash
npm run build
```

Kết quả nằm ở `frontend/dist/`, là file tĩnh. `dist/` bị git ignore.

Khi build, Vite đọc `.env.production` nếu có. Nhớ đặt `VITE_BACKEND_URL` trỏ đúng máy chủ thật, không để `localhost`.

Dịch vụ `frontend` trong `docker-compose.yml` ở thư mục gốc hiện **đang bị comment**, sẽ bật khi FE có Dockerfile.
