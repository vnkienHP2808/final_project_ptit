# Hướng dẫn tham gia phát triển Frontend

Dành cho thành viên mới bắt đầu làm phần FE. Làm theo thứ tự dưới đây.

## 1. Dựng môi trường

Cần có: Node.js 18 trở lên (khuyến nghị 20), npm, Git, Docker Desktop (để chạy backend và database).

```bash
git clone https://github.com/vnkienHP2808/final_project_ptit.git
cd final_project_ptit
git switch dev

# Chạy database, Redis, MinIO và backend
docker compose up -d

# Chạy FE
cd frontend
npm install
cp .env.example .env
npm run dev
```

Mở http://localhost:3000. Chi tiết về biến môi trường và cổng: [08-environment.md](08-environment.md).

## 2. Đọc tài liệu

1. [FE_CONVENTIONS.md](FE_CONVENTIONS.md): quy tắc bắt buộc và tóm tắt mọi quy ước. **Bắt buộc đọc.**
2. [01-project-structure.md](01-project-structure.md): biết file nào nằm ở đâu.
3. [03-api-integration.md](03-api-integration.md): cách gọi API backend.
4. Các file còn lại đọc khi cần, mục lục ở [00-index.md](00-index.md).

## 3. Tra cứu API

Khi backend đang chạy, xem danh sách API và thử gọi trực tiếp tại **Swagger UI**:

```
http://localhost:8080/swagger-ui.html
```

Kiểu dữ liệu chính xác nằm trong `backend/src/main/java/com/smallbizmanager/backend/dto/`. Khi Swagger và code backend nói khác nhau, tin code backend.

Tài khoản thử được tạo sẵn trong `db/init.sql`. Hỏi nhóm backend để lấy mật khẩu, không ghi mật khẩu vào tài liệu hay code.

## 4. Nhận việc

- Mỗi việc ứng với một use case (UC) trong tài liệu đặc tả của đồ án.
- Báo trong nhóm trước khi bắt đầu, tránh hai người làm cùng một màn hình.
- Xem bảng phân quyền ở [09-routing-and-permission.md](09-routing-and-permission.md) để biết màn hình đó dành cho vai trò nào và backend đã có API chưa.

## 5. Làm việc

```bash
git switch dev
git pull
git switch -c feature/<ten-man-hinh>-uc<so>
```

Trong lúc làm:

- Tuân theo [02-coding-convention.md](02-coding-convention.md) và [04-ui-guideline.md](04-ui-guideline.md).
- Commit nhỏ, mỗi commit một việc, theo mẫu ở [06-git-workflow.md](06-git-workflow.md).
- Chỉ stage file trong `frontend/`. Không dùng `git add .`.

## 6. Mở Pull Request

1. Đi hết [07-code-review-checklist.md](07-code-review-checklist.md).
2. Gộp nhánh `dev` mới nhất vào nhánh của mình và xử lý xung đột:

   ```bash
   git fetch origin
   git merge origin/dev
   npm run lint
   npm run build
   ```

3. Push và mở PR vào `dev`. Mô tả PR theo mẫu ở [06-git-workflow.md](06-git-workflow.md#pull-request), kèm ảnh chụp màn hình.
4. Ghi thay đổi đáng chú ý vào [CHANGELOG.md](CHANGELOG.md), mục "Chưa phát hành".

## 7. Review và merge

- Cần ít nhất một người review đồng ý.
- Trả lời từng góp ý: sửa theo, hoặc giải thích vì sao giữ nguyên.
- Sau khi merge, xoá nhánh trên GitHub và quay về `dev`.

## Gặp vướng mắc

- Lỗi kiểu dữ liệu với API: so với DTO trong `backend/`, đừng sửa kiểu cho "chạy được".
- Backend thiếu API hoặc thiếu quyền: báo nhóm backend, đừng tự sửa code backend.
- Muốn thêm thư viện, đổi cấu hình dùng chung, hay thấy quy ước chưa hợp lý: đưa ra nhóm bàn, rồi cập nhật tài liệu này.
