# 12. Triển khai

## Hiện trạng

- `npm run build` tạo ra thư mục `dist/` chỉ gồm file tĩnh (HTML, JS, CSS).
- FE **chưa có** `Dockerfile` và cấu hình nginx.
- Dịch vụ `frontend` trong `docker-compose.yml` ở thư mục gốc **đang bị comment**, chờ FE có Dockerfile.

Các file mẫu dưới đây chưa được tạo trong repo. Tạo chúng là một việc riêng, cần nhóm thống nhất.

## Điều quan trọng nhất: biến môi trường bị "đóng gói" lúc build

Vite **thay giá trị `VITE_*` vào code ngay lúc build**. Sau khi build:

- Đổi `.env` **không có tác dụng**, phải build lại.
- Mọi giá trị `VITE_*` nằm trong file JS gửi về trình duyệt, ai cũng đọc được. Không đặt bí mật vào đó.

## Cách chạy khuyến nghị: nginx phục vụ FE và chuyển tiếp `/api`

```
Trình duyệt ──► nginx (cổng 80)
                 ├── /           → file tĩnh trong dist/
                 └── /api/...    → chuyển tiếp tới backend:8080
```

Lợi ích:

- FE và API **cùng một địa chỉ**, nên không vướng CORS. Hiện backend chỉ cho phép CORS từ `http://localhost:3000` và `http://localhost:5173` (`SecurityConfig`). Nếu FE chạy ở địa chỉ khác mà không qua nginx, backend phải thêm địa chỉ đó.
- Build FE với `VITE_BACKEND_URL=/api`, chạy ở máy nào cũng đúng, không phải build lại khi đổi tên miền.

## File mẫu

`frontend/Dockerfile`: build bằng Node, chạy bằng nginx.

```dockerfile
FROM node:20-alpine AS build
WORKDIR /app
COPY package.json package-lock.json ./
RUN npm ci
COPY . .
ARG VITE_BACKEND_URL=/api
ENV VITE_BACKEND_URL=$VITE_BACKEND_URL
RUN npm run build

FROM nginx:1.27-alpine
COPY nginx.conf /etc/nginx/conf.d/default.conf
COPY --from=build /app/dist /usr/share/nginx/html
EXPOSE 80
```

`frontend/.dockerignore`: không đưa rác và bí mật vào image.

```
node_modules
dist
.env
.env.*
!.env.example
```

`frontend/nginx.conf`:

```nginx
server {
  listen 80;
  root /usr/share/nginx/html;
  index index.html;

  # Chuyển tiếp API sang backend (tên dịch vụ trong docker-compose)
  location /api/ {
    proxy_pass http://backend:8080;
    proxy_set_header Host $host;
    proxy_set_header X-Real-IP $remote_addr;
    proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
    proxy_set_header X-Forwarded-Proto $scheme;
  }

  # File JS/CSS có mã băm trong tên, cache lâu được
  location /assets/ {
    expires 1y;
    add_header Cache-Control "public, immutable";
  }

  # Mọi đường dẫn khác trả về index.html để React Router xử lý
  location / {
    try_files $uri /index.html;
    add_header Cache-Control "no-cache";
  }
}
```

Dòng `try_files $uri /index.html` là bắt buộc. Thiếu nó, người dùng tải lại trang ở `/products` sẽ gặp lỗi 404 của nginx, vì trên đĩa không có file `products`.

Bật dịch vụ trong `docker-compose.yml` ở thư mục gốc:

```yaml
  frontend:
    build:
      context: ./frontend
      dockerfile: Dockerfile
      args:
        VITE_BACKEND_URL: /api
    container_name: smallbiz-frontend
    restart: unless-stopped
    depends_on:
      - backend
    ports:
      - "3000:80"
```

## Trước khi đưa lên môi trường thật

- [ ] `npm run lint` và `npm run build` qua
- [ ] `VITE_BACKEND_URL` đúng cho môi trường đó (dùng `/api` nếu chạy sau nginx)
- [ ] `index.html` đã đổi `lang="en"` thành `lang="vi"`, đổi tiêu đề `Vite + React + TS` và icon `vite.svg` của template thành tên và logo của dự án
- [ ] Không còn `console.log`
- [ ] Mở thử, tải lại trang ở một đường dẫn con (ví dụ `/products`): không bị 404
- [ ] Đăng nhập, gọi được API, không lỗi CORS trong console trình duyệt
