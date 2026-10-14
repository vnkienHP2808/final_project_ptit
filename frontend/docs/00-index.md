# Tài liệu Frontend — SmallBiz Manager

Bộ quy ước cho phần `frontend/`. Đọc [FE_CONVENTIONS.md](FE_CONVENTIONS.md) trước, rồi tới các file chi tiết theo thứ tự.

| File | Nội dung | Đọc khi |
|---|---|---|
| [FE_CONVENTIONS.md](FE_CONVENTIONS.md) | Quy tắc bắt buộc + tóm tắt mọi quy ước | Đầu tiên |
| [01-project-structure.md](01-project-structure.md) | Cấu trúc thư mục, quy tắc đặt tên file | Mới vào dự án |
| [02-coding-convention.md](02-coding-convention.md) | Quy ước code TypeScript + React | Trước khi viết dòng đầu tiên |
| [03-api-integration.md](03-api-integration.md) | Hợp đồng API với Spring Boot, auth, lỗi, phân trang | Khi gọi API |
| [04-ui-guideline.md](04-ui-guideline.md) | Ant Design + Tailwind, layout, form, bảng | Khi dựng giao diện |
| [05-state-and-data.md](05-state-and-data.md) | Context, custom hook, quản lý state | Khi chia sẻ state giữa component |
| [06-git-workflow.md](06-git-workflow.md) | Nhánh, commit, pull request | Trước khi commit |
| [07-code-review-checklist.md](07-code-review-checklist.md) | Danh sách tự kiểm trước khi mở PR | Trước khi mở PR |
| [08-environment.md](08-environment.md) | Biến môi trường, chạy local, build | Khi dựng môi trường |
| [09-routing-and-permission.md](09-routing-and-permission.md) | Route, chặn route, vai trò, bảng quyền API | Khi thêm màn hình |
| [10-component-guideline.md](10-component-guideline.md) | Viết component, component đang có | Khi tạo component |
| [11-testing.md](11-testing.md) | Kiểm thử: hiện trạng, công cụ đề xuất, kiểm tra thủ công | Khi viết test |
| [12-deployment.md](12-deployment.md) | Build, Docker, nginx, CORS | Khi triển khai |
| [CONTRIBUTING.md](CONTRIBUTING.md) | Các bước cho thành viên mới | Ngày đầu vào dự án |
| [CHANGELOG.md](CHANGELOG.md) | Nhật ký thay đổi | Mỗi khi mở PR |

Quy tắc bắt buộc nằm ở [FE_CONVENTIONS.md](FE_CONVENTIONS.md#2-quy-tắc-bắt-buộc).

## Tóm tắt stack

| Hạng mục | Lựa chọn | Phiên bản |
|---|---|---|
| Framework | React | 18.3.1 |
| Ngôn ngữ | TypeScript | 5.8.3 |
| Build tool | Vite (plugin SWC) | 6.3.5 |
| Thư viện UI | Ant Design | 5.26 |
| CSS | Tailwind CSS (qua `@tailwindcss/vite`) | 4.1.10 |
| Router | react-router-dom | 6.30.1 |
| HTTP | axios | 1.10 |
| Form | react-hook-form | 7.58 |
| Ngày giờ | dayjs | 1.11 |
| Lint / Format | ESLint 9 (flat config) + Prettier 3 | — |

Backend: Spring Boot, cổng `8080`, tiền tố `/api`. Dev server FE: cổng `3000`.
