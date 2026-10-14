# FE_CONVENTIONS: Quy ước Frontend

Đây là trang tổng hợp. Mỗi mục có link tới tài liệu chi tiết. Người mới vào dự án đọc trang này trước, rồi làm theo [CONTRIBUTING.md](CONTRIBUTING.md).

## 1. Phạm vi

- Code FE nằm ở `frontend/`. Các thư mục `backend/`, `AI_service/`, `db/` thuộc nhóm khác, không sửa khi chưa được đồng ý.
- FE chỉ gọi backend Spring Boot (`/api`). FE **không gọi trực tiếp** AI Service: AI Service yêu cầu token nội bộ mà trình duyệt không có. Mọi tính năng AI đi qua endpoint của Spring Boot.

## 2. Quy tắc bắt buộc

| # | Quy tắc | Lý do |
|---|---|---|
| 1 | **Không tự đổi hợp đồng API.** Backend trả `ApiResponse<T> = { code, message, data }`. FE khai báo khác thì sửa FE. | Backend là nguồn chân lý của dữ liệu |
| 2 | **Không hardcode URL backend.** Luôn qua `http` service và biến `VITE_BACKEND_URL`. | Đổi môi trường không phải sửa code |
| 3 | **Không commit `.env`, không ghi mật khẩu/khoá vào code.** Biến `VITE_*` lộ ra trình duyệt, không đặt bí mật vào đó. | `.env` từng bị commit kèm mật khẩu thật |
| 4 | **Không bỏ qua TypeScript.** Không `any`, không `@ts-ignore`, không `!` để dập lỗi. | `strict` đang bật, lỗi kiểu sẽ chặn build |
| 5 | **Không tự thêm thư viện.** Thêm dependency phải hỏi nhóm trước. | Đã có AntD, react-hook-form, dayjs |
| 6 | **Không sửa file cấu hình dùng chung** (`vite.config.ts`, `eslint.config.js`, `tsconfig*.json`, `.prettierrc`) khi chưa thống nhất. | Ảnh hưởng cả nhóm |

## 3. Tóm tắt nhanh

### Cấu trúc và đặt tên → [01-project-structure.md](01-project-structure.md)

- `src/app/` cho màn hình, route, layout. `src/shared/` cho phần dùng chung. `shared/` **không import ngược** từ `app/`.
- Thư mục `kebab-case`, mỗi component là `index.tsx` trong thư mục riêng.
- Hậu tố file: `*.service.ts`, `*.type.ts`, `*.util.ts`, `*.constant.ts`, `*.style.css`. Hook: `use<Ten>Hook.ts`.
- Import bằng alias `@/`, không dùng `../../../`.

### Code → [02-coding-convention.md](02-coding-convention.md)

- Prettier: không dấu chấm phẩy, nháy đơn, dòng tối đa 120 ký tự, thụt 2 dấu cách.
- Import kiểu phải dùng `import type` (vì bật `verbatimModuleSyntax`).
- Chỉ function component. Props có kiểu tường minh, tên `<Component>Props`.
- `async/await` + `try/catch/finally`. Không để sót `console.log`.

### Gọi API → [03-api-integration.md](03-api-integration.md)

- Component → service (`product.service.ts`) → `http`. Không gọi `axios` trực tiếp.
- Kiểu dùng chung: `ApiResponse`, `ErrorResponse`, `SpringPage` trong `shared/types/http.type.ts`.
- Phân trang: server đánh số trang từ 0, AntD `Table` từ 1, **trừ 1 khi gửi**.
- Lỗi: hiện `message` tiếng Việt từ backend, không hiện object lỗi.

### Giao diện → [04-ui-guideline.md](04-ui-guideline.md)

- AntD cho component có hành vi, Tailwind v4 cho bố cục. Không style inline.
- Chữ hiển thị tiếng Việt có dấu. Tiền, ngày dùng hàm format chung.
- Xoá phải có hộp thoại xác nhận. Nút submit khoá trong lúc gửi.

### State → [05-state-and-data.md](05-state-and-data.md)

- Chọn mức thấp nhất: `useState` → props → Context. Chưa dùng Redux/React Query.
- Context làm theo 6 bước trong `shared/context/guiline.txt`; component lấy giá trị qua custom hook.

### Git → [06-git-workflow.md](06-git-workflow.md)

- Nhánh `feature/<ten>-uc<so>` hoặc `fix/<pham-vi>`, cắt từ `dev`, merge qua PR.
- Commit: `<loại>: <mô tả tiếng Việt>`, loại là `feat`, `fix`, `refactor`, `style`, `docs`, `chore`.
- Commit message chỉ mô tả thay đổi, không thêm dòng `Co-Authored-By` hay chữ ký tự động.
- **Không `git add .` / `git add -A`.** Chỉ stage file trong `frontend/`.
- Không `amend`, `rebase`, `push --force` lên commit đã push.

### Môi trường → [08-environment.md](08-environment.md)

- Tạo `.env` từ `.env.example`. Biến bắt buộc: `VITE_BACKEND_URL=http://localhost:8080/api`.

### Route và phân quyền → [09-routing-and-permission.md](09-routing-and-permission.md)

- Đường dẫn `kebab-case`, số nhiều, trùng tên tài nguyên backend: `/purchase-orders`.
- Chặn route bằng `<Navigate />`, kiểm tra cả đăng nhập lẫn vai trò.
- Một nguồn cấu hình vai trò cho cả route và menu. Ẩn nút không phải là bảo mật.

### Component → [10-component-guideline.md](10-component-guideline.md)

- Dùng ở 2 màn hình trở lên mới đưa vào `shared/components/`.
- Bọc AntD thì đặt tiền tố `App` và kế thừa kiểu props của AntD.
- Trang lấy dữ liệu; component hiển thị chỉ nhận props, không tự gọi API.

### Kiểm thử và triển khai → [11-testing.md](11-testing.md), [12-deployment.md](12-deployment.md)

- Chưa có test tự động; trước khi mở PR đi hết danh sách kiểm tra thủ công ở 11.
- Biến `VITE_*` bị đóng gói lúc build: đổi giá trị phải build lại.

### Ghi nhận thay đổi → [CHANGELOG.md](CHANGELOG.md)

- Thay đổi đáng chú ý ghi vào mục "Chưa phát hành", kèm số PR.

## 4. Trước khi mở PR

```bash
npm run lint
npm run build
```

Cả hai phải qua. `npm run build` chạy `tsc -b` trước nên lỗi kiểu sẽ chặn build. Sau đó đi hết [07-code-review-checklist.md](07-code-review-checklist.md).

## 5. Lệnh thường dùng (trong `frontend/`)

```bash
npm install          # cài dependency
npm run dev          # dev server, cổng 3000
npm run build        # kiểm tra kiểu + build production
npm run preview      # xem thử bản build
npm run lint         # ESLint
```

## 6. Nợ kỹ thuật đã biết

Sửa khi đụng tới, đừng sao chép sang chỗ khác.

- `src/shared/services/http.service.ts`: comment ghi base URL `/api/v1/`, backend thật là `/api`. Đoạn gắn token vào request đang bị comment.
- `src/shared/hook/useAuthenHook.ts`: đang gán cứng `isLogin = true`.
- `src/shared/components/protected-routes/index.tsx`: **không chặn được ai** (kiểm tra cả object thay vì giá trị `isLogin`), gọi `navigate` trong lúc render, tên gõ nhầm `ProtectedRotes`. Xem [09](09-routing-and-permission.md).
- `src/shared/services/storage.service.ts`: hàm `get()` thiếu `return`, luôn trả về `undefined`.
- `src/shared/utils/number.util.ts`: chưa có hàm định dạng tiền; `formatNumber` chưa truyền `'vi-VN'` nên kết quả phụ thuộc máy.
- `index.html`: vẫn là `lang="en"`, tiêu đề `Vite + React + TS` và icon của template.
- `frontend/.env` từng bị commit (commit `init`) kèm mật khẩu HiveMQ thật. Đã ngừng theo dõi trên git, nhưng mật khẩu **vẫn nằm trong lịch sử git**, phải đổi hoặc xoá tài khoản đó. Xem [08-environment.md](08-environment.md).
- Gói `mqtt` trong `package.json` là đồ thừa của base template, không có code nào dùng. Gỡ khi nhóm đồng ý.
