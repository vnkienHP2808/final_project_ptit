# Nhật ký thay đổi Frontend

Ghi lại các thay đổi đáng chú ý của phần FE. Định dạng theo [Keep a Changelog](https://keepachangelog.com/vi/1.1.0/).

## Cách ghi

- Mọi thay đổi mới ghi vào mục **Chưa phát hành** ở đầu file.
- Chia theo nhóm: **Thêm**, **Thay đổi**, **Sửa lỗi**, **Gỡ bỏ**, **Bảo mật**.
- Mỗi dòng viết cho người dùng hoặc thành viên khác đọc hiểu, kèm số PR.
- Không ghi những thay đổi không ai cần biết (sửa chính tả trong comment, format lại code).
- Khi chốt một phiên bản (ví dụ lúc nộp báo cáo tiến độ), đổi tiêu đề "Chưa phát hành" thành số phiên bản kèm ngày, rồi mở mục "Chưa phát hành" mới.

## [Chưa phát hành]

### Thêm

- Bộ tài liệu quy ước FE trong `frontend/docs/`, bắt đầu từ `FE_CONVENTIONS.md` (#23).
- File mẫu biến môi trường `frontend/.env.example` (#23).
- Kiểu dữ liệu dùng chung `ErrorResponse`, `SpringPage<T>`, `RoleCode` và các kiểu cho làm mới token, đăng xuất, đổi mật khẩu (#23).

### Thay đổi

- `ApiResponse` đổi từ `{ success, statusCode, data, message }` sang `{ code, message, data }` cho khớp backend (#23).
- Kiểu đăng nhập đổi sang camelCase và đủ thông tin người dùng như backend trả về (#23).
- Viết lại `frontend/README.md` cho đúng phiên bản thư viện và cấu trúc thư mục thật (#23).

### Sửa lỗi

- FE build lại được: sửa 18 lỗi TypeScript ở `app/index.tsx`, luồng loading và trang home (#23).

### Bảo mật

- Ngừng theo dõi `frontend/.env` trên git. File này từng bị commit kèm mật khẩu HiveMQ thật; mật khẩu vẫn còn trong lịch sử git và cần được đổi (#23).
