# 06. Quy trình Git

## Sơ đồ nhánh

```
main                 # bản ổn định, chỉ nhận merge từ dev
└── dev              # nhánh tích hợp, tất cả feature merge vào đây
    ├── feature/...  # mỗi use case một nhánh
    └── fix/...      # sửa lỗi
```

- **Không commit thẳng vào `main` hoặc `dev`.**
- Nhánh cắt từ `dev`, merge lại vào `dev` qua Pull Request.

## Đặt tên nhánh

Theo đúng cách nhóm đang làm:

```
feature/<ten-ngan-gach-ngang>-uc<so>     # feature/manage-product-uc7
feature/<ten-ngan-gach-ngang>            # feature/purchase-order
fix/<pham-vi>                            # fix/customer
```

Riêng FE, nếu một use case tách việc FE và BE thì thêm hậu tố: `feature/pos-uc9-fe`.

## Commit message

Dạng: `<loại>: <mô tả ngắn bằng tiếng Việt có dấu>`

| Loại | Dùng khi |
|---|---|
| `feat` | thêm tính năng |
| `fix` | sửa lỗi |
| `refactor` | đổi cấu trúc code, không đổi hành vi |
| `style` | chỉ format, không đổi logic |
| `docs` | tài liệu |
| `chore` | cấu hình, dependency |

```
feat: màn hình danh sách sản phẩm có tìm kiếm và phân trang
fix: sửa lệch số trang giữa AntD Table và API
refactor: tách gọi API sản phẩm sang product.service.ts
```

Quy tắc:

- Mô tả **việc đã làm**, không mô tả file đã sửa.
- Một commit một việc. Đừng gộp "thêm màn hình + đổi config + format lại 20 file".
- Commit message chỉ mô tả thay đổi, không thêm dòng `Co-Authored-By` hay chữ ký tự động.
- Trong repo này **không dùng `git add .` hay `git add -A`** — repo chứa cả `backend/`, `AI_service/`, `db/` của nhóm khác. Luôn stage theo đường dẫn:

```bash
git add frontend/src/app/pages/product
git status          # đọc lại trước khi commit
```

## Trước khi mở PR

```bash
git fetch origin
git merge origin/dev     # giải quyết xung đột tại nhánh của mình
npm run lint
npm run build
```

Không đẩy nhánh còn lỗi lint hoặc lỗi build lên để nhờ người khác sửa.

## Pull Request

Tiêu đề giống commit chính. Phần mô tả tối thiểu:

```markdown
## Làm gì
- Màn hình danh sách sản phẩm: tìm kiếm, lọc theo danh mục, phân trang server-side

## API đã dùng
- GET /api/products?page&size&search&categoryId

## Cách kiểm thử
1. Đăng nhập bằng tài khoản OWNER
2. Vào /products, gõ từ khoá vào ô tìm kiếm
3. Chuyển trang, kiểm tra số bản ghi khớp tổng

## Ảnh chụp màn hình
<kèm ảnh>

## Còn thiếu
- Chưa làm phần xuất Excel
```

- PR nên dưới 400 dòng thay đổi. To hơn thì tách.
- Ít nhất một người review trước khi merge.
- Tự review diff của mình trước khi bấm mở PR: gần như lần nào cũng tìm ra `console.log` bỏ quên.

## Xung đột

Giải quyết tại nhánh của mình, không ép người review gánh. Xung đột ở file cấu hình dùng chung (`package.json`, `vite.config.ts`) thì hỏi trong nhóm trước khi tự chọn một bên.
