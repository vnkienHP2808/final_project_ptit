# 07. Danh sách tự kiểm trước khi mở PR

Tự đi hết danh sách này. Người review sẽ hỏi đúng những mục dưới đây.

## Chạy được

- [ ] `npm run lint` không còn cảnh báo mới
- [ ] `npm run build` thành công (đã bao gồm `tsc -b`)
- [ ] Chạy thử `npm run dev` và bấm qua đúng luồng mình vừa làm
- [ ] Không còn `console.log` bỏ quên

## TypeScript

- [ ] Không có `any`, `@ts-ignore`
- [ ] Props của component có kiểu tường minh
- [ ] Import kiểu dùng `import type`
- [ ] Không còn biến, import thừa

## Cấu trúc

- [ ] File đặt đúng thư mục theo [01](01-project-structure.md)
- [ ] Tên file, tên thư mục đúng quy ước (`kebab-case`, `*.service.ts`, `*.type.ts`)
- [ ] `shared/` không import ngược từ `app/`
- [ ] Import dùng alias `@/`, không phải `../../../`

## Gọi API

- [ ] Gọi qua service, không `axios` trực tiếp trong component
- [ ] Kiểu trả về khớp `ApiResponse<T> = { code, message, data }`
- [ ] Có `try/catch/finally`, `finally` tắt loading
- [ ] Lỗi hiện thông báo tiếng Việt cho người dùng, không hiện object lỗi
- [ ] Phân trang: đã trừ 1 khi gửi `page` lên server
- [ ] Không hardcode URL backend

## Giao diện

- [ ] Chữ hiển thị là tiếng Việt có dấu
- [ ] Có trạng thái loading và trạng thái rỗng
- [ ] Thao tác xoá có hộp thoại xác nhận
- [ ] Nút submit bị khoá trong lúc đang gửi
- [ ] Tiền, ngày, số lượng dùng hàm format chung
- [ ] Không vỡ layout ở 1280px

## Bảo mật

- [ ] Không có token, mật khẩu, khoá API trong code hay commit
- [ ] Không đặt bí mật vào biến `VITE_*` (biến này lộ ra client)
- [ ] Không coi việc ẩn nút là cơ chế phân quyền

## Git

- [ ] Chỉ stage file trong `frontend/`, không lẫn thay đổi của nhóm khác
- [ ] Commit message đúng quy ước, không có dòng `Co-Authored-By` hay chữ ký tự động
- [ ] Đã merge `origin/dev` và xử lý xung đột
- [ ] Mô tả PR có đủ: làm gì, API dùng, cách kiểm thử, ảnh màn hình

## Dành cho người review

- Đọc để hiểu **ý định**, không chỉ bắt lỗi cú pháp — phần đó đã có ESLint.
- Góp ý kèm lý do và đề xuất cụ thể, đừng chỉ nói "chỗ này chưa ổn".
- Phân biệt rõ "phải sửa" và "gợi ý thêm".
- Code chạy đúng nhưng khác cách mình hay viết thì **không phải lỗi**.
